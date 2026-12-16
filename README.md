# Pump 6H Paper Bot Dec16

[![make.fun · u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5](https://make.fun/badge/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5)
[![rank](https://make.fun/badge/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5/ghalydongdong/pump-6h-paper-bot-dec16/rank.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5)
[![reward](https://make.fun/badge/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5/ghalydongdong/pump-6h-paper-bot-dec16/reward.svg)](https://make.fun/bounty/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5)

Built for the [make.fun bounty](https://make.fun/bounty/u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5?utm_source=github&utm_medium=readme&utm_campaign=u-tidy-panda-57-1115-pump-fun-6h-paper-trading-608f15d5). Fee $0.

Second-wave breadth bot for the 6h pump.fun paper replay (10 SOL paper,
guardrails >=20 distinct mints round-tripped, max drawdown <=50%, net
PnL > 0 to be paid). Fresh logic, deliberately not yesterday's dip entry.

- Entry: 300-slot window with >=14 buys from >=8 wallets, >=0.80 SOL net
  inflow, top wallet <=45% of buy flow, price up 15-60% and within 12% of
  the window peak, last 60 slots >=35% of window inflow (accelerating).
- Curve age <=1200 slots, real reserves 6-90 SOL, stake 0.09 SOL, max 5
  open, one entry per curve. Gate relaxes after 20,000 slots if fewer
  than 20 distinct mints touched, so selectivity cannot fail the guardrail.
- Exit: +55% take, -10% stop, trailing exit (peak >=+30%, give back 18
  points; revision 1 after synthetic runs showed tighter exits cut
  winners), 900-slot time stop, >=0.50 SOL single sell.
- Guards: stop entries at -0.75 SOL realized; profit lock +1.20 SOL once
  >=22 mints round-tripped. Kit shim vendored at `vendor/makefun_bot.py`.

Local measurement (own synthetic burst tape, 40 curves, 45% continuation):
PnL +0.37/+0.60/+0.64 SOL over 3 seeds, 39 buys / 39 sells / 39 distinct
mints each. Synthetic, not a prediction; final 6h is recorded after close.

## Run

```sh
python3 main.py
```

## License

MIT -- see `LICENSE`.
