import numpy as np

from games_ai.network import uniform_evaluator
from games_ai.rules import GAMES, has_lost, play
from games_ai.self_play import Examples, add_mirrored, play_games


def test_results_alternate_and_the_last_mover_wins() -> None:
    game = GAMES["4-in-a-row"]
    examples = play_games(
        game,
        uniform_evaluator(game),
        n_games=1,
        n_simulations=30,
        n_random_moves=4,
        rng=np.random.default_rng(0),
    )
    last_action = examples.policies[-1].argmax()
    won = has_lost(game, play(game, examples.boards[-1], last_action))
    assert examples.results[-1] == (1 if won else 0)
    assert (examples.results[1:] == -examples.results[:-1]).all()
    assert (np.abs(examples.boards).sum(axis=1) == np.arange(len(examples))).all()


def test_mirrored_examples() -> None:
    game = GAMES["4-in-a-row"]
    board = play(game, np.zeros(42, dtype=np.int8), 0)
    policy = np.eye(7, dtype=np.float32)[1]
    examples = Examples(board[None], policy[None], np.ones(1, dtype=np.float32))
    mirrored = add_mirrored(game, examples)
    assert len(mirrored) == 2
    assert mirrored.boards[1].tolist() == play(game, board * 0, 6).tolist()
    assert mirrored.policies[1].argmax() == 5
