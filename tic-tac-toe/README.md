# Tic-Tac-Toe

Web interface to play Tic-Tac-Toe, it includes the possibilities to decide who starts the game and to change AI algorithms.

<p align="center">
<img alt="missing image" src="img/tic-tac-toe.png">
</p>

## AI players

### minimax

The classic minimax algorithm is for zero-sum games and since the relatively small size of the tree games, it's fast and accurate. 

### classic Monte Carlo Tree Search: not implemented yet

### AlphaZero-like Neural Network

The network is trained with PyTorch, only by playing against itself, see the [main README](../README.md). It never loses: one of the tests checks it against every possible sequence of moves.

### First version in TensorFlow

The first version is still in the subfolder tf_models/, with three jupyter notebooks:
* library_tests.ipynb: examples and tests of the module contained in the subfolder tf_models/libs/.
* TicTacToe-AlphaZero.ipynb: includes the training of the Neural Network.
* Results.ipynb: compares the results of the AlphaZero-like NN with random players and against itself (see also below).

The results of that network, trained on only 1000 games, were almost perfect, see figure below.

<p align="center">
<img alt="missing image" src="img/AlphaZero_results.svg">
</p>

The AI wins most of the games against a random player playing both X and O, and get a draw in a match against itself.