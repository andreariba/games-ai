import numpy as np
import pytest
import torch

from games_ai.axelrod import (
    COOPERATE,
    DEFECT,
    OPPONENTS,
    US,
    play_round,
    start_games,
    tit_for_tat,
)
from games_ai.axelrod_learning import (
    QLearningSettings,
    QNetwork,
    QTable,
    average_payoff,
    learn,
)


def test_payoffs_and_history() -> None:
    ours = np.array([DEFECT, COOPERATE, DEFECT, COOPERATE], dtype=np.int8)
    theirs = np.array([COOPERATE, COOPERATE, DEFECT, DEFECT], dtype=np.int8)
    history, payoffs = play_round(start_games(4, memory=3), ours, theirs)
    np.testing.assert_allclose(payoffs, [1.0, 0.6, 0.2, 0.0])
    assert history[:, 0, US].tolist() == ours.tolist()
    assert (history[:, 1:] == 0).all()


def test_tit_for_tat_copies_our_last_move() -> None:
    rng = np.random.default_rng(0)
    history = start_games(2, memory=1)
    assert tit_for_tat(history, rng).tolist() == [COOPERATE, COOPERATE]
    history[:, 0, US] = [COOPERATE, DEFECT]
    assert tit_for_tat(history, rng).tolist() == [COOPERATE, DEFECT]


def test_table_has_a_different_row_for_each_history() -> None:
    values = np.array([-1, 0, 1], dtype=np.int8)
    states = np.stack(np.meshgrid(*[values] * 4), axis=-1).reshape(-1, 2, 2)
    q_table = QTable(memory=2)
    assert len(set(q_table.find_rows(states).tolist())) == len(q_table.table) == 81


@pytest.mark.parametrize(("discount", "payoff"), [(0.5, 0.5), (0.9, 0.6)])
def test_cooperation_needs_a_high_discount(discount: float, payoff: float) -> None:
    """In theory it is better to cooperate with tit for tat only above 2/3."""
    rng = np.random.default_rng(0)
    q_table = QTable(memory=1)
    learn(q_table, [tit_for_tat], 1, QLearningSettings(discount=discount), rng)
    assert average_payoff(q_table, tit_for_tat, 1, rng) == pytest.approx(payoff, 0.02)


def test_network_learns_to_exploit() -> None:
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    opponent = OPPONENTS["always cooperate"]
    q_network = QNetwork(memory=2)
    learn(q_network, [opponent], 2, QLearningSettings(n_matches=30), rng)
    assert average_payoff(q_network, opponent, 2, rng) == pytest.approx(1.0)
