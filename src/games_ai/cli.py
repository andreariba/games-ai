"""Command line: train the AIs, and measure how well they play."""

import argparse
import time
from pathlib import Path

import numpy as np
import torch

from games_ai.export import (
    LoadedTetrisNetwork,
    load_onnx,
    save_onnx,
    save_tetris_onnx,
)
from games_ai.network import AlphaZeroNetwork, best_device
from games_ai.players import (
    minimax_player,
    network_player,
    play_match,
    random_player,
    search_player,
)
from games_ai.rules import GAMES
from games_ai.tetris_learning import (
    DescriptionNetwork,
    TetrisSettings,
    learn,
    play_games,
    punish_holes,
)
from games_ai.training import SETTINGS, train

# The web pages load the models from here.
MODEL_PATHS = {
    "tic-tac-toe": Path("tic-tac-toe/model/alphazero.onnx"),
    "4-in-a-row": Path("4_in_a_row/model/alphazero.onnx"),
    "tetris": Path("tetris/model/q_network.onnx"),
}
TETRIS_SETTINGS = TetrisSettings(n_steps=6000)
N_TETRIS_GAMES = 100
MAX_TETRIS_PIECES = 5000
N_EVALUATION_GAMES = 200
N_EVALUATION_SIMULATIONS = 100
MINIMAX_DEPTH = 4


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["train", "evaluate"])
    parser.add_argument("game", choices=list(MODEL_PATHS))
    parser.add_argument("--model", type=Path, help="ONNX file to write or read")
    parser.add_argument("--seed", type=int, default=0)
    arguments = parser.parse_args()

    model_path = arguments.model or MODEL_PATHS[arguments.game]
    if arguments.game == "tetris":
        if arguments.command == "train":
            train_tetris(model_path, arguments.seed)
        evaluate_tetris(model_path, arguments.seed)
        return
    if arguments.command == "train":
        train_model(arguments.game, model_path, arguments.seed)
    evaluate_model(arguments.game, model_path, arguments.seed)


def train_model(game_name: str, model_path: Path, seed: int) -> None:
    game, settings, device = GAMES[game_name], SETTINGS[game_name], best_device()
    torch.manual_seed(seed)
    network = AlphaZeroNetwork(game, settings.n_filters, settings.n_blocks)
    print(f"Training {game_name} on {device}", flush=True)

    start = time.perf_counter()
    for report in train(game, network, settings, device, np.random.default_rng(seed)):
        print(
            f"Round {report.number}/{settings.n_rounds}:"
            f" {report.n_new_examples} new positions,"
            f" policy loss {report.policy_loss:.3f},"
            f" value loss {report.value_loss:.3f},"
            f" {time.perf_counter() - start:.0f} seconds",
            flush=True,
        )
    save_onnx(game, network, model_path)
    print(f"Saved {model_path}")


def evaluate_model(game_name: str, model_path: Path, seed: int) -> None:
    game, evaluate = GAMES[game_name], load_onnx(model_path)
    rng = np.random.default_rng(seed)
    players = {
        "network alone": network_player(game, evaluate),
        "network and search": search_player(game, evaluate, N_EVALUATION_SIMULATIONS),
    }
    opponents = {
        "random": random_player(game, rng),
        "minimax": minimax_player(game, MINIMAX_DEPTH, rng),
    }
    for player_name, player in players.items():
        for opponent_name, opponent in opponents.items():
            result = play_match(
                game, player, opponent, N_EVALUATION_GAMES, n_random_moves=2, rng=rng
            )
            print(f"{player_name} against {opponent_name}: {result}")


def train_tetris(model_path: Path, seed: int) -> None:
    torch.manual_seed(seed)
    network = DescriptionNetwork()
    rng = np.random.default_rng(seed)
    for progress in learn(network, punish_holes, TETRIS_SETTINGS, rng, 500):
        print(
            f"Step {progress.step}/{TETRIS_SETTINGS.n_steps}:"
            f" {progress.lines_per_game:.1f} lines per game",
            flush=True,
        )
    save_tetris_onnx(network, model_path)
    print(f"Saved {model_path}")


def evaluate_tetris(model_path: Path, seed: int) -> None:
    lines = play_games(
        LoadedTetrisNetwork(model_path),
        punish_holes,
        TETRIS_SETTINGS.discount,
        N_TETRIS_GAMES,
        MAX_TETRIS_PIECES,
        np.random.default_rng(seed),
    )
    print(
        f"{lines.mean():.0f} lines per game, from {lines.min()} to {lines.max()}"
        f" (games stop after {MAX_TETRIS_PIECES} pieces)"
    )
