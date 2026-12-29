// Plays Tetris with the Q-network, using ONNX Runtime Web (loaded by the page as `ort`).

// The same numbers used in the training: see `punish_holes` and `TetrisSettings` in src/games_ai/tetris_learning.py
const HOLE_PAYOFF = -0.1
const DISCOUNT = 0.95

class QPlayer {

    constructor(modelLocation) {
        this.session = ort.InferenceSession.create(modelLocation)
    }

    // Return the placement with the highest Q, or null if the piece does not fit anywhere.
    async choosePlacement(board, piece) {

        const placements = listPlacements(board, piece)
        if (placements.length === 0) return null

        // all the boards go through the network together
        const descriptions = placements.flatMap(placement => describeBoard(placement.nextBoard))
        const input = new ort.Tensor('float32', Float32Array.from(descriptions), [placements.length, 2 * COLUMNS])
        const session = await this.session
        const values = (await session.run({ descriptions: input })).values.data

        const holes = countHoles(board)
        const q = placements.map((placement, i) => {
            const newHoles = countHoles(placement.nextBoard) - holes
            return placement.lines + HOLE_PAYOFF * newHoles + DISCOUNT * values[i]
        })
        return placements[q.indexOf(Math.max(...q))]
    }
}
