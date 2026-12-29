"""Different ways to choose a move, and matches between them."""

from collections.abc import Callable
from typing import NamedTuple

import numpy as np
from numba import prange
from numpy.typing import NDArray

from games_ai.compiled import compiled, compiled_in_parallel
from games_ai.rules import Board, Game, has_lost, is_full, is_legal, play
from games_ai.search import Boards, Evaluator, search

# Given many boards, choose one action for each.
Player = Callable[[Boards], NDArray[np.int64]]


def random_player(game: Game, rng: np.random.Generator) -> Player:
    def choose(boards: Boards) -> NDArray[np.int64]:
        legal = boards[:, : game.n_actions] == 0
        return np.where(legal, rng.random(legal.shape), -1).argmax(axis=1)

    return choose


def network_player(game: Game, evaluate: Evaluator) -> Player:
    """Play the first impression of the network, without any search."""

    def choose(boards: Boards) -> NDArray[np.int64]:
        policy, _ = evaluate(boards)
        legal = boards[:, : game.n_actions] == 0
        return np.where(legal, policy, -1).argmax(axis=1)

    return choose


def search_player(game: Game, evaluate: Evaluator, n_simulations: int) -> Player:
    def choose(boards: Boards) -> NDArray[np.int64]:
        return search(game, boards, evaluate, n_simulations).argmax(axis=1)

    return choose


def minimax_player(game: Game, depth: int, rng: np.random.Generator) -> Player:
    """Look `depth` moves ahead, and choose at random among the best actions."""

    def choose(boards: Boards) -> NDArray[np.int64]:
        scores = score_actions(game, boards, depth)
        is_best = scores == scores.max(axis=1, keepdims=True)
        return np.where(is_best, rng.random(scores.shape), -1).argmax(axis=1)

    return choose


@compiled_in_parallel
def score_actions(game: Game, boards: Boards, depth: int) -> NDArray[np.float64]:
    n_actions = game.columns if game.pieces_fall else game.rows * game.columns
    scores = np.full((len(boards), n_actions), -np.inf)
    for i in prange(len(boards)):
        for action in range(n_actions):
            if is_legal(boards[i], action):
                next_board = play(game, boards[i], action)
                scores[i, action] = -minimax(game, next_board, depth - 1)
    return scores


@compiled
def minimax(game: Game, board: Board, depth: int) -> float:
    """Score the board for the player to move: 1 is a win and -1 is a loss."""
    if has_lost(game, board):
        return -1.0
    if depth == 0 or is_full(board):
        return 0.0
    best = -1.0
    n_actions = game.columns if game.pieces_fall else game.rows * game.columns
    for action in range(n_actions):
        if is_legal(board, action):
            best = max(best, -minimax(game, play(game, board, action), depth - 1))
            if best == 1.0:
                break
    return best


class MatchResult(NamedTuple):
    wins: int
    draws: int
    losses: int

    def __str__(self) -> str:
        return f"{self.wins} wins, {self.draws} draws, {self.losses} losses"


def play_match(
    game: Game,
    player: Player,
    opponent: Player,
    n_games: int,
    n_random_moves: int,
    rng: np.random.Generator,
) -> MatchResult:
    """Count the results for `player`, who starts half of the games.

    The first moves are random, otherwise all the games could be the same.
    """
    boards = np.zeros((n_games, game.n_cells), dtype=np.int8)
    player_to_move = np.arange(n_games) % 2 == 0
    random_moves = random_player(game, rng)
    wins = draws = losses = turn = 0

    while len(boards) > 0:
        if turn < n_random_moves:
            actions = random_moves(boards)
        else:
            actions = np.zeros(len(boards), dtype=np.int64)
            for chooser, theirs in (
                (player, player_to_move),
                (opponent, ~player_to_move),
            ):
                if theirs.any():
                    actions[theirs] = chooser(boards[theirs])

        boards = np.stack(
            [play(game, b, a) for b, a in zip(boards, actions, strict=True)]
        )
        won = np.array([has_lost(game, board) for board in boards])
        drawn = ~won & np.array([is_full(board) for board in boards])
        wins += int((won & player_to_move).sum())
        losses += int((won & ~player_to_move).sum())
        draws += int(drawn.sum())

        ongoing = ~(won | drawn)
        boards, player_to_move = boards[ongoing], ~player_to_move[ongoing]
        turn += 1

    return MatchResult(wins, draws, losses)
