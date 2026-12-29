"""Save the network as an ONNX file, which both Python and the browser can run."""

from pathlib import Path

import numpy as np
import onnx
import onnxruntime
import torch
from torch import Tensor, nn

from games_ai.network import AlphaZeroNetwork
from games_ai.rules import Game
from games_ai.search import Boards, Evaluator, Floats
from games_ai.tetris import COLUMNS, describe
from games_ai.tetris_learning import DescriptionNetwork


class ExportedNetwork(nn.Module):
    """Same network, but the policy is made of probabilities."""

    def __init__(self, network: AlphaZeroNetwork) -> None:
        super().__init__()
        self.network = network

    def forward(self, boards: Tensor) -> tuple[Tensor, Tensor]:
        policy, values = self.network(boards)
        return torch.softmax(policy, dim=1), values


class ExportedTetrisNetwork(nn.Module):
    """Same network, but the page describes the boards, as `describe` does."""

    def __init__(self, network: DescriptionNetwork) -> None:
        super().__init__()
        self.network = network

    def forward(self, descriptions: Tensor) -> Tensor:
        values: Tensor = self.network.value(self.network.layers(descriptions / 10))
        return values.squeeze(1)


class LoadedTetrisNetwork(nn.Module):
    """Use an ONNX file as if it was the network that was trained."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.session = onnxruntime.InferenceSession(path)

    def forward(self, boards: Tensor) -> Tensor:
        descriptions = describe(boards.numpy())
        (values,) = self.session.run(None, {"descriptions": descriptions})
        return torch.from_numpy(values)


def save_onnx(game: Game, network: AlphaZeroNetwork, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    device = next(network.parameters()).device
    exported = ExportedNetwork(network).cpu().eval()
    torch.onnx.export(
        exported,
        (torch.zeros(2, game.n_cells),),
        path,
        input_names=["boards"],
        output_names=["policy", "values"],
        dynamic_shapes=({0: torch.export.Dim("n_boards")},),
        external_data=False,
        dynamo=True,
        verbose=False,
    )
    remove_debug_information(path)
    network.to(device)


def save_tetris_onnx(network: DescriptionNetwork, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.onnx.export(
        ExportedTetrisNetwork(network).eval(),
        (torch.zeros(2, 2 * COLUMNS),),
        path,
        input_names=["descriptions"],
        output_names=["values"],
        dynamic_shapes=({0: torch.export.Dim("n_boards")},),
        external_data=False,
        dynamo=True,
        verbose=False,
    )
    remove_debug_information(path)


def remove_debug_information(path: Path) -> None:
    """PyTorch writes where each operation comes from, with the paths of our files."""
    model = onnx.load(path)
    for item in [*model.graph.node, *model.graph.value_info, *model.graph.input]:
        del item.metadata_props[:]
        item.doc_string = ""
    onnx.save(model, path)


def load_onnx(path: Path) -> Evaluator:
    session = onnxruntime.InferenceSession(path)

    def evaluate(boards: Boards) -> tuple[Floats, Floats]:
        policy, values = session.run(None, {"boards": boards.astype(np.float32)})
        return policy, values

    return evaluate
