"""The neural network that guesses the best actions and who is going to win."""

import numpy as np
import torch
from torch import Tensor, nn

from games_ai.rules import Game
from games_ai.search import Boards, Evaluator, Floats


class ResidualBlock(nn.Module):
    def __init__(self, n_filters: int) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.Conv2d(n_filters, n_filters, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(n_filters),
            nn.ReLU(),
            nn.Conv2d(n_filters, n_filters, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(n_filters),
        )

    def forward(self, x: Tensor) -> Tensor:
        return torch.relu(x + self.layers(x))


class AlphaZeroNetwork(nn.Module):
    def __init__(self, game: Game, n_filters: int, n_blocks: int) -> None:
        super().__init__()
        self.board_shape = (game.rows, game.columns)
        self.tower = nn.Sequential(
            nn.Conv2d(2, n_filters, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(n_filters),
            nn.ReLU(),
            *[ResidualBlock(n_filters) for _ in range(n_blocks)],
        )
        self.policy_head = nn.Sequential(
            nn.Conv2d(n_filters, 4, kernel_size=1),
            nn.ReLU(),
            nn.Flatten(),
            nn.Linear(4 * game.n_cells, game.n_actions),
        )
        self.value_head = nn.Sequential(
            nn.Conv2d(n_filters, 4, kernel_size=1),
            nn.ReLU(),
            nn.Flatten(),
            nn.Linear(4 * game.n_cells, 64),
            nn.ReLU(),
            nn.Linear(64, 1),
            nn.Tanh(),
        )

    def forward(self, boards: Tensor) -> tuple[Tensor, Tensor]:
        """Return the policy, before the softmax, and the value of each board."""
        grids = boards.reshape(-1, *self.board_shape)
        pieces = torch.stack([(grids == 1).float(), (grids == -1).float()], dim=1)
        x = self.tower(pieces)
        return self.policy_head(x), self.value_head(x).squeeze(1)


def best_device() -> torch.device:
    if torch.cuda.is_available():
        return torch.device("cuda")
    if torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def network_evaluator(network: AlphaZeroNetwork, device: torch.device) -> Evaluator:
    """Let the search use the network."""

    def evaluate(boards: Boards) -> tuple[Floats, Floats]:
        network.eval()
        with torch.inference_mode():
            policy, values = network(torch.from_numpy(boards).to(device))
            probabilities = torch.softmax(policy, dim=1)
        return probabilities.cpu().numpy(), values.cpu().numpy()

    return evaluate


def uniform_evaluator(game: Game) -> Evaluator:
    """Know nothing about the game: the search has to find out by itself."""

    def evaluate(boards: Boards) -> tuple[Floats, Floats]:
        policy_shape = (len(boards), game.n_actions)
        policy = np.full(policy_shape, 1 / game.n_actions, dtype=np.float32)
        return policy, np.zeros(len(boards), dtype=np.float32)

    return evaluate
