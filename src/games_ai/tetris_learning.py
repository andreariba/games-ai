"""Learn Tetris with deep Q-learning.

After a piece lands, everything that matters is on the board. So the network does
not need to know the action: it only learns how good a board is. The Q of an action
is its payoff, plus the discounted value of the board that it leaves.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass

import numpy as np
import torch
from numpy.typing import NDArray
from torch import Tensor, nn

from games_ai.tetris import (
    COLUMNS,
    N_PIECES,
    ROWS,
    Boards,
    describe,
    try_all_actions,
)

Floats = NDArray[np.float32]

# Given the boards before and after some actions, and the lines that they cleared,
# return their payoffs.
Payoff = Callable[[Boards, Boards, NDArray[np.int64]], Floats]


def pay_lines(before: Boards, after: Boards, lines: NDArray[np.int64]) -> Floats:
    """Only pay for the lines, as in the score of the game."""
    return lines.astype(np.float32)


def pay_survival(before: Boards, after: Boards, lines: NDArray[np.int64]) -> Floats:
    """Also pay a little for each piece that lands without losing."""
    return (lines + 0.1).astype(np.float32)


def punish_holes(before: Boards, after: Boards, lines: NDArray[np.int64]) -> Floats:
    """Also take a little for each new hole, and give it back if it is uncovered."""
    new_holes = count_holes(after) - count_holes(before)
    return (lines - 0.1 * new_holes).astype(np.float32)


def count_holes(boards: Boards) -> Floats:
    holes: Floats = describe(boards)[:, COLUMNS:].sum(axis=1)
    return holes


class DescriptionNetwork(nn.Module):
    """Look at the heights and at the holes."""

    def __init__(self) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(2 * COLUMNS, 64), nn.ReLU(), nn.Linear(64, 64), nn.ReLU()
        )
        self.value = nn.Linear(64, 1)

    def forward(self, boards: Tensor) -> Tensor:
        descriptions = torch.from_numpy(describe(boards.numpy())) / 10
        values: Tensor = self.value(self.layers(descriptions))
        return values.squeeze(1)


class CellNetwork(nn.Module):
    """Look at the single cells, and discover by itself what matters."""

    def __init__(self) -> None:
        super().__init__()
        self.layers = nn.Sequential(
            nn.Flatten(),
            nn.Linear(ROWS * COLUMNS, 128),
            nn.ReLU(),
            nn.Linear(128, 64),
            nn.ReLU(),
        )
        self.value = nn.Linear(64, 1)

    def forward(self, boards: Tensor) -> Tensor:
        values: Tensor = self.value(self.layers(boards.float()))
        return values.squeeze(1)


@dataclass(frozen=True)
class TetrisSettings:
    discount: float = 0.95
    game_over_payoff: float = -1.0
    n_steps: int = 2000
    n_games: int = 256
    learning_rate: float = 1e-3
    first_exploration: float = 0.5
    last_exploration: float = 0.0


@dataclass(frozen=True)
class Progress:
    step: int
    lines_per_game: float
    pieces_per_game: float


def score_actions(
    network: nn.Module,
    payoff: Payoff,
    discount: float,
    boards: Boards,
    next_boards: Boards,
    lines: NDArray[np.int64],
    legal: NDArray[np.bool_],
) -> Floats:
    """Return the Q of each action, and minus infinity for the illegal ones."""
    q = np.full(legal.shape, -np.inf, dtype=np.float32)
    games, _ = np.nonzero(legal)
    after = next_boards[legal]
    with torch.inference_mode():
        values = network(torch.from_numpy(after)).numpy()
    q[legal] = payoff(boards[games], after, lines[legal]) + discount * values
    return q


def learn(
    network: nn.Module,
    payoff: Payoff,
    settings: TetrisSettings,
    rng: np.random.Generator,
    report_every: int = 100,
) -> Iterator[Progress]:
    """Play many games together, and learn from every piece."""
    optimizer = torch.optim.Adam(network.parameters(), lr=settings.learning_rate)
    explorations = np.linspace(
        settings.first_exploration, settings.last_exploration, settings.n_steps
    )
    every_game = np.arange(settings.n_games)
    boards = np.zeros((settings.n_games, ROWS, COLUMNS), dtype=np.int8)
    n_lines = n_finished = 0

    for step, exploration in enumerate(explorations, start=1):
        pieces = rng.integers(N_PIECES, size=settings.n_games)
        next_boards, lines, legal = try_all_actions(boards, pieces)
        q = score_actions(
            network, payoff, settings.discount, boards, next_boards, lines, legal
        )

        # The value of a board is the Q of the best action, or the end of the game.
        game_over = ~legal.any(axis=1)
        targets = np.where(game_over, settings.game_over_payoff, q.max(axis=1))
        # An empty board is not the result of an action: there is nothing to learn.
        started = boards.any(axis=(1, 2))
        fit(network, optimizer, boards[started], targets[started])

        explore = rng.random(settings.n_games) < exploration
        random_q = np.where(legal, rng.random(legal.shape), -np.inf)
        actions = np.where(explore, random_q.argmax(axis=1), q.argmax(axis=1))
        boards = next_boards[every_game, actions]
        boards[game_over] = 0

        n_lines += int(lines[every_game, actions].sum())
        n_finished += int(game_over.sum())
        if step % report_every == 0:
            n_games = max(n_finished, 1)
            n_pieces = report_every * settings.n_games
            yield Progress(step, n_lines / n_games, n_pieces / n_games)
            n_lines = n_finished = 0


def fit(
    network: nn.Module,
    optimizer: torch.optim.Optimizer,
    boards: Boards,
    targets: Floats,
) -> None:
    if len(boards) == 0:
        return
    values = network(torch.from_numpy(boards))
    loss = nn.functional.smooth_l1_loss(values, torch.from_numpy(targets))
    optimizer.zero_grad()
    loss.backward()
    optimizer.step()


def play_games(
    network: nn.Module | None,
    payoff: Payoff,
    discount: float,
    n_games: int,
    max_pieces: int,
    rng: np.random.Generator,
) -> NDArray[np.int64]:
    """Return the lines cleared in each game. Without a network, play at random.

    A good player could go on forever, so each game stops after `max_pieces`.
    """
    total_lines = np.zeros(n_games, dtype=np.int64)
    game_ids = np.arange(n_games)
    boards = np.zeros((n_games, ROWS, COLUMNS), dtype=np.int8)
    for _ in range(max_pieces):
        pieces = rng.integers(N_PIECES, size=len(boards))
        next_boards, lines, legal = try_all_actions(boards, pieces)
        if network is None:
            q = np.where(legal, rng.random(legal.shape), -np.inf)
        else:
            q = score_actions(
                network, payoff, discount, boards, next_boards, lines, legal
            )
        actions = q.argmax(axis=1)
        alive = legal.any(axis=1)
        rows = np.arange(len(boards))[alive]
        total_lines[game_ids[alive]] += lines[rows, actions[alive]]
        boards, game_ids = next_boards[rows, actions[alive]], game_ids[alive]
        if len(boards) == 0:
            break
    return total_lines
