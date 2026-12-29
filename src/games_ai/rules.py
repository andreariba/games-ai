"""Rules of the games played on a grid: get enough pieces in a line to win.

A board is a flat array, row by row from the top, seen by the player to move:
1 is their piece, -1 is the opponent's piece and 0 is an empty cell.

The functions marked with @compiled are compiled by Numba, because the search calls
them millions of times.
"""

from typing import NamedTuple

import numpy as np
from numpy.typing import NDArray

from games_ai.compiled import compiled

Board = NDArray[np.int8]


class Game(NamedTuple):
    rows: int
    columns: int
    pieces_fall: bool
    winning_lines: NDArray[np.int64]

    @property
    def n_cells(self) -> int:
        return self.rows * self.columns

    @property
    def n_actions(self) -> int:
        """An action is a column if the pieces fall, otherwise a cell."""
        return self.columns if self.pieces_fall else self.n_cells


def create_game(rows: int, columns: int, line_length: int, pieces_fall: bool) -> Game:
    lines = find_winning_lines(rows, columns, line_length)
    return Game(rows, columns, pieces_fall, lines)


def find_winning_lines(rows: int, columns: int, length: int) -> NDArray[np.int64]:
    """List the cells of every horizontal, vertical and diagonal line."""
    directions = [(0, 1), (1, 0), (1, 1), (1, -1)]
    lines = []
    for row in range(rows):
        for column in range(columns):
            for row_step, column_step in directions:
                last_row = row + (length - 1) * row_step
                last_column = column + (length - 1) * column_step
                if last_row < rows and 0 <= last_column < columns:
                    first_cell = row * columns + column
                    step = row_step * columns + column_step
                    lines.append([first_cell + i * step for i in range(length)])
    return np.array(lines, dtype=np.int64)


GAMES = {
    "tic-tac-toe": create_game(rows=3, columns=3, line_length=3, pieces_fall=False),
    "4-in-a-row": create_game(rows=6, columns=7, line_length=4, pieces_fall=True),
}


@compiled
def is_legal(board: Board, action: int) -> bool:
    # When pieces fall, cell number `action` is the top of that column.
    return bool(board[action] == 0)


@compiled
def play(game: Game, board: Board, action: int) -> Board:
    """Return the board after the move, seen by the other player."""
    cell = action
    if game.pieces_fall:
        cell += (game.rows - 1) * game.columns
        while board[cell] != 0:
            cell -= game.columns
    next_board = -board
    next_board[cell] = -1
    return next_board


@compiled
def has_lost(game: Game, board: Board) -> bool:
    """Tell if the opponent, who has just moved, completed a line."""
    for line in game.winning_lines:
        completed = True
        for cell in line:
            if board[cell] != -1:
                completed = False
                break
        if completed:
            return True
    return False


@compiled
def is_full(board: Board) -> bool:
    return bool(np.all(board != 0))
