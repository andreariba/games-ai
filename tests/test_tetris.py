import numpy as np
import torch

from games_ai.tetris import (
    COLUMNS,
    DRAWINGS,
    N_ROTATIONS,
    ROWS,
    describe,
    try_all_actions,
)
from games_ai.tetris_learning import (
    DescriptionNetwork,
    TetrisSettings,
    learn,
    play_games,
    punish_holes,
)

PIECES = {name: number for number, name in enumerate(DRAWINGS)}


def empty_boards(n_boards: int = 1) -> np.ndarray:
    return np.zeros((n_boards, ROWS, COLUMNS), dtype=np.int8)


def test_number_of_rotations_and_placements() -> None:
    assert dict(zip(DRAWINGS, N_ROTATIONS.tolist(), strict=True)) == {
        "L": 4,
        "Z": 2,
        "T": 4,
        "O": 1,
        "I": 2,
    }
    _, _, legal = try_all_actions(empty_boards(5), np.arange(5))
    assert legal.sum(axis=1).tolist() == [34, 17, 34, 9, 17]


def test_lines_are_cleared_and_the_rest_moves_down() -> None:
    boards = empty_boards()
    boards[0, -1, 4:] = 1
    boards[0, -2, 9] = 1
    next_boards, lines, _ = try_all_actions(boards, np.array([PIECES["I"]]))
    assert lines[0, 0] == 1
    assert np.argwhere(next_boards[0, 0]).tolist() == [[ROWS - 1, 9]]


def test_no_legal_action_when_the_board_is_full_to_the_top() -> None:
    boards = empty_boards()
    boards[0, :, ::2] = 1
    _, _, legal = try_all_actions(boards, np.array([PIECES["O"]]))
    assert not legal.any()


def test_new_holes_are_punished_and_uncovered_ones_are_paid_back() -> None:
    before, after = empty_boards(), empty_boards()
    after[0, ROWS - 3, 2] = 1  # there are 2 empty cells below
    assert describe(after)[0, [2, COLUMNS + 2]].tolist() == [3, 2]
    no_lines = np.zeros(1, dtype=np.int64)
    np.testing.assert_allclose(punish_holes(before, after, no_lines), -0.2)
    np.testing.assert_allclose(punish_holes(after, before, no_lines), 0.2)


def test_learning_beats_random_moves() -> None:
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    network = DescriptionNetwork()
    settings = TetrisSettings(n_steps=300, n_games=64)
    for _ in learn(network, punish_holes, settings, rng):
        pass
    discount = settings.discount
    learned = play_games(network, punish_holes, discount, 50, 100, rng)
    at_random = play_games(None, punish_holes, discount, 50, 100, rng)
    assert learned.mean() > at_random.mean() + 1
