from pathlib import Path

import numpy as np
import pytest
import torch

from games_ai.export import load_onnx, save_onnx
from games_ai.network import AlphaZeroNetwork, network_evaluator, uniform_evaluator
from games_ai.rules import GAMES
from games_ai.self_play import play_games
from games_ai.training import TrainingSettings, fit, train

CPU = torch.device("cpu")


@pytest.mark.parametrize("name", list(GAMES))
def test_train_and_export(name: str, tmp_path: Path) -> None:
    game = GAMES[name]
    settings = TrainingSettings(
        n_filters=8,
        n_blocks=1,
        n_rounds=2,
        games_per_round=8,
        n_simulations=10,
        n_random_moves=4,
        steps_per_round=20,
        batch_size=32,
    )
    network = AlphaZeroNetwork(game, settings.n_filters, settings.n_blocks)
    rng = np.random.default_rng(0)
    reports = list(train(game, network, settings, CPU, rng))
    assert [report.number for report in reports] == [1, 2]

    save_onnx(game, network, tmp_path / "model.onnx")
    assert b".py" not in (tmp_path / "model.onnx").read_bytes()
    boards = rng.integers(-1, 2, size=(5, game.n_cells), dtype=np.int8)
    expected_policy, expected_values = network_evaluator(network, CPU)(boards)
    policy, values = load_onnx(tmp_path / "model.onnx")(boards)
    np.testing.assert_allclose(policy, expected_policy, atol=1e-5)
    np.testing.assert_allclose(values, expected_values, atol=1e-5)


def test_fit_learns_the_examples() -> None:
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    game = GAMES["tic-tac-toe"]
    examples = play_games(game, uniform_evaluator(game), 32, 20, 9, rng)
    network = AlphaZeroNetwork(game, n_filters=8, n_blocks=1)
    optimizer = torch.optim.Adam(network.parameters(), lr=1e-2)
    first = fit(network, optimizer, examples, 20, 64, CPU, rng)
    last = fit(network, optimizer, examples, 20, 64, CPU, rng)
    assert last[0] < first[0]
    assert last[1] < first[1]
