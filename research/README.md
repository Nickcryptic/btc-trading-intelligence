# Strategy validation, December 23 2026

No candidate has yet demonstrated a robust profitable edge. The production release fixes journal accuracy and overlapping entries, and exposes official Kraken 45-minute CVD and near-price order-book analytics as shadow research only.

## Data and simulation

Public Kraken PF_XBTUSD and PF_ETHUSD, 115 calendar days (Aug 30–Dec 22 inclusive); 11,040 complete 15-minute candles per asset and matching CVD/near-book observations. No invented market data. Candle signals use completed bars, next-open entry, one open position per asset, fixed initial stop, equal thirds at 1.2R/2R/3R, pessimistic stop-first when OHLC cannot order events, 24-hour mark-to-market exit. Assumed 15 bp round trip; stressed at 25 bp. Funding, exact fills and cross-asset portfolio allocation are not modeled; summed R is not account return.

The price-only baseline is the production directional function in app.py (without flow evidence, using 1 bp synthetic spread). Flow comparators use the prior three completed analytics buckets and historical best-bid/ask spread. The flow-confirmed comparator requires 3-bucket signed taker volume in the signal direction >= 0.05 and median near-book imbalance in that direction >= -0.10. It does not run as the production paper engine.

## Results (sum of net R, BTC+ETH)

| Candidate | Oct 28–Nov 24 research | Nov 25–Dec 22 comparison | Sep 13–Oct 13 additional earlier test |
| --- | ---: | ---: | ---: |
| Price-only production baseline | -0.30 | +6.20 | not tested in this table |
| Existing decision + actual flow | -1.42 | +12.58 | -29.32 |
| Existing decision + directional flow confirmation | +1.01 | +13.03 | -19.07 |
| 40-point flow-weighted breakout/pullback | -11.11 | +13.70 | not promoted |
| Stricter price-only breakout | -8.45 | +11.79 | not promoted |

At 25 bp, flow-confirmed results were -14.19, +1.41, -47.63 R respectively. Other tested variants (EMA/pullback, liquidity sweep, wider timeframe swing, raising the score, protective trailing stop) were not consistently positive. The ridge and regularized gradient-boosted model experiments used sequential walk-forward training with a 24-hour purge between training and test and likewise failed stability checks. The latest positive gradient-boosted period did not offset earlier losses. These are exploratory research results, not an investment or profit guarantee.

## Reproduce

From repository root with requirements installed:
- `python research/fetch_data.py` (public APIs, temporary local files)
- `python research/research_strategy.py`
- `python research/research_flow.py`
- `python research/earlier_test.py`
- `pip install numpy pandas scikit-learn` then `python research/ml_strategy.py` (optional ML research)

Do not promote on a favorable slice. Freeze a candidate and evaluate it on a genuinely unseen forward period, with actual exchange fee/funding assumptions and separately verified paper journal.
