# Exchange Research Desk — BTC perpetuals

| Venue | Subscription | Recovery rule | Source |
|---|---|---|---|
| Bybit | orderbook.50.BTCUSDT + publicTrade.BTCUSDT | Replace local state on a new snapshot. This probe does not infer a gap from jumps in update IDs. | [Order book docs](https://bybit-exchange.github.io/docs/v5/websocket/public/orderbook) |
| OKX | books + trades for BTC-USDT-SWAP | Check prevSeqId against the previous seqId. On mismatch, invalidate local state and obtain a fresh snapshot. A linked sequence reset is valid. | [API guide](https://www.okx.com/docs-v5/en/) |

## Documentation collection
- bybit: not fetched (offline)
- okx: not fetched (offline)

## Feed observations

A short sample can detect specific failures. It does not establish completeness or measure exchange latency.

```json
{
  "bybit": "not sampled (offline)",
  "okx": "not sampled (offline)"
}
```
