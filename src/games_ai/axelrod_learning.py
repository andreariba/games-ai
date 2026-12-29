"""Learn the repeated prisoner's dilemma with Q-learning.

Q(state, action) is the payoff that we expect from now on, if we choose the action
and then play as well as we can. The state is what we remember of the game.
The same learning loop works with a table and with a neural network.
"""

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import torch
from numpy.typing import NDArray
from torch import nn

from games_ai.axelrod import (
    COOPERATE,
    DEFECT,
    History,
    Opponent,
    play_round,
    start_games,
)

ACTIONS = np.array([COOPERATE, DEFECT], dtype=np.int8)


class QFunction(Protocol):
    def predict(self, states: History) -> NDArray[np.float32]:
        """Return the Q of every action, with dimensions (game, action)."""

    def update(
        self,
        states: History,
        actions: NDArray[np.int64],
        targets: NDArray[np.float32],
    ) -> None:
        """Move the Q of the chosen actions closer to the targets."""


class QTable:
    """One row for each possible history, and one column for each action."""

    def __init__(self, memory: int, learning_rate: float = 0.02) -> None:
        self.learning_rate = learning_rate
        # Each remembered move has 3 possible values, and there are 2 in a round.
        self.table = np.zeros((3 ** (2 * memory), len(ACTIONS)), dtype=np.float32)

    def find_rows(self, states: History) -> NDArray[np.int64]:
        """Read the moves as the digits of a number in base 3."""
        digits = states.reshape(len(states), -1).astype(np.int64) + 1
        return digits @ 3 ** np.arange(digits.shape[1])

    def predict(self, states: History) -> NDArray[np.float32]:
        return self.table[self.find_rows(states)]

    def update(
        self,
        states: History,
        actions: NDArray[np.int64],
        targets: NDArray[np.float32],
    ) -> None:
        for row, action, target in zip(
            self.find_rows(states), actions, targets, strict=True
        ):
            error = target - self.table[row, action]
            self.table[row, action] += self.learning_rate * error


class QNetwork:
    """A neural network can remember many rounds, when a table would be too big."""

    def __init__(self, memory: int, learning_rate: float = 1e-3) -> None:
        self.network = nn.Sequential(
            nn.Flatten(),
            nn.Linear(2 * memory, 64),
            nn.ReLU(),
            nn.Linear(64, 64),
            nn.ReLU(),
            nn.Linear(64, len(ACTIONS)),  # no sigmoid: Q can be bigger than 1
        )
        self.optimizer = torch.optim.Adam(self.network.parameters(), lr=learning_rate)

    def predict(self, states: History) -> NDArray[np.float32]:
        with torch.inference_mode():
            q: NDArray[np.float32] = self.network(torch.from_numpy(states).float())
            return np.asarray(q)

    def update(
        self,
        states: History,
        actions: NDArray[np.int64],
        targets: NDArray[np.float32],
    ) -> None:
        q = self.network(torch.from_numpy(states).float())
        q_of_chosen = q[torch.arange(len(actions)), torch.from_numpy(actions)]
        loss = nn.functional.mse_loss(q_of_chosen, torch.from_numpy(targets))
        self.optimizer.zero_grad()
        loss.backward()
        self.optimizer.step()


@dataclass(frozen=True)
class QLearningSettings:
    discount: float = 0.95  # how much a payoff of the next round is worth today
    n_matches: int = 200
    n_rounds: int = 50
    games_per_opponent: int = 32
    first_exploration: float = 1.0
    last_exploration: float = 0.05


def learn(
    q_function: QFunction,
    opponents: list[Opponent],
    memory: int,
    settings: QLearningSettings,
    rng: np.random.Generator,
) -> None:
    """Play against all the opponents, without knowing who is who."""
    explorations = np.linspace(
        settings.first_exploration, settings.last_exploration, settings.n_matches
    )
    for exploration in explorations:
        states = start_games(settings.games_per_opponent * len(opponents), memory)
        for _ in range(settings.n_rounds):
            actions = q_function.predict(states).argmax(axis=1)
            explore = rng.random(len(actions)) < exploration
            actions[explore] = rng.integers(len(ACTIONS), size=explore.sum())

            their_moves = ask_opponents(opponents, states, rng)
            next_states, payoffs = play_round(states, ACTIONS[actions], their_moves)

            # The heart of Q-learning: the payoff of today, plus the best future.
            best_future = q_function.predict(next_states).max(axis=1)
            targets = payoffs + settings.discount * best_future
            q_function.update(states, actions, targets)
            states = next_states


def ask_opponents(
    opponents: list[Opponent], history: History, rng: np.random.Generator
) -> NDArray[np.int8]:
    """Each opponent plays the same number of games, one group after the other."""
    groups = np.split(history, len(opponents))
    moves = [
        opponent(group, rng) for opponent, group in zip(opponents, groups, strict=True)
    ]
    return np.concatenate(moves)


def average_payoff(
    q_function: QFunction,
    opponent: Opponent,
    memory: int,
    rng: np.random.Generator,
    n_games: int = 200,
    n_rounds: int = 100,
) -> float:
    """Play without exploring, and return the average payoff of a round."""
    states = start_games(n_games, memory)
    total = 0.0
    for _ in range(n_rounds):
        actions = q_function.predict(states).argmax(axis=1)
        states, payoffs = play_round(states, ACTIONS[actions], opponent(states, rng))
        total += float(payoffs.mean())
    return total / n_rounds
