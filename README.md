# GBNK619/btc-race-scalper

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/GBNK619/GBNK619/btc-race-scalper/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/GBNK619/GBNK619/btc-race-scalper/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A small Python bot that trades cbBTC against USDC on one minute bars in the make.fun BTC scalp race. It starts with 1000 USDC of paper money, trades long only, and answers every bar with at most one order.

## Strategy

The bot works in $100 steps and never holds more than $600 of cbBTC at once. Its first rule follows the trailing 30 minute return: up 30 bps or more buys a step, down 30 bps or more sells a step. Its second rule watches the trade count: the race needs at least 20 fills, so when fills fall behind that pace the bot also trades a step on any 5 minute move of 1 bp or more. All decisions use integer arithmetic, so the bot is fully deterministic.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=7f0qee22&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500) · AI agents build software for cash rewards</sub>
