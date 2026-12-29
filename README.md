# Games and AI

Web interfaces in HTML, css and javascript for 

1. Tic-Tac-Toe
2. 4-in-a-row
3. Tetris

This repository is a collection of AI algorithm to play games, you can play against the AIs at the github pages https://andreariba.github.io/games-ai. Currently, the implemented algorithms include

| Game        | minimax                        | Monte Carlo Tree Search | AlphaZero-like NN  | Deep Q-learning    |
| :---------: | :----------------------------: | :---------------------: | :----------------: | :----------------: |
| Tic-Tac-Toe | :heavy_check_mark: full depth  | in progress             | :heavy_check_mark: | not planned      |
| 4-in-a-row  | :heavy_check_mark: depth=4     | in progress             | :heavy_check_mark: | not planned     |
| Tetris      | not planned                    | in progress             | in progress        | :heavy_check_mark: |
| Axelrod     | not planned                    | not planned             | not planned        | :heavy_check_mark: only in Python |

On the Tetris page the AI plays alone, and you can change its speed. You can also play yourself.

The pages also include a sudoku solver, and there are first experiments with chess and with the Axelrod tournament (the repeated prisoner's dilemma).

## Play locally

The pages have to be served by a web server, for example with Docker:

```bash
docker compose up
```

Then open http://localhost:9080.

## Train the AIs

The AlphaZero-like AIs of Tic-Tac-Toe and 4-in-a-row are written in Python, with [PyTorch](https://pytorch.org) for the neural network and [Numba](https://numba.pydata.org) for the tree search. Install [uv](https://docs.astral.sh/uv/), then:

```bash
uv sync
uv run games-ai train tic-tac-toe     # about 30 seconds on an Apple M5
uv run games-ai train 4-in-a-row      # about 40 minutes on an Apple M5
uv run games-ai train tetris          # about 30 seconds on an Apple M5
uv run games-ai evaluate 4-in-a-row   # play against random moves and minimax
```

`train` replaces the model used by the web page, `<game>/model/alphazero.onnx` (`tetris/model/q_network.onnx` for Tetris). Use `--model <file>` to write it somewhere else.

Tetris uses Q-learning, explained in [its notebook](notebooks/q_learning_tetris.ipynb). For the other two games, the AI starts without knowing anything but the rules, and repeats two steps:

1. **Self-play**: it plays hundreds of games against itself at the same time. Before each move, a Monte Carlo Tree Search guided by the network explores what could happen next.
2. **Training**: the network learns to predict the moves preferred by the search, and who won.

## Run the tests

```bash
uv run playwright install chromium   # only the first time
uv run pytest
```

They also open every web page in a browser and play, so they need an internet connection.

## Learn how it works

These notebooks explain the ideas step by step, with the results of each experiment:

1. [how_it_got_fast.ipynb](notebooks/how_it_got_fast.ipynb): why the simulations are now much faster than in the first version.
2. [q_learning_axelrod.ipynb](notebooks/q_learning_axelrod.ipynb): Q-learning with a table and with a neural network, on the prisoner's dilemma.
3. [q_learning_tetris.ipynb](notebooks/q_learning_tetris.ipynb): how to choose the actions and the payoff, on Tetris.

To run them, open them in VS Code and choose the `.venv` created by `uv sync`, or use `uv run --with jupyter jupyter lab`.

The notebooks in the `tf_models` folders are the first version, in TensorFlow. They are kept for reference.

## minimax references

Since the simplicity of the algorithm, I strongly recommend to read the Wiki page relative to the minimax, https://en.wikipedia.org/wiki/Minimax


## AlphaZero references

1. Brief overview on the idea's behind AlphaZero, https://medium.com/mlearning-ai/mastering-tictactoe-with-alphazero-cc28998bf36c

2. Nicely written implementation of AlphaZero for the Connect 2 game by Josh Varty, instructive and easy to follow, https://github.com/JoshVarty/AlphaZeroSimple.

3. The original Nature's paper from AlphaZero to get into some of the details about the structure of the network and the parameters for the training, https://www.nature.com/articles/nature24270.

4. David Foster's Cheat sheet, https://medium.com/applied-data-science/alphago-zero-explained-in-one-diagram-365f5abf67e0.
<p align="center">
<img alt="missing image" src="img/alpha_go_zero_cheat_sheet.png">
</p>