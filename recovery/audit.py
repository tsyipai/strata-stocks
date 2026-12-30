"""Independent conditional sensitivity of the 2021–25 forecasts. Standard library only."""
import csv
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
FORECASTS = HERE.parent / "lab/results/targets/forecasts.csv"


def read(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def cases(e):
    """Return scenario endpoints. Both depend on the assumptions in the evidence row."""
    if e["method"] == "unknown":
        return None
    entry, end, ratio, extra, cap, initial, final, rounding = (
        float(e[field]) for field in ("entry_value", "end_value", "ratio", "extra",
                                      "cap", "adj_base", "adj_end", "rounding"))
    if min(entry - rounding, end - rounding, ratio, initial, final) <= 0:
        raise ValueError("Nonpositive price or index")
    low = ((end - rounding) * ratio * final / initial + extra) / (entry + rounding) - 1
    high = ((end + rounding) * ratio * final / initial + extra + cap) / (entry - rounding) - 1
    return low, high


def score(rows, predictions):
    """Brier loss for final forecast and historical baseline with shared labels."""
    return tuple(mean((float(row[key]) - y)**2 for row, y in zip(rows, predictions))
                 for key in ("beat_prob", "beat_base"))


def main():
    pool = [r for r in read(FORECASTS) if 2021 <= int(r["year"]) <= 2025]
    observed = [r for r in pool if r["total"]]
    missing = [r for r in pool if not r["total"]]
    evidence = read(HERE / "evidence.csv")
    sources = {r["ticker"]: r for r in evidence}
    if (len(sources) != len(evidence) or len(missing) != len(sources)
            or sources.keys() != {r["ticker"] for r in missing}
            or any(r["selected_rank"] or r["status"] != "unresolved" for r in missing)):
        raise ValueError("Historical population changed. Review the audit inputs.")
    extra, labels, uncertain, table = [], [], [], []
    for r in missing:
        k = r["ticker"]
        e = sources[k]
        if e["method"] in ("stock exchange", "cash", "cash and contingent right", "spin-off price only"):
            if not r["entry"] < e["event_or_archive_date"] <= r["end"]:
                raise ValueError("Mismatch between holding window and settlement")
        pair = cases(e)
        benchmark = float(r["spy"])
        outcome = ""
        if pair and (pair[0] > benchmark or pair[1] <= benchmark):
            outcome = int(pair[0] > benchmark)
            extra.append(r)
            labels.append(outcome)
        else:
            uncertain.append(r)
        table.append(dict(year=r["year"], ticker=k, entry=r["entry"], end=r["end"],
                          method=e["method"], scenario_low=pair[0] if pair else "",
                          scenario_high=pair[1] if pair else "", spy=benchmark,
                          conditional_beat=outcome, frozen_probability=r["beat_prob"]))
    with (HERE / "scenarios.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=table[0])
        writer.writeheader()
        writer.writerows(table)
    actual = [int(float(r["beat"])) for r in observed]
    reports = [("Original observed", observed, actual),
               ("With supported scenarios", observed + extra, actual + labels)]
    for value, scenario in [(0, "All unknowns trail SPY"), (1, "All unknowns beat SPY")]:
        reports.append((scenario, observed + extra + uncertain, actual + labels + [value]*len(uncertain)))
    lines = ["# Sensitivity to missing annual outcomes", "",
             "Fixed 2021–25 forecasts. Lower Brier scores indicate smaller squared probability errors.",
             "", "| Scenario | Security-years | Beat SPY | Model Brier | Baseline Brier |",
             "|---|---:|---:|---:|---:|"]
    for name, rows, outcomes in reports:
        model, base = score(rows, outcomes)
        lines.append(f"| {name} | {len(rows)} | {mean(outcomes):.2%} | {model:.6f} | {base:.6f} |")
    # Each missing label contributes independently to the average loss difference.
    # This bound requires no assumptions about rights, dividends or bank equity.
    def difference(row, label):
        return (float(row["beat_prob"]) - label)**2 - (float(row["beat_base"]) - label)**2
    fixed = sum(difference(r, y) for r, y in zip(observed, actual))
    lower, upper = [(fixed + sum(op(difference(r, 0), difference(r, 1)) for r in missing))
                    / len(pool) for op in (min, max)]
    lines.extend(["", f"Across all {2**len(missing):,} possible win/loss assignments for the "
                  f"{len(missing)} missing forecasts, the model Brier score minus the baseline "
                  f"ranges from {lower:+.6f} to {upper:+.6f}. Negative values favor the model.",
                  "", f"The evidence supports {len(extra)} conditional comparisons, including "
                  f"{sum(labels)} above SPY. Unresolved tickers are "
                  + ", ".join(r["ticker"] for r in uncertain) + ".",
                  "", "The original blend selected none of these 16 security-years. Other trials can hold them. See the [separate campaign audit](CAMPAIGN.md).",
                  "", "See [assumptions](README.md), [inputs](evidence.csv) and [individual results](scenarios.csv)."])
    text = "\n".join(lines) + "\n"
    (HERE / "REPORT.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
