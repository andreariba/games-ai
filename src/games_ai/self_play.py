"""Create training examples by letting the AI play against itself."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from games_ai.rules import Game, has_lost, is_full, play
from games_ai.search import Boards, Evaluator, Floats, search


@dataclass(frozen=True)
class Examples:
    boards: Boards
    policies: Floats  # how much the search liked each action
    results: Floats  # 1 if the player to move won, -1 if they lost, 0 for a draw

    def __len__(self) -> int:
        return len(self.boards)


def join_examples(parts: list[Examples]) -> Examples:
    return Examples(
        boards=np.concatenate([part.boards for part in parts]),
        policies=np.concatenate([part.policies for part in parts]),
        results=np.concatenate([part.results for part in parts]),
    )


def add_mirrored(game: Game, examples: Examples) -> Examples:
    """Double the examples: these games are the same when flipped left to right."""
    flipped_cells = np.arange(game.n_cells).reshape(game.rows, game.columns)[:, ::-1]
    # When pieces fall, the first row of cells corresponds to the columns.
    flipped_actions = flipped_cells.flatten()[: game.n_actions]
    mirrored = Examples(
        boards=examples.boards[:, flipped_cells.flatten()],
        policies=examples.policies[:, flipped_actions],
        results=examples.results,
    )
    return join_examples([examples, mirrored])


def play_games(
    game: Game,
    evaluate: Evaluator,
    n_games: int,
    n_simulations: int,
    n_random_moves: int,
    rng: np.random.Generator,
) -> Examples:
    """Play all the games together, and return every position with its result.

    The first moves are drawn at random, following the search, to see many
    different games. After those, the AI always plays its favourite action.
    """
    boards = np.zeros((n_games, game.n_cells), dtype=np.int8)
    game_ids = np.arange(n_games)
    # The result of each game for the player who made the last move.
    last_mover_won = np.zeros(n_games, dtype=np.float32)
    n_moves = np.zeros(n_games, dtype=np.int64)

    turns: list[tuple[Boards, Floats, NDArray[np.int64]]] = []
    while len(boards) > 0:
        visits = search(game, boards, evaluate, n_simulations, noise=rng)
        policies = (visits / visits.sum(axis=1, keepdims=True)).astype(np.float32)
        turns.append((boards, policies, game_ids))

        if len(turns) <= n_random_moves:
            actions = draw_actions(policies, rng)
        else:
            actions = policies.argmax(axis=1)

        boards = np.stack(
            [play(game, b, a) for b, a in zip(boards, actions, strict=True)]
        )
        won = np.array([has_lost(game, board) for board in boards])
        finished = won | np.array([is_full(board) for board in boards])
        last_mover_won[game_ids[won]] = 1
        n_moves[game_ids[finished]] = len(turns)
        boards, game_ids = boards[~finished], game_ids[~finished]

    parts = []
    for turn, (turn_boards, policies, ids) in enumerate(turns, start=1):
        same_player = (n_moves[ids] - turn) % 2 == 0
        results = np.where(same_player, last_mover_won[ids], -last_mover_won[ids])
        parts.append(Examples(turn_boards, policies, results))
    return join_examples(parts)


def draw_actions(policies: Floats, rng: np.random.Generator) -> NDArray[np.int64]:
    """Choose one action per row, following the probabilities."""
    thresholds = rng.random((len(policies), 1)) * policies.sum(axis=1, keepdims=True)
    return (policies.cumsum(axis=1) > thresholds).argmax(axis=1)
