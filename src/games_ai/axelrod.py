"""The repeated prisoner's dilemma, as in the tournament of Robert Axelrod.

Many games are played at the same time. The history of the moves is an array with
dimensions (game, round, player), and the last round comes first. A move is 1 to
cooperate and -1 to defect, while 0 means that the round was not played yet.
"""

from collections.abc import Callable

import numpy as np
from numpy.typing import NDArray

Moves = NDArray[np.int8]
History = NDArray[np.int8]

COOPERATE = 1
DEFECT = -1

US = 0
THEM = 1

# What we get for each pair of moves: (our move, their move).
PAYOFFS = {
    (DEFECT, COOPERATE): 1.0,  # we exploit them
    (COOPERATE, COOPERATE): 0.6,
    (DEFECT, DEFECT): 0.2,
    (COOPERATE, DEFECT): 0.0,  # they exploit us
}

# An opponent looks at the history, and chooses a move in each game.
Opponent = Callable[[History, np.random.Generator], Moves]


def always_cooperate(history: History, rng: np.random.Generator) -> Moves:
    return np.full(len(history), COOPERATE, dtype=np.int8)


def always_defect(history: History, rng: np.random.Generator) -> Moves:
    return np.full(len(history), DEFECT, dtype=np.int8)


def play_randomly(history: History, rng: np.random.Generator) -> Moves:
    return rng.choice(np.array([COOPERATE, DEFECT], dtype=np.int8), size=len(history))


def tit_for_tat(history: History, rng: np.random.Generator) -> Moves:
    """Start by cooperating, and then copy our last move."""
    our_last_moves = history[:, 0, US]
    return np.where(our_last_moves == DEFECT, DEFECT, COOPERATE).astype(np.int8)


OPPONENTS: dict[str, Opponent] = {
    "always cooperate": always_cooperate,
    "always defect": always_defect,
    "random": play_randomly,
    "tit for tat": tit_for_tat,
}


def start_games(n_games: int, memory: int) -> History:
    return np.zeros((n_games, memory, 2), dtype=np.int8)


def play_round(
    history: History, our_moves: Moves, their_moves: Moves
) -> tuple[History, NDArray[np.float32]]:
    """Return the new history, and our payoffs."""
    payoffs = np.zeros(len(history), dtype=np.float32)
    for (ours, theirs), payoff in PAYOFFS.items():
        payoffs[(our_moves == ours) & (their_moves == theirs)] = payoff
    last_round = np.stack([our_moves, their_moves], axis=1)[:, None]
    return np.concatenate([last_round, history[:, :-1]], axis=1), payoffs
