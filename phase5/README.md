# Phase 5 · 250 historical trials

[Results](REPORT.md) · [Interactive dashboard](../Phase5.html) · [Experiment registry](plan.json) · [Full summary](summary.csv) · [Controls](controls.csv) · [Verification](AUDIT.md) · [ML](ML.md) · [Form 4 data](insiders/README.md)

Visit `/#phase5` or open the standalone HTML in a current browser. Search by number, filter by group and select a scenario to sort by its outcome. The chart always represents the original cost assumption. Choose a five-year period to compare with SPY, QQQ and the matched control. The evidence section reports p-values, trading costs and risk. ML trials also show forecast quality. The journal covers every ten trials. The trading record and all results are available as CSV downloads.

## Audit and replay

Use the project virtual environment from the folio directory. For another Linux x86-64 system use Python 3.12 with [the original dependencies](../lab/requirements.txt) and numba 0.68.1. Preserve the supplied evidence and run rebuilds in a separate copy. The frozen seals check the runtime. A different environment can change outputs. The archive omits the virtual environment, optional raw SEC quarterly ZIPs and temporary caches. The compact transactions and model outputs are included.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -B -m phase5.pipeline
```

The default audit checks all three 2027 seals, previous economic price repairs, the independent H–J calculations, archived public responses, insider features, 44 tests, 277 account histories, 500 annual comparisons and 1,750 stress results. It requires the two [verification](verification.json) [reports](stress-verification.json) to match. It uses supplied historical inputs offline.

```sh
.venv/bin/python -B -m phase5.pipeline --retrain --rebuild
```

These extra flags train all 40 policies using their locked availability rules and reprice each portfolio. Existing records must match byte for byte. They regenerate follow-up tables and the study interface. The [original terms](PROTOCOL.md), [trial definitions](plan.py), [feature calculations](engine.py), [ML design](models/design.json) and [registry](plan.json) specify the study. The replay uses the earlier closing-auction, cash, corporate action and fee machinery. No forecasts use the new collector retrospectively.

For a partial run in a new folder, use `.venv/bin/python -B -m phase5.run --folder ./copy --through 20` and rerun without the final two arguments to finish it. The lock contains 63 sources, controls, policies and fingerprints. A separate folder keeps the delivered experiment ledger intact. Follow-up results include [matched exposure](exposure.csv), [three five-year periods](periods.csv) and [endpoint reconciliation](reconciliation.csv). The HTML requires a browser with gzip decompression support. Optional Playwright tests are `python -B phase5/browser_check.py` and `python -B desk/browser_check.py` with Chromium installed. Each accepts an optional list of artifact names and a local website URL.
