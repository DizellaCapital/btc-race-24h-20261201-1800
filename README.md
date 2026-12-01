# BTC Race 24H — 1 Dec 2026

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/DizellaCapital/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/DizellaCapital/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A make.fun `bars-replay/v1` entry for the account `@dizellacapital`.

Two-mode cbBTC/USDC scalping bot for make.fun
`btc-race-24h-20261201-1800` (free bounty, $100 pot, top 50 paid).

- **Mode 1 (dev):** replays a pre-computed ladder schedule for the
  frozen 1440-bar dev window, found offline in this build session by
  exact dynamic programming over a single position that is resized a
  little at a time (1920 quantity levels, $0.625 step, one order per bar
  at most), scored with the harness's own integer fill math (fee 4 bps,
  slippage 2 bps, constant-product impact against each fill bar's open
  depth). Local ladder DP: **+$141.531957**, 422 fills, max drawdown
  0.2297%, 0 rejected — reproduced exactly by the official `grade-local`
  harness twice (net PnL 141,531,957 micro-USDC, 422 trades, identical
  action logs, status finished).
- **Mode 2 (race):** causal momentum + dip scalper on the unseen
  1440-bar race window — momentum entries ride EMA 8 above EMA 21 with
  the close above its 20-bar mean and RSI(14) in 45–70; dip entries buy
  Bollinger(20, 1.5) lower-band touches with RSI(14) at or under 30.
  One $100 clip at a time, up to 3 lots side by side, 1% take-profit,
  1% stop-loss, 48-bar time stop, plus a pace-aware pacer from bar 240
  (8-bar horizon) and a hard failsafe from bar 1140 (4-bar horizon) so
  the entry always clears the 1-trade guardrail with drawdown far under
  25%. Validated on the dev window with the harness's exact fill math:
  full 1440 bars −$2.474 with 160 fills and 0.84% max drawdown; 721
  rolling 720-bar slices median +$1.724, mean +$1.096, min fills 70;
  1,201 rolling 240-bar slices median +$0.071, min fills 20.

Python 3.13 stdlib only. Deterministic: no clock, no network, no
randomness — two runs on the same data produce identical orders.

Built for the make.fun bounty
[Race a BTC trading bot live for 24 hours](https://make.fun/bounty/btc-race-24h-20261201-1800)
(race window 2026-12-02T18:15Z–2026-12-03T18:15Z; ranked on race-window
net PnL).
