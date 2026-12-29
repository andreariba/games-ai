# Guide for coding agents

See [README.md](README.md) for what the project does and how to run it.

## Layout

- `index.html`, `style.css`: home page. The site is static, with no build step, and is published with GitHub Pages.
- `tic-tac-toe/`, `4_in_a_row/`, `tetris/`, `sudoku/`: one web page per game.
- `shared/alphazero.js`: runs the ONNX models in the browser.
- `tetris/index.html` is for humans, `tetris/watch.html` is where the AI plays: `rules.js` (rules), `q_player.js` (choice of the AI), `movements.js` (animation only), `watch.js` (page).
- `<game>/model/alphazero.onnx`, `tetris/model/q_network.onnx`: model used by the page, written by `games-ai train`.
- `src/games_ai/`: Python package that trains the models.
  - `rules.py`: rules of the grid games, and the `GAMES` dictionary.
  - `search.py`: Monte Carlo Tree Search on many games at the same time.
  - `network.py`: PyTorch network.
  - `self_play.py`, `training.py`: training loop, and the settings of each game.
  - `players.py`: opponents and matches, to measure the strength.
  - `export.py`: write and read the ONNX files.
  - `tetris.py`, `axelrod.py`: rules of these games, for many games at the same time.
  - `tetris_learning.py`, `axelrod_learning.py`: Q-learning.
  - `compiled.py`: typed version of the Numba decorators.
- `notebooks/`: explain the package to people who want to learn. Run them again if you change what they describe: `uv run --with nbconvert jupyter nbconvert --to notebook --execute --inplace notebooks/<name>.ipynb`.
- `*/tf_models/`, `tetris/tf_model/`, `conversion.sh`: old TensorFlow experiments, kept for reference. Don't build on them.

## Commands

```bash
uv sync
uv run playwright install chromium   # only the first time
uv run pytest
uv run ruff check --fix .
uv run ruff format .
uv run mypy .
```

`tests/test_pages.py` opens all the pages in a browser and plays. It needs an internet connection. Add a test there when you add a page.

## Things to know

- Keep the code easy to read. It is a project to learn from.
- A board is always seen by the player to move: 1 is their piece, -1 the opponent's. `play` returns the board seen by the other player, so values change sign at each move.
- The web pages use 1 and 2 for the players. `shared/alphazero.js` converts the board.
- Functions with `@compiled` can only use what Numba supports, and call other compiled functions.
- The time goes into the network, not into the search. Always evaluate the boards in big batches.
- `tetris/rules.js` and `tetris/q_player.js` repeat the rules, the payoff and the discount of the Python code. If you change one, change the other: a test compares them.
- The names of the ONNX inputs and outputs (`boards`, `policy`, `values`) are used by `shared/alphazero.js`, and `descriptions` and `values` by `tetris/q_player.js`.
