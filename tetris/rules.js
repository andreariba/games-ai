// The rules used to train the AI: a piece falls straight down, from the top of the column where it is placed.
// They must do the same as src/games_ai/tetris.py. tests/test_pages.py compares them.
// A board is a list of rows, with 0 in the empty cells and the number of the piece + 1 in the full ones.

const ROWS = 20
const COLUMNS = 10

const DRAWINGS = [
    ['##', '#.', '#.'], // L
    ['.##', '##.'], // Z
    ['.#.', '###'], // T
    ['##', '##'], // O
    ['####'] // I
]

// for each piece, the [row, column] of the 4 cells in each different rotation
const ROTATIONS = DRAWINGS.map(listRotations)

function listRotations(drawing) {
    let shape = drawing.map(row => [...row].map(cell => cell === '#'))
    const rotations = new Map()
    for (let turn = 0; turn < 4; turn++) {
        const cells = shape.flatMap((row, r) => row.flatMap((isFull, c) => isFull ? [[r, c]] : []))
        rotations.set(JSON.stringify(cells), cells)
        shape = rotate(shape)
    }
    return [...rotations.values()]
}

// a quarter turn, counterclockwise
function rotate(shape) {
    const width = shape[0].length
    return shape[0].map((_, r) => shape.map(row => row[width - 1 - r]))
}

function emptyBoard() {
    return Array.from({ length: ROWS }, () => Array(COLUMNS).fill(0))
}

function fits(board, cells, row, column) {
    return cells.every(([r, c]) => row + r < ROWS && column + c < COLUMNS && board[row + r][column + c] === 0)
}

// list all the places where the piece can land, with the board that each one leaves
function listPlacements(board, piece) {
    const placements = []
    ROTATIONS[piece].forEach((cells, rotation) => {
        for (let column = 0; column < COLUMNS; column++) {
            if (!fits(board, cells, 0, column)) continue
            let landingRow = 0
            while (fits(board, cells, landingRow + 1, column)) landingRow++
            placements.push({ rotation, column, cells, landingRow, ...land(board, piece, cells, landingRow, column) })
        }
    })
    return placements
}

// return the next board, without the full rows, and how many they were
function land(board, piece, cells, row, column) {
    const full = board.map(cellsOfRow => [...cellsOfRow])
    cells.forEach(([r, c]) => full[row + r][column + c] = piece + 1)
    const remaining = full.filter(cellsOfRow => cellsOfRow.includes(0))
    const lines = ROWS - remaining.length
    return { nextBoard: [...emptyBoard().slice(0, lines), ...remaining], lines }
}

// what the network sees: the height of every column, then the holes of every column
function describeBoard(board) {
    const heights = []
    const holes = []
    for (let column = 0; column < COLUMNS; column++) {
        const cells = board.map(row => row[column])
        const top = cells.findIndex(cell => cell !== 0)
        heights.push(top === -1 ? 0 : ROWS - top)
        holes.push(top === -1 ? 0 : cells.slice(top).filter(cell => cell === 0).length)
    }
    return [...heights, ...holes]
}

function countHoles(board) {
    return describeBoard(board).slice(COLUMNS).reduce((sum, holes) => sum + holes, 0)
}
