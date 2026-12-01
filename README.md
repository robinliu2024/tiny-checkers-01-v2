# Tiny checkers engine

[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/robinliu2024/tiny-checkers-01-v2/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/robinliu2024/tiny-checkers-01-v2/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

A checkers engine (8x8 English draughts) in at most 4,096 bytes of Python,
built for the make.fun bounty
[tiny-checkers-01-run-20261201](https://make.fun/bounty/tiny-checkers-01-run-20261201).
It plays the house ladder through the env at `MAKEFUN_ENV_URL`.

## How it plays

Alpha-beta negamax with iterative deepening to a fixed node budget
(20,000 nodes per depth, never a clock, no randomness), a transposition
table, killer moves and history ordering, quiescence through forced
captures only. Evaluation: man 100, king 175, plus advance, back-rank
guard, centre and endgame terms. It follows OpenSpiel's checkers rules
exactly: men capture forward only, kings move all four diagonals, capture
is compulsory, a jump that can go on must go on, crowning ends the move,
40 plies without a capture draws.

`main.py` is the whole engine, packed from the readable source `engine.py`
with `node cli/makefun.mjs compress` (see the kit). Run it with
`python3 -P -s main.py` and `MAKEFUN_ENV_URL` set.
