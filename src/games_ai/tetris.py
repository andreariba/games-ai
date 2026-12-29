"""Tetris, where an action is the place where the piece lands.

A board has 1 in the full cells and 0 in the empty ones, row by row from the top.
Choosing the final place, instead of each small movement, makes the game much
easier to learn: the result of an action is visible immediately.
"""

import numpy as np
from numba import prange
from numpy.typing import NDArray

from games_ai.compiled import compiled, compiled_in_parallel

ROWS = 20
COLUMNS = 10

Boards = NDArray[np.int8]

# The same pieces of the web page.
DRAWINGS = {
    "L": ["##", "#.", "#."],
    "Z": [".##", "##."],
    "T": [".#.", "###"],
    "O": ["##", "##"],
    "I": ["####"],
}


def list_rotations(drawing: list[str]) -> list[NDArray[np.int64]]:
    """Return the (row, column) of the 4 cells, for each different rotation."""
    shape = np.array([[cell == "#" for cell in row] for row in drawing])
    rotations: list[NDArray[np.int64]] = []
    for n_turns in range(4):
        cells = np.argwhere(np.rot90(shape, n_turns))
        if not any(np.array_equal(cells, known) for known in rotations):
            rotations.append(cells)
    return rotations


ROTATIONS = [list_rotations(drawing) for drawing in DRAWINGS.values()]
N_PIECES = len(ROTATIONS)
N_ROTATIONS = np.array([len(rotations) for rotations in ROTATIONS])
# Dimensions: (piece, rotation, cell, row or column). Unused rotations stay at 0.
PIECE_CELLS = np.zeros((N_PIECES, 4, 4, 2), dtype=np.int64)
for piece, rotations in enumerate(ROTATIONS):
    PIECE_CELLS[piece, : len(rotations)] = rotations

N_ACTIONS = 4 * COLUMNS  # a rotation and a column


@compiled_in_parallel
def try_all_actions(
    boards: Boards, pieces: NDArray[np.int64]
) -> tuple[Boards, NDArray[np.int64], NDArray[np.bool_]]:
    """For each game and action, return the next board, the lines and if it is legal."""
    n_games = len(boards)
    next_boards = np.zeros((n_games, N_ACTIONS, ROWS, COLUMNS), dtype=np.int8)
    lines = np.zeros((n_games, N_ACTIONS), dtype=np.int64)
    legal = np.zeros((n_games, N_ACTIONS), dtype=np.bool_)
    for game in prange(n_games):
        for rotation in range(N_ROTATIONS[pieces[game]]):
            cells = PIECE_CELLS[pieces[game], rotation]
            for column in range(COLUMNS):
                if not fits(boards[game], cells, 0, column):
                    continue
                action = rotation * COLUMNS + column
                legal[game, action] = True
                next_boards[game, action] = drop(boards[game], cells, column)
                lines[game, action] = clear_lines(next_boards[game, action])
    return next_boards, lines, legal


@compiled
def fits(
    board: NDArray[np.int8], cells: NDArray[np.int64], row: int, column: int
) -> bool:
    for i in range(len(cells)):
        cell_row, cell_column = row + cells[i, 0], column + cells[i, 1]
        if cell_row >= ROWS or cell_column >= COLUMNS:
            return False
        if board[cell_row, cell_column] != 0:
            return False
    return True


@compiled
def drop(
    board: NDArray[np.int8], cells: NDArray[np.int64], column: int
) -> NDArray[np.int8]:
    row = 0
    while fits(board, cells, row + 1, column):
        row += 1
    next_board = board.copy()
    for i in range(len(cells)):
        next_board[row + cells[i, 0], column + cells[i, 1]] = 1
    return next_board


@compiled
def clear_lines(board: NDArray[np.int8]) -> int:
    """Remove the full rows, move down the ones above, and count them."""
    n_lines = 0
    for row in range(ROWS):
        if np.all(board[row] == 1):
            n_lines += 1
            for above in range(row, 0, -1):
                board[above] = board[above - 1]
            board[0] = 0
    return n_lines


@compiled_in_parallel
def describe(boards: Boards) -> NDArray[np.float32]:
    """Summarise each board: the height of every column, and the holes below it."""
    descriptions = np.zeros((len(boards), 2 * COLUMNS), dtype=np.float32)
    for i in prange(len(boards)):
        for column in range(COLUMNS):
            height = 0
            holes = 0
            for row in range(ROWS):
                if boards[i, row, column] != 0:
                    height = max(height, ROWS - row)
                elif height > 0:
                    holes += 1
            descriptions[i, column] = height
            descriptions[i, COLUMNS + column] = holes
    return descriptions
