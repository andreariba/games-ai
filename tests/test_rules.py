import numpy as np
import pytest

from games_ai.rules import GAMES, Board, has_lost, is_full, is_legal, play

FOUR_IN_A_ROW = GAMES["4-in-a-row"]


def empty_board() -> Board:
    return np.zeros(FOUR_IN_A_ROW.n_cells, dtype=np.int8)


@pytest.mark.parametrize(("name", "n_lines"), [("tic-tac-toe", 8), ("4-in-a-row", 69)])
def test_number_of_winning_lines(name: str, n_lines: int) -> None:
    assert len(GAMES[name].winning_lines) == n_lines


def test_lines_do_not_wrap_around_the_border() -> None:
    board = empty_board()
    board[[39, 40, 41, 32]] = -1
    board[[5, 6, 7, 8]] = -1
    assert not has_lost(FOUR_IN_A_ROW, board)


@pytest.mark.parametrize(
    "cells", [[35, 36, 37, 38], [0, 7, 14, 21], [0, 8, 16, 24], [3, 9, 15, 21]]
)
def test_lines_in_every_direction(cells: list[int]) -> None:
    board = empty_board()
    board[cells] = -1
    assert has_lost(FOUR_IN_A_ROW, board)
    assert not has_lost(FOUR_IN_A_ROW, -board)


def test_pieces_fall_and_the_view_switches_to_the_other_player() -> None:
    board = play(FOUR_IN_A_ROW, empty_board(), 3)
    assert board[38] == -1
    board = play(FOUR_IN_A_ROW, board, 3)
    assert board[38] == 1
    assert board[31] == -1


def test_full_column_is_not_legal() -> None:
    board = empty_board()
    for _ in range(FOUR_IN_A_ROW.rows):
        assert is_legal(board, 2)
        board = play(FOUR_IN_A_ROW, board, 2)
    assert not is_legal(board, 2)
    assert not is_full(board)


def test_tic_tac_toe_pieces_stay_where_they_are_played() -> None:
    board = play(GAMES["tic-tac-toe"], np.zeros(9, dtype=np.int8), 4)
    assert board.tolist() == [0, 0, 0, 0, -1, 0, 0, 0, 0]
