# Operations: daily shadow run

The daily job appends one paper-trading day to every ledger (one per strategy and one per combiner). It runs on GitHub Actions; the record starts at its
first scheduled run. Proof of concept; paper trading, no capital, not investment advice.

## What runs
`.github/workflows/daily.yml`, Tuesday to Saturday at 00:30 UTC (19:30 or 20:30 New York time of the session Monday to Friday), also on manual dispatch.
The time matters: crypto trades round the clock and its daily bar (a UTC day) is final only at 00:00 UTC. At 00:30 UTC both the session's equity bars
and its crypto bars are final, so a day is never booked with a blanked bar. Independently of the clock, the job books a day only if the SPY, VIX and
BTC-USD bars of that day exist (`completed_asof`), so a manual run at 22:30 UTC stops at the previous session rather than booking a zero crypto return:

1. install pinned dependencies (`requirements-daily.txt`, Python 3.12.12);
2. `benchfolio verify`: every committed ledger must still start with the bytes recorded in `track_record/_manifest.json`; otherwise the job fails;
3. `benchfolio fetch`: yfinance, FRED and CBOE downloads, 4 attempts with exponential backoff (5, 10, 20 s);
4. `benchfolio daily`: checks freshness against a rule-based NYSE holiday calendar, then appends. Outcomes:
   - bar present: rows appended (or `noop` if the day is already stored);
   - one expected session missing (provider lag, or a holiday not in the calendar): rows are appended through the last complete bar and the run log says `provider lag`; the next run catches up;
   - two or more sessions missing: `StaleData`, the job goes red, no row written;
   - history edited or a ledger file removed: `HistoryChanged`, the job goes red;
5. `benchfolio report`: refreshes `track_record/summary.json` and `reports/tearsheet.md`;
6. verify again, commit with a bot identity, `git pull --rebase`, push. The `concurrency` group prevents two runs overlapping.

## Where files live
Data (`data/`), results (`reports/`) and ledgers (`track_record/`) are resolved from, in order: the global `--root DIR` option (`benchfolio --root DIR daily`),
the `BENCHFOLIO_HOME` environment variable, then the current directory. An installed (non-editable) package therefore works from any directory.

## Ledger basis
Ledger NAV is in excess of cash, the same basis as the backtest (`cash_ret` is logged for reference only). Held weights drift with prices between decisions;
on a decision date the trade back to target is charged with the same costs as the engine. A test runs the ledger day by day against the backtest engine and
requires identical returns, costs and turnover. The first ledger row is the inception date (NAV 100); no history is backfilled.

## Atomic days and fetch stamps
A day is committed in order: the detail ledgers first (each written to a temporary file, synced and renamed), `nav.csv` last. `nav` is the commit marker and
carries `n_pos` and `n_pos_sleeves`; after writing, the job reads every ledger back and checks the row counts against it. If a run dies mid-day the next run
removes rows dated after the last `nav` date (`recover`), and refuses to continue if `nav.csv` is lost while several days of detail exist.
`benchfolio fetch` records the time just before each download in `data/fetch_log.json`. A bar is final once the exchange has closed (equities after 16:45 ET)
or, for crypto, once the next UTC day has begun; incomplete bars are dropped by comparing against that fetch time, never against the time of loading.

## What is committed each day
`track_record/strategies/<name>/` and `track_record/combiners/<name>/` (nav, positions, trades, decisions, sleeve P&L), `track_record/summary.json`,
`track_record/run_log.csv` (UTC time, as-of date, status, rows, detail), `track_record/_manifest.json` and `reports/tearsheet.md`.
Ledgers are append-only: a date already present is skipped, past bytes are never rewritten.

## Going live
```bash
git remote add origin <your repository>
git push -u origin main
```
Then in the repository settings: Actions, allow workflows, and run `daily-shadow-run` once with "Run workflow". The first run creates each ledger with
`inception_date` = that day's last complete bar. Nothing is backfilled: the live record starts at inception and the backtest is a separate column.
The job needs `contents: write`; no secrets are used.

## Recovering from a failed day
- **StaleData (red):** the provider is behind. Re-run the workflow later; the next successful run appends every missing session in order (catch-up is
  causal: each missing day's decision is recomputed from data up to that day).
- **HistoryChanged (red):** someone edited a ledger. Restore it with `git checkout <last good commit> -- track_record` and re-run. Do not regenerate
  the manifest by hand: it is rewritten by a successful run only.
- **Other errors:** read the step log; `track_record/run_log.csv` has a `FAIL` row on the runner (not committed when the job fails).
- A missed day needs no action; do not insert rows by hand.

## Local checks
```bash
benchfolio verify
benchfolio fetch && benchfolio daily && benchfolio daily     # the second call is a no-op
pytest -q tests/test_ops.py
```

## Cost and runtime
A daily run with a new bar recomputes every strategy's targets and every ledger's fund simulation on the full history, and the 16 combiners walk forward.
Measured on a laptop, single process, **under heavy load from unrelated jobs** (load average about 60), so these are upper bounds:
- cold start (empty ledgers, no cache, 75 ledgers initialised): 43 minutes;
- next trading day with the combiner cache warm: 54 minutes (the cache was hit for all 16 combiners; its saving, about 8 minutes of walk-forward
  on an idle machine, was below the load noise, so no speed-up is claimed beyond that);
- a run with nothing new: 4 seconds; a lagging provider appends through its last bar, a stale one (two or more sessions) fails in 4 seconds;
- `benchfolio fetch`: about 3 minutes.
Profile of the cost on an idle machine: strategy targets about 100 s, combiner walk-forward about 8 minutes (GBM 105 s, E2E 63 s, HMM 46 s, the rest
under a minute each), and about 10 s per ledger simulation. The combiner weights are cached in `.benchfolio_cache/` (exact key: combiner, seed, code and
every input up to the last month-end, so a hit returns what a fresh run returns; a month-end or any revised input is a miss). The workflow restores `data/`
and the cache with `actions/cache` and has a 180-minute timeout; hosted runners are usually slower than a laptop, so the margin on the old 120-minute limit
was not demonstrated. It has not been timed on a hosted runner.

Local end-to-end check (a temporary copy of the repository): `benchfolio daily --asof <earlier day>`, then `benchfolio daily` (appended 5 days x 75 ledgers),
then `benchfolio verify` (410 ledger files verified) and `benchfolio daily` again (no-op, no rows). A missing-data day is covered by `tests/test_ops.py`.

## Failures leave a trace
If any step fails, the last step of the workflow appends a `FAIL` row to `track_record/run_log.csv` (when the daily step has not already logged its own),
commits it with the bot identity and uploads the file as an artifact, so a red run is visible in the repository and not only in the Actions log.

## When FRED refuses a download
FRED's CDN sometimes answers 403 to automated requests (it did on 2026-12-19, which cost that day's run). The job then keeps the last
downloaded copy of each series for at most 7 days (the data cache restores it), names the series in `run_log.csv`, and fails after that.
The values are real but not the newest, so a day booked this way can differ marginally from a later recomputation (the cash rate and FX spot).
The durable remedy is FRED's official API: add a repository secret `FRED_API_KEY` (free key from fred.stlouisfed.org) and the job uses it.
