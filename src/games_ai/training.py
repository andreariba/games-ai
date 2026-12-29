"""Learn a game from scratch, by alternating self-play and training."""

from collections import deque
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import torch
from torch import nn

from games_ai.network import AlphaZeroNetwork, network_evaluator
from games_ai.rules import Game
from games_ai.self_play import Examples, add_mirrored, join_examples, play_games


@dataclass(frozen=True)
class TrainingSettings:
    n_filters: int
    n_blocks: int
    n_rounds: int
    games_per_round: int
    n_simulations: int
    n_random_moves: int
    steps_per_round: int
    rounds_to_remember: int = 10
    batch_size: int = 1024
    learning_rate: float = 2e-3
    weight_decay: float = 1e-4


SETTINGS = {
    "tic-tac-toe": TrainingSettings(
        n_filters=32,
        n_blocks=2,
        n_rounds=20,
        games_per_round=512,
        n_simulations=50,
        n_random_moves=9,
        steps_per_round=100,
    ),
    "4-in-a-row": TrainingSettings(
        n_filters=64,
        n_blocks=4,
        n_rounds=40,
        games_per_round=1024,
        n_simulations=100,
        n_random_moves=12,
        steps_per_round=200,
    ),
}


@dataclass(frozen=True)
class RoundReport:
    number: int
    n_new_examples: int
    policy_loss: float
    value_loss: float


def train(
    game: Game,
    network: AlphaZeroNetwork,
    settings: TrainingSettings,
    device: torch.device,
    rng: np.random.Generator,
) -> Iterator[RoundReport]:
    """Improve the network, and report after each round."""
    network.to(device)
    evaluate = network_evaluator(network, device)
    optimizer = torch.optim.AdamW(
        network.parameters(),
        lr=settings.learning_rate,
        weight_decay=settings.weight_decay,
    )
    # Learn slower and slower, to refine the network towards the end.
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=settings.n_rounds, eta_min=settings.learning_rate / 50
    )
    memory: deque[Examples] = deque(maxlen=settings.rounds_to_remember)

    for number in range(1, settings.n_rounds + 1):
        new_examples = play_games(
            game,
            evaluate,
            settings.games_per_round,
            settings.n_simulations,
            settings.n_random_moves,
            rng,
        )
        memory.append(add_mirrored(game, new_examples))
        policy_loss, value_loss = fit(
            network,
            optimizer,
            join_examples(list(memory)),
            settings.steps_per_round,
            settings.batch_size,
            device,
            rng,
        )
        scheduler.step()
        yield RoundReport(number, len(new_examples), policy_loss, value_loss)


def fit(
    network: AlphaZeroNetwork,
    optimizer: torch.optim.Optimizer,
    examples: Examples,
    n_steps: int,
    batch_size: int,
    device: torch.device,
    rng: np.random.Generator,
) -> tuple[float, float]:
    """Train on random batches, and return the average policy and value losses."""
    network.train()
    total_losses = torch.zeros(2, device=device)
    for _ in range(n_steps):
        batch = rng.integers(len(examples), size=batch_size)
        boards = torch.from_numpy(examples.boards[batch]).to(device)
        target_policy = torch.from_numpy(examples.policies[batch]).to(device)
        results = torch.from_numpy(examples.results[batch]).to(device)

        policy, values = network(boards)
        policy_loss = nn.functional.cross_entropy(policy, target_policy)
        value_loss = nn.functional.mse_loss(values, results)

        optimizer.zero_grad()
        (policy_loss + value_loss).backward()
        optimizer.step()
        total_losses += torch.stack([policy_loss, value_loss]).detach()

    average_policy_loss, average_value_loss = (total_losses / n_steps).tolist()
    return average_policy_loss, average_value_loss
