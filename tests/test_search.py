import numpy as np

from games_ai.network import uniform_evaluator
from games_ai.rules import GAMES
from games_ai.search import Boards, Evaluator, Floats, search

FOUR_IN_A_ROW = GAMES["4-in-a-row"]


def test_finds_the_winning_move_and_the_block() -> None:
    board = np.zeros((1, 42), dtype=np.int8)
    board[0, [35, 28, 21]] = 1
    board[0, [36, 41, 34]] = -1
    boards = np.concatenate([board, -board])
    visits = search(FOUR_IN_A_ROW, boards, uniform_evaluator(FOUR_IN_A_ROW), 400)
    assert visits.argmax(axis=1).tolist() == [0, 0]


def test_every_simulation_is_counted_and_illegal_actions_are_ignored() -> None:
    boards = np.zeros((1, 42), dtype=np.int8)
    boards[0, 2::7] = [1, -1, 1, -1, 1, -1]
    visits = search(FOUR_IN_A_ROW, boards, uniform_evaluator(FOUR_IN_A_ROW), 50)
    assert visits.sum() == 50
    assert visits[0, 2] == 0


def test_the_value_of_the_network_guides_the_search() -> None:
    """The old search ignored it, so the network could not learn from its results."""

    def likes_the_last_column(sign: int) -> Evaluator:
        def evaluate(boards: Boards) -> tuple[Floats, Floats]:
            policy = np.full((len(boards), 7), 1 / 7, dtype=np.float32)
            one_piece = (boards != 0).sum(axis=1) == 1
            values = -sign * (one_piece & (boards[:, 41] != 0)).astype(np.float32)
            return policy, values

        return evaluate

    boards = np.zeros((1, 42), dtype=np.int8)
    good = search(FOUR_IN_A_ROW, boards, likes_the_last_column(1), 20)
    bad = search(FOUR_IN_A_ROW, boards, likes_the_last_column(-1), 20)
    assert good[0].argmax() == 6
    assert bad[0].argmin() == 6
