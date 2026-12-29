import numpy as np

from games_ai.players import minimax_player, play_match, random_player
from games_ai.rules import GAMES


def test_full_minimax_never_loses_at_tic_tac_toe() -> None:
    game, rng = GAMES["tic-tac-toe"], np.random.default_rng(0)
    perfect = minimax_player(game, depth=9, rng=rng)
    against_random = play_match(game, perfect, random_player(game, rng), 100, 0, rng)
    assert against_random.losses == 0
    assert against_random.wins > 50
    assert play_match(game, perfect, perfect, 20, 0, rng).draws == 20


def test_minimax_sees_a_win_on_the_last_move_it_looks_at() -> None:
    board = np.zeros((1, 42), dtype=np.int8)
    board[0, [35, 36, 37]] = 1
    minimax = minimax_player(GAMES["4-in-a-row"], 1, np.random.default_rng(0))
    assert minimax(board).tolist() == [3]
