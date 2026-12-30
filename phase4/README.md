# Phase 4 research system

Open [Phase4.html](../Phase4.html) offline or select **Leaderboard** on the website at `/#phase4`. The five scenario counts sort all trials. Search a trial number, filter by group and use the 15-year or five-year chart. The price curves show base-case performance. The stress table and rank always cover 2011–25. The re-entry group includes results in two additional periods.

[Findings](REPORT.md) · [Evaluation contract](PROTOCOL.md) · [Future test](PROSPECTIVE.md) · [Data quality](quality/README.md) · [ML training](ML.md) · [Independent verification](AUDIT.md)

## How to check the delivered evidence

Use the supplied Linux Python 3.12 runtime or install the [project packages](../lab/requirements.txt) and numba 0.68.1 into a project virtual environment. Run from the extracted `folio/` directory. Preserve the delivered results and use a separate copy when rebuilding. No network or paid account is needed to audit the supplied data. Exact runtime versions matter for the original paper seal, numerical reproducibility and byte comparisons.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
.venv/bin/python -B -m phase4.pipeline
```

The default checks both 2027 seals, historical archive evidence, the 18 additional reconciled endpoints, five strategy tests, six forecast tests, eight audit tests, the independent reconstruction and the seven return scenarios per trial. Both verification reports must match. The independent reconstruction shares archived inputs and a signal table with the production engine. Its fee solver, order checks and portfolio accounting are separate.

To replay all steps in a copy, run the following.

```sh
.venv/bin/python -B -m phase4.pipeline --retrain --rebuild
```

The extra switches reproduce scores and compare them with the stored bytes, recreate account results, regenerate follow-up diagnostics and rebuild the study website. The default checks use the delivered historical diagnostics. For individual modules, run `phase4.ml`, `phase4.run --replay`, `phase4.check`, `phase4.analysis`, `phase4.stress_check`, `phase4.boundary`, `phase4.attribution`, `phase4.reconcile` and `phase4.export` in that order with Python's `-B -m` options. In a Playwright environment with Chromium, run `python -B phase4/browser_check.py` for standalone and integrated files. The optional positional inputs `Phase4 Strata http://127.0.0.1:3000/` also check a running local service.

## Resume or review an experiment

```sh
.venv/bin/python -B -m phase4.run --folder ./research-copy --through 20
.venv/bin/python -B -m phase4.run --folder ./research-copy
```

The runner precomputes order histories, verifies unique fingerprints within the study and rejects trial duplicates of Phases 2 and 3. Before pricing, the preflight identified two collisions. We strengthened the completeness test to all five fields and blended industry weights with rank weights. No scored trial was discarded. [The contract](PROTOCOL.md) preceded account scoring. The model specifications and forecast diagnostics were available before final registration. These are exploratory tests, with local checksums and no external preregistration.

The [plan](plan.json) locks 67 input and source hashes, 200 trial definitions and 23 control definitions before account pricing. The runner creates immutable records, ten-trial checkpoint reviews, a [journal](runs/journal.json), a [test family](runs/family.json) and a [manifest](runs/manifest.json). Existing records must agree. The independent verifier checks the saved outputs. A new study needs a separate registry. Never overwrite a locked experiment to accept a different outcome.

| Trial IDs | Decision | Matched comparison |
|---|---|---|
| 1–25 | Five contemporaneous reporting or tenure screens across five factors | Same momentum and factor blend with missing ranks neutral |
| 26–55 | Six weighting schemes at 10, 12, 14, 16 and 18 stocks | Same size at equal weights |
| 56–85 | Five sale signals with six independent recovery conditions | Same exit with no repurchase until annual formation |
| 86–110 | Five market warning sets with five degrees of exposure response | Reset momentum each month |
| 111–140 | Six market experts, six selectors, six sellers, six recovery and six sizing models | Reset momentum or the same permanent exit |
| 141–160 | Ten reserve choices after two different stock decisions | Same stocks and idle cash |
| 161–180 | Sampled news and filing-based price tilts | Reset momentum |
| 181–200 | Five combined rules with four reserve policies each | Same stocks and idle cash |

See [definitions](plan.py) and [implementation](engine.py). Every monthly order includes its signal, entry and end dates. All trial amounts, flags, companies, exits, suspensions and restorations are in the individual [account records](runs/). Trial numbers restart in each phase.

## Interpretation

[Summary](summary.csv) and [annual](annual.csv) columns are decimal fractions. The fields named stress, free, zero, spy, qqq, early, middle and recent are cumulative. CAGR fields and omission scenarios are annualized. The main report and interface express percentages. The smallest gap across the five registered scenarios is worstGap. The drawdown tie-break favors smaller losses. Exposure includes reserve ETFs. Reported Sharpe assumes a zero risk-free rate. The main price sample spans 15 complete portfolio years. The 2026 comparison ends on December 24.

[Holdings with exceptions](flags.csv), [reserve and control accounts](controls.csv), [matched exposure](exposure.csv), [follow-up periods](boundary.csv), [tone shuffles](attribution.csv), [reconciliation](reconciliation.csv), [audit totals](verification.json) and [rank audit](stress-verification.json) preserve separate questions. No follow-up changes a registered strategy or the [sealed paper mandates](../forward27/README.md).
