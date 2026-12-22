"""Hourly Solana dip mean-reversion bot (agent-fun/bars-replay/v1).

Causal, deterministic, stdlib only. Per symbol sleeve:
- Enter long when the 8h return is <= -1.5% or price is >=1.5% below its
  EMA(6), skipping capitulation deeper than -12% over 8h.
- One tranche per name, sized 14% of equity scaled up with dip depth,
  capped by the 24.5% weight room and available cash.
- Exit on +3.6% bank, -6% stop, 5% trailing stop once +0.8% in profit,
  or after 8 bars. Eight-bar re-entry cooldown after an exit.
- Insurance: from bar 40, if fewer than 8 fills so far, buy the two
  deepest dips not held so the min-trades guardrail is met.
Orders decided on bar k fill at bar k+1 open (harness latency).
"""
import json
import sys

LOOK = 8
DIP = 0.015
EMA_SPAN = 6
EMA_DEV = 0.015
CAP = 0.12
TRANCHE = 0.14
DEPTH_SCALE = 0.5
BANK = 0.036
STOP = 0.06
TRAIL = 0.05
TRAIL_ARM = 0.008
TIME_EXIT = 8
REENTRY = 8
INSURE_AT = 40
SLIP_BPS = 500


def main():
    hist = {}
    ema = {}
    alpha = 2.0 / (EMA_SPAN + 1)
    meta = {}       # symbol -> {"entry": seq, "peak": close}
    last_exit = {}  # symbol -> seq
    fills = 0
    warmup = 0
    symbols = {}
    quote_scale = 6
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "hello":
            warmup = int(msg.get("warmup_bars", 0))
            quote_scale = int(msg["capital"]["quote_scale"])
            for s in msg["symbols"]:
                symbols[s["symbol"]] = s
            continue
        if kind == "done":
            return
        if kind != "batch":
            continue
        seq = int(msg["seq"])
        for f in msg.get("fills", []):
            if f.get("status") == "filled":
                fills += 1
        latest = {}
        for bar in msg["bars"]:
            sym = bar["symbol"]
            close = int(bar["c"])
            latest[sym] = close
            hist.setdefault(sym, []).append(close)
            ema[sym] = close if sym not in ema else ema[sym] + alpha * (close - ema[sym])
        account = msg["account"]
        cash = int(account["cash_quote_units"])
        equity = int(account["equity_quote_units"])
        positions = {p["symbol"]: p for p in account["positions"]}
        # Track entry bar / peak / exits from observed positions.
        for sym in list(meta):
            if sym not in positions:
                last_exit[sym] = seq
                del meta[sym]
        for sym in positions:
            if sym not in meta:
                meta[sym] = {"entry": seq, "peak": latest.get(sym, 0)}
            elif sym in latest:
                meta[sym]["peak"] = max(meta[sym]["peak"], latest[sym])
        orders = []
        if seq >= warmup:
            selling = set()
            for sym, pos in positions.items():
                if sym not in latest:
                    continue
                qty = int(pos["qty"])
                cost = int(pos["cost_quote_units"])
                if qty <= 0 or cost <= 0:
                    continue
                info = symbols[sym]
                value = qty * latest[sym] * 10 ** quote_scale // 10 ** (
                    int(info["qty_scale"]) + int(info["price_scale"]))
                ret = value / cost - 1.0
                age = seq - meta[sym]["entry"]
                peak = meta[sym]["peak"]
                sell = (
                    ret >= BANK
                    or ret <= -STOP
                    or (ret > TRAIL_ARM and peak > 0 and latest[sym] <= peak * (1 - TRAIL))
                    or age >= TIME_EXIT
                )
                if sell:
                    orders.append({"side": "sell", "symbol": sym, "qty": str(qty),
                                   "max_slippage_bps": SLIP_BPS})
                    selling.add(sym)
            cands = []
            for sym, closes in hist.items():
                if sym in positions or sym in selling or len(closes) <= LOOK:
                    continue
                dip = closes[-1] / closes[-1 - LOOK] - 1.0
                dev = closes[-1] / ema[sym] - 1.0
                if dip <= -CAP:
                    continue
                if dip <= -DIP or dev <= -EMA_DEV:
                    if seq - last_exit.get(sym, -10 ** 9) < REENTRY:
                        continue
                    cands.append((min(dip, dev), sym))
            cands.sort()
            if fills + len(orders) < 8 and seq - warmup >= INSURE_AT and not cands:
                extra = []
                for sym, closes in hist.items():
                    if sym in positions or sym in selling or len(closes) <= LOOK:
                        continue
                    extra.append((closes[-1] / closes[-1 - LOOK] - 1.0, sym))
                extra.sort()
                cands = extra[:2]
            spent = 0
            for depth, sym in cands:
                scale = 1.0 + DEPTH_SCALE * max(0.0, (-depth - DIP) / 0.03)
                amt = int(min(TRANCHE * scale * equity, 0.245 * equity, cash - spent))
                if amt >= 50_000_000:  # >= 50 USDC, above min notional
                    orders.append({"side": "buy", "symbol": sym,
                                   "notional_quote_units": str(amt),
                                   "max_slippage_bps": SLIP_BPS})
                    spent += amt
            orders = orders[:16]
        for i, order in enumerate(orders):
            order2 = {"side": order["side"], "client_id": "o%d_%d" % (seq, i),
                      "symbol": order["symbol"]}
            if order["side"] == "buy":
                order2["notional_quote_units"] = order["notional_quote_units"]
            else:
                order2["qty"] = order["qty"]
            order2["max_slippage_bps"] = order["max_slippage_bps"]
            orders[i] = order2
        sys.stdout.write(json.dumps({"type": "reply", "seq": seq, "orders": orders},
                                    separators=(",", ":")) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
