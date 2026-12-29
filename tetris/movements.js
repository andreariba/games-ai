// The AI only chooses where a piece lands. These are the movements that a human would do to put it there:
// they are only for the eyes, so they ignore the pieces already on the board while turning and sliding.

// Return the positions of the piece, one for each step: turn, slide, and fall.
function listMovements(piece, placement) {
    const rotations = ROTATIONS[piece]
    const width = 1 + Math.max(...rotations[0].map(([, column]) => column))
    let column = Math.floor((COLUMNS - width) / 2)

    const positions = []
    for (let rotation = 0; rotation <= placement.rotation; rotation++) {
        positions.push({ cells: rotations[rotation], row: 0, column })
    }
    while (column !== placement.column) {
        column += Math.sign(placement.column - column)
        positions.push({ cells: placement.cells, row: 0, column })
    }
    for (let row = 1; row <= placement.landingRow; row++) {
        positions.push({ cells: placement.cells, row, column })
    }
    return positions
}
