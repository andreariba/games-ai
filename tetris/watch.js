document.addEventListener('DOMContentLoaded', () => {

    const player = new QPlayer('model/q_network.onnx')

    const colors = ['orange', 'red', 'purple', 'green', 'blue']

    // milliseconds between two movements, for each position of the slider. With 0 the pieces do not move: they land.
    const delays = [500, 250, 120, 60, 30, 15, 0]
    const speedNames = ['very slow', 'slow', 'normal', 'fast', 'faster', 'very fast', 'no delay']
    const pausedDelay = 100

    const grid = document.querySelector('.grid')
    const linesSpan = document.getElementById('lines')
    const piecesSpan = document.getElementById('pieces')
    const statusSpan = document.getElementById('status')
    const speedSlider = document.getElementById('speed')
    const speedName = document.getElementById('speed-name')
    const pauseButton = document.getElementById('pause-button')
    const newGameButton = document.getElementById('new-game-button')

    const squares = Array.from({ length: ROWS * COLUMNS }, () => grid.appendChild(document.createElement('div')))

    let isPaused = false
    let game = newGame()

    function newGame() {
        return { board: emptyBoard(), piece: randomPiece(), placement: null, movements: [], lines: 0, pieces: 0, isOver: false }
    }

    function randomPiece() {
        return Math.floor(Math.random() * ROTATIONS.length)
    }

    function delay() {
        return delays[speedSlider.value]
    }

    // Choose where the piece goes, do the next movement, or leave it where it landed.
    // It only changes the game that it receives, so an answer for an old game does no harm.
    async function step(game) {
        if (game.placement === null) {
            game.placement = await player.choosePlacement(game.board, game.piece)
            game.isOver = game.placement === null
            if (!game.isOver) game.movements = listMovements(game.piece, game.placement)
        } else if (delay() > 0 && game.movements.length > 1) {
            game.movements.shift()
        } else {
            game.board = game.placement.nextBoard
            game.lines += game.placement.lines
            game.pieces++
            game.piece = randomPiece()
            game.placement = null
        }
    }

    function draw() {
        const cells = game.board.flat()
        if (game.placement !== null) {
            const position = game.movements[0]
            position.cells.forEach(([r, c]) => {
                cells[(position.row + r) * COLUMNS + position.column + c] = game.piece + 1
            })
        }
        cells.forEach((cell, i) => squares[i].style.backgroundColor = cell === 0 ? '' : colors[cell - 1])
        linesSpan.textContent = game.lines
        piecesSpan.textContent = game.pieces
        statusSpan.textContent = game.isOver ? 'game over' : (isPaused ? 'paused' : 'playing')
        pauseButton.textContent = isPaused ? 'resume' : 'pause'
        speedName.textContent = speedNames[speedSlider.value]
    }

    async function playForever() {
        while (true) {
            const isWaiting = isPaused || game.isOver
            if (!isWaiting) await step(game)
            draw()
            await new Promise(resolve => setTimeout(resolve, isWaiting ? pausedDelay : delay()))
        }
    }

    pauseButton.addEventListener('click', () => {
        isPaused = !isPaused
        draw()
    })
    newGameButton.addEventListener('click', () => {
        game = newGame()
        isPaused = false
        draw()
    })
    speedSlider.max = delays.length - 1
    speedSlider.addEventListener('input', draw)

    playForever().catch(error => {
        statusSpan.textContent = 'the AI could not be loaded'
        throw error
    })
})
