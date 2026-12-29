// Runs the AlphaZero networks in the browser, with ONNX Runtime Web (loaded by the page as `ort`).

class AlphaZeroPlayer {

    constructor(modelLocation) {
        this.session = ort.InferenceSession.create(modelLocation)
    }

    // Choose the best action for the player.
    // The game contains 0 for the empty cells, and 1 or 2 for the pieces of the players.
    async chooseAction(game, player, legalActions) {

        // the network wants 1 for the pieces of the player to move, and -1 for the opponent
        const board = game.map(el => el === 0 ? 0 : (el === player ? 1 : -1))
        const input = new ort.Tensor('float32', Float32Array.from(board), [1, board.length])

        const session = await this.session
        const output = await session.run({ boards: input })
        const policy = output.policy.data
        console.log("[AlphaZero policy]", policy, "[value]", output.values.data[0])

        return legalActions.reduce((best, action) => policy[action] > policy[best] ? action : best)
    }
}
