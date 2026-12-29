"""Open every web page in a real browser, and play.

They need an internet connection, because the pages load ONNX Runtime Web from a CDN.
"""

import threading
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from playwright.sync_api import Page, expect

from games_ai.cli import MODEL_PATHS, TETRIS_SETTINGS
from games_ai.export import LoadedTetrisNetwork
from games_ai.tetris import COLUMNS, N_PIECES, ROWS, Boards, describe, try_all_actions
from games_ai.tetris_learning import punish_holes, score_actions

REPOSITORY = Path(__file__).parent.parent
AI_TIMEOUT = 30_000  # milliseconds, to download the runtime and the model

# The AI has moved after the human, or the game is over.
HAS_ANSWERED = """
nEmpty => document.querySelectorAll('.grid .empty').length === nEmpty - 2
    || document.getElementById('winner-span').textContent !== '-'
"""

DESCRIBE_AND_CHOOSE = """
async ({boards, pieces}) => {
    const player = new QPlayer('model/q_network.onnx')
    const action = placement => placement.rotation * COLUMNS + placement.column
    const answers = []
    for (let i = 0; i < boards.length; i++) {
        const best = await player.choosePlacement(boards[i], pieces[i])
        answers.push({
            placements: listPlacements(boards[i], pieces[i]).map(placement => ({
                action: action(placement),
                lines: placement.lines,
                board: placement.nextBoard.map(row => row.map(cell => cell ? 1 : 0)),
                description: describeBoard(placement.nextBoard),
            })),
            best: best === null ? null : action(best),
        })
    }
    return answers
}
"""


LIST_ALL_MOVEMENTS = """
() => ROTATIONS.flatMap((rotations, piece) => {
    const width = 1 + Math.max(...rotations[0].map(cell => cell[1]))
    return listPlacements(emptyBoard(), piece).map(placement => {
        const movements = listMovements(piece, placement)
        return {
            start: Math.floor((COLUMNS - width) / 2),
            target: {
                rotation: placement.rotation,
                row: placement.landingRow,
                column: placement.column,
            },
            positions: movements.map(({cells, row, column}) => (
                {rotation: rotations.indexOf(cells), row, column}
            )),
            isInside: movements.every(({cells, row, column}) =>
                fits(emptyBoard(), cells, row, column)),
        }
    })
})
"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture(scope="module")
def site() -> Iterator[str]:
    handler = partial(QuietHandler, directory=REPOSITORY)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield f"http://127.0.0.1:{server.server_port}"
        server.shutdown()


@pytest.fixture(autouse=True)
def no_errors(page: Page) -> Iterator[None]:
    """Fail if a page raises an error, or if one of our files is missing."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "response",
        lambda response: (
            errors.append(f"{response.status} {response.url}")
            if response.status >= 400 and "favicon" not in response.url
            else None
        ),
    )
    yield
    assert errors == []


@pytest.mark.parametrize(
    ("card", "address"),
    [
        (0, "tic-tac-toe/index.html"),
        (1, "4_in_a_row/index.html"),
        (2, "tetris/watch.html"),
    ],
)
def test_home_page_opens_the_games(
    page: Page, site: str, card: int, address: str
) -> None:
    page.goto(site)
    # The cards turn when the mouse is over them, so a normal click is not reliable.
    page.locator(".card__back").nth(card).dispatch_event("click")
    page.wait_for_url(f"{site}/{address}")
    expect(page.locator(".grid")).to_be_visible()


@pytest.mark.parametrize("algorithm", ["minimax", "alphazero"])
@pytest.mark.parametrize("game", ["tic-tac-toe", "4_in_a_row"])
def test_play_until_the_end(page: Page, site: str, game: str, algorithm: str) -> None:
    page.goto(f"{site}/{game}/index.html")
    page.check(f"#{algorithm}")
    winner = page.locator("#winner-span")
    empty = page.locator(".grid .empty")
    while winner.inner_text() == "-":
        n_empty = empty.count()
        # The first empty cell is in the top row. In 4-in-a-row, the piece falls down.
        empty.first.click()
        page.wait_for_function(HAS_ANSWERED, arg=n_empty, timeout=AI_TIMEOUT)
    assert winner.inner_text() in {
        "X wins",
        "O wins",
        "Red wins",
        "Yellow wins",
        "Draw",
    }

    page.click("#reset-button")
    expect(winner).to_have_text("-")


@pytest.mark.parametrize("algorithm", ["minimax", "alphazero"])
@pytest.mark.parametrize("game", ["tic-tac-toe", "4_in_a_row"])
def test_ai_can_start(page: Page, site: str, game: str, algorithm: str) -> None:
    page.goto(f"{site}/{game}/index.html")
    empty = page.locator(".grid .empty")
    n_cells = empty.count()
    page.check("#AI_first")
    page.check(f"#{algorithm}")
    page.click("#reset-button")
    expect(empty).to_have_count(n_cells - 1, timeout=AI_TIMEOUT)


def test_sudoku_fills_the_only_possible_number(page: Page, site: str) -> None:
    page.goto(f"{site}/sudoku/index.html")
    cells = page.locator(".cell")
    expect(cells).to_have_count(81)
    for i in range(8):
        cells.nth(i).click()
        page.keyboard.press(str(i + 1))
    page.click("#start-button")
    expect(cells.nth(8)).to_have_text("9")

    page.click("#solve-button")
    expect(cells.nth(8)).to_have_text("9")
    page.click("#reset-button")
    expect(cells.nth(0)).to_have_text("")


def test_human_plays_tetris(page: Page, site: str) -> None:
    page.goto(f"{site}/tetris/index.html")
    page.click("#start-button")
    expect(page.locator(".grid .tetramino")).to_have_count(4)
    expect(page.locator(".mini-grid .tetramino")).to_have_count(4)
    for _ in range(20):
        page.keyboard.press("ArrowDown")
    # The 10 cells of the hidden floor are always taken.
    assert page.locator(".grid .taken").count() >= 10 + 4


def set_speed(page: Page, position: int) -> None:
    page.locator("#speed").fill(str(position))


def test_ai_plays_tetris(page: Page, site: str) -> None:
    page.goto(f"{site}/tetris/watch.html")
    expect(page.locator("#status")).to_have_text("playing", timeout=AI_TIMEOUT)
    set_speed(page, 6)
    expect(page.locator("#speed-name")).to_have_text("no delay")
    page.wait_for_function(
        "Number(document.getElementById('lines').textContent) >= 10", timeout=AI_TIMEOUT
    )

    page.click("#pause-button")
    expect(page.locator("#status")).to_have_text("paused")
    page.wait_for_timeout(200)  # the last movement may still be on its way
    pieces = page.locator("#pieces").inner_text()
    page.wait_for_timeout(500)
    assert page.locator("#pieces").inner_text() == pieces

    set_speed(page, 0)
    page.click("#new-game-button")
    expect(page.locator("#status")).to_have_text("playing")
    expect(page.locator("#lines")).to_have_text("0")


def test_slider_changes_the_speed_of_tetris(page: Page, site: str) -> None:
    page.goto(f"{site}/tetris/watch.html")
    expect(page.locator("#status")).to_have_text("playing", timeout=AI_TIMEOUT)

    def count_pieces(position: int) -> int:
        set_speed(page, position)
        page.click("#new-game-button")
        page.wait_for_timeout(2000)
        return int(page.locator("#pieces").inner_text())

    slow, fast, no_delay = count_pieces(0), count_pieces(4), count_pieces(6)
    assert slow < fast < no_delay


def test_tetris_pieces_move_one_step_at_a_time(page: Page, site: str) -> None:
    page.goto(f"{site}/tetris/watch.html")
    routes = page.evaluate(LIST_ALL_MOVEMENTS)
    assert len(routes) == 34 + 17 + 34 + 9 + 17
    for route in routes:
        positions = route["positions"]
        assert positions[0] == {"rotation": 0, "row": 0, "column": route["start"]}
        assert positions[-1] == route["target"]
        for before, after in pairwise(positions):
            assert sum(abs(after[key] - before[key]) for key in before) == 1
        assert route["isInside"]


def test_tetris_page_agrees_with_python(page: Page, site: str) -> None:
    """The page has its own copy of the rules and of the payoff."""
    rng = np.random.default_rng(0)
    boards = np.zeros((20, ROWS, COLUMNS), dtype=np.int8)
    all_boards: list[Boards] = []
    all_pieces: list[NDArray[np.int64]] = []
    for _ in range(12):
        pieces = rng.integers(N_PIECES, size=len(boards))
        all_boards.append(boards)
        all_pieces.append(pieces)
        next_boards, _, legal = try_all_actions(boards, pieces)
        actions = np.where(legal, rng.random(legal.shape), -1).argmax(axis=1)
        boards = next_boards[np.arange(len(boards)), actions]
    # Random games almost never complete a line, so also try a board that is ready.
    ready = np.zeros((N_PIECES, ROWS, COLUMNS), dtype=np.int8)
    ready[:, -4:, 1:] = 1
    ready[:, -2, 5] = 0
    all_boards.append(ready)
    all_pieces.append(np.arange(N_PIECES))

    boards = np.concatenate(all_boards)
    pieces = np.concatenate(all_pieces)
    next_boards, lines, legal = try_all_actions(boards, pieces)
    assert lines.max() == 3
    q = score_actions(
        LoadedTetrisNetwork(REPOSITORY / MODEL_PATHS["tetris"]),
        punish_holes,
        TETRIS_SETTINGS.discount,
        boards,
        next_boards,
        lines,
        legal,
    )

    page.goto(f"{site}/tetris/watch.html")
    answers = page.evaluate(
        DESCRIBE_AND_CHOOSE, {"boards": boards.tolist(), "pieces": pieces.tolist()}
    )
    for i, answer in enumerate(answers):
        placements = answer["placements"]
        legal_actions = [placement["action"] for placement in placements]
        assert legal_actions == np.flatnonzero(legal[i]).tolist()
        if not legal_actions:
            assert answer["best"] is None
            continue
        after = next_boards[i, legal_actions]
        assert [placement["board"] for placement in placements] == after.tolist()
        assert [p["lines"] for p in placements] == lines[i, legal_actions].tolist()
        descriptions = [placement["description"] for placement in placements]
        assert descriptions == describe(after).tolist()
        # Two places can be equally good, up to the rounding.
        assert q[i, answer["best"]] == pytest.approx(q[i].max(), abs=1e-4)
