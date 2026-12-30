# Reproduce and resume Strata research

The supplied archive includes the 50 decisions, their forecasts and a complete offline dashboard. Start in the extracted `folio` directory. Open `Strata.html` and select **50 trials**. For the original snapshot alone, open `campaign/runs/research-01/report-50.html`. The integrated dashboard also contains the later filing checks. The [evaluation](REPORT.md) explains why the apparent leaders did not qualify for deployment.

## Replaying the archive

Tested with Python 3.12.14 on Linux x86-64 and Node.js 24.22.3. Node uses only built-in modules. The Python dependency list is shared with the existing lab. A normal pip install needs a network connection to obtain packages. All historical data used by this campaign is included. The optional browser test needs Playwright and a Chromium executable on PATH.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r lab/requirements.txt
export STRATA_PYTHON="$PWD/.venv/bin/python"
export OPENBLAS_NUM_THREADS=1
python -B -m lab.target_paper check
python -B -m campaign.bridge verify
node campaign/selftest.cjs
node campaign/simtest.cjs
node campaign/launch.cjs 50
python -B -m checks.verify_campaign --through 50
python -B study/analyze.py
python -B -m unittest study.test_study
python -B study/export.py
python -B -m lab.target_paper check
```

The launch command regenerates the unbundled input cache and the seeded random controls. It checks every stored output and the final report against the replay. A completed fit is reused. `analyze.py` regenerates the four campaign CSVs, the reference table and the concentration check. `export.py` reads the completed audits and generates `web/campaign.js` and the offline HTML. Optional UI test after building the file with `python study/browser_check.py bundle`. For the older regression suite, first run `python -B -m lab.features` to rebuild its separate DuckDB dataset, then `python -B -m unittest discover -s tests`.

## Rebuild every model or resume an interrupted run

To recompute campaign training from scratch without touching existing records, use a fresh copy of the project. These commands use a new temporary directory. Run them in the original project after setting the environment variables above.

```sh
fresh=$(mktemp -d)
tar --exclude=.venv --exclude=campaign/cache --exclude=campaign/runs --exclude=__pycache__ --exclude=research.duckdb -cf - . | tar -xf - -C "$fresh"
(
    cd "$fresh" || exit 1
    for through in 10 20 30 40 50
    do
        node campaign/launch.cjs "$through" || exit 1
    done
    "$STRATA_PYTHON" -B -m checks.verify_campaign --through 50
)
cmp campaign/runs/research-01/family.json "$fresh/campaign/runs/research-01/family.json"
```

The runner will also work through all review gates with a single `node campaign/launch.cjs 50`. It loads the archived original forecasts and fits the new models in trials 21–40. The separate filing audit below retrains and verifies the three original forecasts too. Floating point, library, CPU or version differences can cause an exact replay to stop. Preserve the original version and investigate discrepancies. Never overwrite a completed trial. Run one writer at a time. Use a local filesystem supporting hard links.

A trial first receives a dated start record with a unique attempt ID. New records use exclusive links and file and directory synchronization. A failure leaves a failure record. A killed process may leave a start record without a result. Restart the same command in its project copy. The runner verifies the original seal and dataset, the recorded protocol, all earlier outputs and the five reviews. It retries only unfinished work. Changed inputs or specifications require a separate campaign version. Never use a new model to fill a missing old observation.

The fixed plan is in [plan.json](../campaign/plan.json). [The run directory](../campaign/runs/research-01/) holds the versioned protocol, attempts, forecasts, decisions, returns, conclusions, duplicate check, reviews and both corrected test families. [Review notes](REVIEWS.md) record the decisions after each ten. The threshold checklist in [SCREEN.md](SCREEN.md) is an exploratory supplement. It was written after the first batch. It has no role in choosing trial parameters.

## Rebuild supplementary evidence

These steps are separate from the immutable original run. Use the environment above after the complete replay, which populates both caches. The refits take several minutes on a CPU.

```sh
python -B evidence/audit.py
python -B evidence/refit.py
python -B -m study.confirmed
python -B -m checks.sales_growth
python -B -m checks.earlier
python -B recovery/audit.py
python -B recovery/campaign_audit.py --through 50
python -B -m unittest discover -s evidence
python -B -m unittest discover -s recovery
python -B study/analyze.py
python -B -m unittest study.test_study
python -B study/export.py
python -B -m lab.target_paper check
```

The historical replay uses no current quote API or external downloads. All scripts above are independent of new portfolio orders. Do not run training in the sealed production directory or invoke any decision, fill, or settlement command for research. The archive contains a copy of the sealed state for verification, and contains no active jobs or broker credentials. Only the existing original paper jobs remain responsible for future processing.

## Input integrity

- 2027 paper manifest `492028de37c7ed401199e13256672f23d140ee06853f924d8087b864e4c71564`
- Research code `b5eceacaa6690608dc665763741c2bdb3f5d173b04e0a901e228d8dc51b9307d`
- Research data `5614b7497b3eee423bca433787feda0ee961f1b56fae895816195fee550a301c`

These digests detect changes relative to this snapshot. They cannot establish the truth of historical coverage or publication dates.
