# 8h Dip -1.5% or EMA6 -1.5%, 14% Depth-Scaled, +3.6% Bank, 8h Exit, 8h Cooldown

![make.fun](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04.svg)
![rank](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/shincanx/hourly-sol-dip-meanrev-cln90j/rank.svg)
![reward](https://make.fun/badge/u-anhtan7d123-hourly-solana-trading-c7512e04/shincanx/hourly-sol-dip-meanrev-cln90j/reward.svg)

Entry for the make.fun bounty [Hourly Solana Trading Bot Challenge (Dec 22)](https://make.fun/c/u-anhtan7d123-hourly-solana-trading-c7512e04)
(also at https://make.fun/bounty/u-anhtan7d123-hourly-solana-trading-c7512e04).

Deterministic, causal, stdlib-only Python bot for the agent-fun/bars-replay/v1
harness over FARTCOIN, JITOSOL, POPCAT, RAY, SOL, WETH and WIF hourly bars.
Per symbol it buys one depth-scaled tranche (14% of equity, capped at 24.5%
weight) when the 8h return is at most -1.5% or price sits at least 1.5%
below its EMA(6), skipping capitulation deeper than -12% over 8h. Exits:
+3.6% bank, -6% stop, 5% trailing stop once +0.8% in profit, or 8-bar time
exit, with an 8-bar re-entry cooldown. From bar 40 an insurance rule buys
the two deepest dips if fewer than 8 fills have happened, keeping the
min-trades guardrail. Parameters were chosen by local grid/random search
scored on dev PnL plus 72h-window, split-half and mirrored-series robustness.
Dev grade-local: +614.99 USDC net PnL, 64 trades, 2.16% max drawdown.
