"""Monte Carlo Tree Search over many games at the same time.

The network is much faster on one big batch than on many single boards. So every
game grows its own tree, and at each step the network evaluates one new board per
game, all together.
"""

from collections.abc import Callable
from typing import NamedTuple

import numpy as np
from numba import prange
from numpy.typing import NDArray

from games_ai.compiled import compiled, compiled_in_parallel
from games_ai.rules import Game, has_lost, is_full, is_legal, play

Boards = NDArray[np.int8]
Floats = NDArray[np.float32]

# Given the boards, return the probabilities of the actions and the expected
# results (from -1 for a loss to 1 for a win), both for the player to move.
Evaluator = Callable[[Boards], tuple[Floats, Floats]]

EXPLORATION = 1.5
NOISE_WEIGHT = 0.25
NOISE_CONCENTRATION = 1.0

ROOT = 0
NO_NODE = -1

ONGOING = 0
LOST = 1
DRAWN = 2


class Trees(NamedTuple):
    """One tree per game. The first two dimensions are always (game, node)."""

    boards: Boards
    status: NDArray[np.int8]
    parents: NDArray[np.int32]
    children: NDArray[np.int32]  # one per action
    priors: Floats  # one per action
    visits: NDArray[np.int32]
    total_values: Floats  # for the player to move at the node
    sizes: NDArray[np.int32]  # number of nodes in each tree


def search(
    game: Game,
    boards: Boards,
    evaluate: Evaluator,
    n_simulations: int,
    noise: np.random.Generator | None = None,
) -> NDArray[np.int32]:
    """Count how often each action was explored from each board.

    The more an action is explored, the better it is. The noise makes the search
    try unusual actions, which is useful only while learning.
    """
    trees = plant_trees(game, boards, n_simulations)
    priors, _ = evaluate(boards)
    if noise is not None:
        concentration = np.full(game.n_actions, NOISE_CONCENTRATION)
        random_priors = noise.dirichlet(concentration, size=len(boards))
        priors = (1 - NOISE_WEIGHT) * priors + NOISE_WEIGHT * random_priors
    set_root_priors(trees, priors.astype(np.float32))

    every_tree = np.arange(len(boards))
    for _ in range(n_simulations):
        leaves = add_leaves(game, trees)
        priors, values = evaluate(trees.boards[every_tree, leaves])
        update_trees(trees, leaves, priors, values)

    return count_root_visits(trees)


def plant_trees(game: Game, boards: Boards, n_simulations: int) -> Trees:
    shape = (len(boards), n_simulations + 1)
    trees = Trees(
        boards=np.zeros((*shape, game.n_cells), dtype=np.int8),
        status=np.full(shape, ONGOING, dtype=np.int8),
        parents=np.full(shape, NO_NODE, dtype=np.int32),
        children=np.full((*shape, game.n_actions), NO_NODE, dtype=np.int32),
        priors=np.zeros((*shape, game.n_actions), dtype=np.float32),
        visits=np.zeros(shape, dtype=np.int32),
        total_values=np.zeros(shape, dtype=np.float32),
        sizes=np.ones(len(boards), dtype=np.int32),
    )
    trees.boards[:, ROOT] = boards
    return trees


@compiled_in_parallel
def set_root_priors(trees: Trees, priors: Floats) -> None:
    for tree in prange(len(priors)):
        set_priors(trees, tree, ROOT, priors[tree])


@compiled_in_parallel
def add_leaves(game: Game, trees: Trees) -> NDArray[np.int32]:
    """In each tree, walk down to a node that is new or where the game is over."""
    n_trees = len(trees.sizes)
    leaves = np.zeros(n_trees, dtype=np.int32)
    for tree in prange(n_trees):
        node = ROOT
        while trees.status[tree, node] == ONGOING:
            action = select_action(trees, tree, node)
            child = trees.children[tree, node, action]
            if child == NO_NODE:
                node = add_child(game, trees, tree, node, action)
                break
            node = child
        leaves[tree] = node
    return leaves


@compiled_in_parallel
def update_trees(
    trees: Trees, leaves: NDArray[np.int32], priors: Floats, values: Floats
) -> None:
    """Store what the network thinks of the leaves, and tell their ancestors."""
    for tree in prange(len(leaves)):
        leaf = leaves[tree]
        status = trees.status[tree, leaf]
        if status == LOST:
            value = -1.0
        elif status == DRAWN:
            value = 0.0
        else:
            value = float(values[tree])
            set_priors(trees, tree, leaf, priors[tree])
        backpropagate(trees, tree, leaf, value)


@compiled
def select_action(trees: Trees, tree: int, node: int) -> int:
    """Balance the actions that look good with the ones explored the least."""
    best_score = -np.inf
    best_action = NO_NODE
    exploration = EXPLORATION * np.sqrt(trees.visits[tree, node] + 1)
    for action in range(trees.children.shape[2]):
        if not is_legal(trees.boards[tree, node], action):
            continue
        child = trees.children[tree, node, action]
        visits = 0
        value = 0.0
        if child != NO_NODE:
            visits = trees.visits[tree, child]
            # What is good for the opponent is bad for us.
            value = -trees.total_values[tree, child] / visits
        prior = trees.priors[tree, node, action]
        score = value + exploration * prior / (1 + visits)
        if score > best_score:
            best_score = score
            best_action = action
    return best_action


@compiled
def add_child(game: Game, trees: Trees, tree: int, parent: int, action: int) -> int:
    child = int(trees.sizes[tree])
    trees.sizes[tree] += 1
    trees.children[tree, parent, action] = child
    trees.parents[tree, child] = parent

    board = play(game, trees.boards[tree, parent], action)
    trees.boards[tree, child] = board
    if has_lost(game, board):
        trees.status[tree, child] = LOST
    elif is_full(board):
        trees.status[tree, child] = DRAWN
    return child


@compiled
def set_priors(trees: Trees, tree: int, node: int, priors: Floats) -> None:
    """Keep only the legal actions, and make their probabilities sum to 1."""
    total = 0.0
    n_legal = 0
    for action in range(len(priors)):
        if is_legal(trees.boards[tree, node], action):
            total += priors[action]
            n_legal += 1
    for action in range(len(priors)):
        if is_legal(trees.boards[tree, node], action):
            prior = priors[action] / total if total > 0 else 1 / n_legal
            trees.priors[tree, node, action] = prior


@compiled
def backpropagate(trees: Trees, tree: int, node: int, value: float) -> None:
    while node != NO_NODE:
        trees.visits[tree, node] += 1
        trees.total_values[tree, node] += value
        value = -value  # the parent belongs to the other player
        node = trees.parents[tree, node]


@compiled
def count_root_visits(trees: Trees) -> NDArray[np.int32]:
    n_trees, _, n_actions = trees.children.shape
    counts = np.zeros((n_trees, n_actions), dtype=np.int32)
    for tree in range(n_trees):
        for action in range(n_actions):
            child = trees.children[tree, ROOT, action]
            if child != NO_NODE:
                counts[tree, action] = trees.visits[tree, child]
    return counts
