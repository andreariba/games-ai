"""Check the models used by the web pages."""

import numpy as np
import pytest

from games_ai.cli import MODEL_PATHS
from games_ai.export import load_onnx
from games_ai.players import Player, network_player, play_match, random_player
from games_ai.rules import GAMES, Board, has_lost, is_full, is_legal, play

TIC_TAC_TOE = GAMES["tic-tac-toe"]


def count_lost_games(player: Player, board: Board, player_moves: bool) -> int:
    """Try every possible move of the opponent, until the end of the game."""
    if has_lost(TIC_TAC_TOE, board):
        return 1 if player_moves else 0
    if is_full(board):
        return 0
    if player_moves:
        actions = [int(player(board[None])[0])]
    else:
        actions = [action for action in range(9) if is_legal(board, action)]
    return sum(
        count_lost_games(player, play(TIC_TAC_TOE, board, action), not player_moves)
        for action in actions
    )


@pytest.mark.parametrize("player_starts", [True, False])
def test_tic_tac_toe_model_never_loses(player_starts: bool) -> None:
    evaluate = load_onnx(MODEL_PATHS["tic-tac-toe"])
    player = network_player(TIC_TAC_TOE, evaluate)
    empty = np.zeros(9, dtype=np.int8)
    assert count_lost_games(player, empty, player_starts) == 0


def test_four_in_a_row_model_beats_random_moves() -> None:
    game, rng = GAMES["4-in-a-row"], np.random.default_rng(0)
    player = network_player(game, load_onnx(MODEL_PATHS["4-in-a-row"]))
    result = play_match(game, player, random_player(game, rng), 100, 0, rng)
    assert result.wins >= 98
