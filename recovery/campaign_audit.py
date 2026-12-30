"""Revalue submitted annual baskets after the fact. No simulation service or campaign writes."""
import argparse
import csv
from hashlib import sha256
import json
from math import isclose, prod
from pathlib import Path

if __package__:
    from .audit import HERE, FORECASTS, cases, read
else:
    from audit import HERE, FORECASTS, cases, read

ROOT = HERE.parent / "campaign"
RUN = ROOT / "runs/research-01"


def check(condition, why):
    if not condition:
        raise ValueError(why)


def close(actual, expected, what):
    check(isclose(actual, expected, abs_tol=1e-8, rel_tol=1e-10), f"{what}: {actual} != {expected}")


def snapshot(protocol):
    matches = []
    for path in sorted((ROOT / "cache").rglob("annual.json")):
        raw = path.read_bytes()
        data = json.loads(raw)
        if data["state"] != protocol["state"]:
            continue
        digest = sha256(raw).hexdigest()
        check(path.with_suffix(".json.sha256").read_text().strip() == digest,
              "Campaign cache checksum mismatch")
        matches.append((data["years"], digest))
    check(len(matches) == 1, "Expected one matching annual.json under campaign/cache")
    years, digest = matches[0]
    check([y["info"]["year"] for y in years] == protocol["years"], "Annual calendar mismatch")
    return years, digest


def completed(run, protocol, through=None):
    available = {int(p.stem.split("-")[1]): p for p in run.glob("trial-[0-9][0-9].json")}
    n = max(available, default=0) if through is None else through
    check(1 <= n <= len(protocol["plan"]), "Trial limit outside plan")
    trials = []
    for i in range(1, n+1):
        check(i in available, f"Trial {i} is not complete")
        row = json.loads(available[i].read_text())
        check(row["trial"] == protocol["plan"][i-1] and row["trial"]["id"] == i,
              f"Protocol mismatch at trial {i}")
        trials.append(row)
    return trials


def outcomes(years):
    labels = {(int(r["year"]), r["ticker"]): r for r in read(FORECASTS)}
    raw = read(HERE / "evidence.csv")
    evidence = {r["ticker"]: r for r in raw}
    missing, counts = {}, {}
    for y in years:
        info = y["info"]
        for t, mark in y["tape"].items():
            key = info["year"], t
            row = labels[key]
            check((row["security_id"], row["entry"], row["end"]) ==
                  (mark["security"], info["entry"], info["end"]), f"Identity mismatch {key}")
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            if row["total"]:
                close(float(row["total"]), mark["path"][-1]-1, f"Label mismatch {key}")
                check(not mark["unresolved"], f"Unexpected unresolved mark {key}")
                continue
            check(row["status"] == "unresolved" and t in evidence, f"Review outcome {key}")
            e = evidence[t]
            pair = cases(e)
            if e["method"] in ("cash", "cash and contingent right", "spin-off price only", "stock exchange"):
                check(row["entry"] < e["event_or_archive_date"] <= row["end"], f"Event timing {key}")
            check(mark["filled"], f"Missing trade {key}")
            if pair is None:
                check(not mark["unresolved"] and "write off" in mark["status"]
                      and mark["path"][-1] == 0, f"Unexpected bank treatment {key}")
            else:
                check(mark["unresolved"] and mark["status"] == "last mark held flat",
                      f"Unexpected carry {key}")
            missing[key] = dict(year=key[0], ticker=t, forecast_label=row["status"],
                                campaign_exit=mark["status"], campaign_unresolved=mark["unresolved"],
                                campaign_return=mark["path"][-1]-1, method=e["method"],
                                cash_fraction=(float(e["extra"])/float(e["entry_value"]) if t == "PBCT" else 0.),
                                split_parent=(float(e["end_value"])/(float(e["extra"])+float(e["end_value"])) if t == "FBHS" else 0.),
                                recovered_low=pair[0] if pair else "", recovered_high=pair[1] if pair else "")
    check(len(missing) == len(raw) == len(evidence), "Evidence no longer matches the forecast gaps")
    return missing, counts


def position(ticker, tape, item=None, side=None):
    """Return terminal gross growth and the fraction of original capital in each surviving equity."""
    mark = tape[ticker]
    if not mark["filled"]:
        return 1., {}
    growth = mark["path"][-1]
    successor = mark["successor"]
    fixed = mark["cashRatio"]
    if side and item and mark["unresolved"]:
        growth = 1 + item["recovered_" + side]
        method = item["method"]
        if method in ("cash", "cash and contingent right"):
            successor = None
        elif ticker == "PBCT":
            successor = tape["MTB"]["security"]
            fixed = item["cash_fraction"]
        elif ticker == "FBHS":
            # Both distributed securities leave the candidate list. Their combined value
            # is sold on the next rebalance. Keep their components distinct for netting.
            parent_share = item["split_parent"]
            return growth, {mark["security"]: growth*parent_share, "distributed:MBC": growth*(1-parent_share)}
    check(0 <= fixed <= growth + 1e-9, "Invalid cash leg")
    return growth, ({successor: growth-fixed} if successor and growth > fixed else {})


def replay(years, trial, missing, side=None, bps=10):
    """Independent annual ledger. Same weights and proportional fee on the netted trade dollars."""
    opening, book, folds = 10000., {}, []
    original = trial["output"]["folds"]
    check(len(original) == len(years), "Partial trial")
    for year, fold in zip(years, original):
        info, tape = year["info"], year["tape"]
        check(all(info[k] == fold[k] for k in ("year", "entry", "end", "signal")), "Misdated fold")
        picks = fold["picks"]
        close(sum(p["weight"] for p in picks), 1., "Total weight")
        targets = {p["security"]: p["weight"] for p in picks if tape[p["ticker"]]["filled"]}
        check(len(targets) == sum(tape[p["ticker"]]["filled"] for p in picks), "Duplicate buy")
        for p in picks:
            mark = tape[p["ticker"]]
            check(all(mark[k] == p[k] for k in ("security", "status", "unresolved")), "Pick mismatch")
            close(p["gross"], mark["path"][-1]-1, "Gross return")
        # Iterating the net buy/sell fee solves the post-cost budget to machine precision.
        after = opening
        for _ in range(20):
            traded = sum(abs(book.get(s, 0.) - after*w) for s, w in targets.items())
            traded += sum(value for s, value in book.items() if s not in targets)
            updated = opening - traded*bps/10000
            if abs(updated-after) < 1e-10:
                after = updated
                break
            after = updated
        else:
            raise ValueError("Fee calculation did not converge")
        book, end = {}, 0.
        for p in picks:
            t = p["ticker"]
            amount = after*p["weight"]
            multiplier, retained = position(t, tape, missing.get((info["year"], t)), side)
            end += amount*multiplier
            for s, value in retained.items():
                book[s] = book.get(s, 0.) + amount*value
        net = end/opening-1
        if side is None:
            close(net, fold["net" if bps == 10 else "stress"], "Annual net return")
            if bps == 10:
                close(end, fold["closing"], "Closing value")
                close(opening-after, fold["fees"], "Fees")
        folds.append((net, opening-after))
        opening = end
    total = opening/10000-1
    if side is None:
        expected = trial["summary"]["total"] if bps == 10 else trial["output"]["sensitivity"]["stress"]
        close(total, expected, "Cumulative return")
    return total, folds


def assess(years, trials, missing):
    summary, selected = [], []
    spy = prod(1+y["info"]["spy"] for y in years)-1
    for trial in trials:
        number = trial["trial"]["id"]
        results = {(bps, side): replay(years, trial, missing, side, bps)
                   for bps in (10, 50) for side in (None, "low", "high")}
        total, low, high = [results[10, s][0] for s in (None, "low", "high")]
        stress, stress_low, stress_high = [results[50, s][0] for s in (None, "low", "high")]
        gaps = carries = 0
        for j, f in enumerate(trial["output"]["folds"]):
            for p in f["picks"]:
                row = missing.get((f["year"], p["ticker"]))
                if row is None:
                    continue
                gaps += 1
                carries += int(p["unresolved"])
                selected.append(dict(trial=number, **row, weight=p["weight"], original_fold=f["net"],
                                     fold_low=results[10,"low"][1][j][0], fold_high=results[10,"high"][1][j][0]))
        check(carries == trial["summary"]["missing"], "Unresolved selection count changed")
        summary.append(dict(trial=number, rule=trial["trial"]["spec"]["rule"],
                            missing_forecast_labels=gaps, carried_marks=carries, bank_writeoffs=gaps-carries,
                            original=total, low=low, high=high, delta_low_pp=100*(low-total),
                            delta_high_pp=100*(high-total), spy=spy, original_50bps=stress,
                            low_50bps=stress_low, high_50bps=stress_high))
    return summary, selected


def write_table(name, rows, fields=None):
    with (HERE / name).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def interval(lo, hi):
    if abs(lo-hi) < 1e-9:
        return f"{lo:.2%}"
    return f"{lo:.2%} to {hi:.2%}"


def report(summary, selected, missing, counts, digest):
    n = len(summary)
    fields = ["trial", *next(iter(missing.values())), "weight", "original_fold", "fold_low", "fold_high"]
    write_table("campaign_trials.csv", summary)
    write_table("campaign_selections.csv", selected, fields)
    discrepancies = []
    for k, item in sorted(missing.items()):
        numbers = [str(r["trial"]) for r in selected if (r["year"], r["ticker"]) == k]
        discrepancies.append(dict(**item, trial_ids=" ".join(numbers)))
    write_table("campaign_gaps.csv", discrepancies)
    affected = [r for r in summary if r["missing_forecast_labels"]]
    carried = sum(r["campaign_unresolved"] for r in selected)
    flat = sum(r["campaign_unresolved"] for r in discrepancies)
    spy = summary[0]["spy"]
    lines = [
        "# Campaign sensitivity to missing annual returns", "",
        f"Trials 1–{n} cover 2021–25. **{len(affected)} of {n} trials** selected a security-year "
        f"without a forecast label. Of {len(selected)} such selections, {carried} used a stale price and "
        f"{len(selected)-carried} used the campaign's bank write-off convention.", "",
        f"Across {sum(counts.values()):,} candidate security-years, {counts['observed']:,} annual labels "
        f"were observed and {counts['settled']} used documented settlements. The remaining {len(missing)} "
        f"lack a forecast label. For terminal valuation, the campaign carried {flat} last prices forward "
        f"and wrote off {len(missing)-flat} failed-bank holdings. A write-off is an accounting assumption. "
        "The actual common-equity recovery remains unknown.", "",
        f"## Results by group against SPY ({spy:.2%} cumulative)", "",
        "| Trials | Missing labels held | Stale prices held | Bank write-offs | Trials beating SPY, original | Low | High |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    blocks = [(i, min(i+9, n)) for i in range(1, n+1, 10)]
    if n > 10:
        if n > 20:
            blocks.append((11, n))
        blocks.append((1, n))
    for a,b in blocks:
        batch = summary[a-1:b]
        sums = [sum(t[k] for t in batch) for k in ("missing_forecast_labels", "carried_marks", "bank_writeoffs")]
        wins = [sum(t[k] > spy for t in batch) for k in ("original", "low", "high")]
        lines.append(f"| {a}–{b} | " + " | ".join(map(str, sums+wins)) + " |")
    if selected:
        lines += ["", "## Affected holdings", "",
                  "| Trial | Year | Holding | Weight | Recorded return | Supplemental scenario |",
                  "|---:|---:|---|---:|---:|---:|"]
        for s in selected:
            mark = (interval(s["recovered_low"], s["recovered_high"])
                    if s["campaign_unresolved"] else "Unknown, write-off retained")
            lines.append(f"| {s['trial']} | {s['year']} | {s['ticker']} | {s['weight']:.2%} | "
                         f"{s['campaign_return']:.2%} | {mark} |")
        lines += ["", "## Five-year returns of affected trials", "",
                  "| Trial | Rule | Recorded | Supplemental scenario | Change in percentage points |",
                  "|---:|---|---:|---:|---:|"]
        for t in affected:
            delta = f"{t['delta_low_pp']:+.3f}"
            if abs(t["delta_high_pp"]-t["delta_low_pp"])>1e-7:
                delta += f" to {t['delta_high_pp']:+.3f}"
            lines.append(f"| {t['trial']} | {t['rule']} | {t['original']:.2%} | "
                         f"{interval(t['low'], t['high'])} | {delta} |")
    lines += ["", "## Scope and checks", "",
              "Each selection counts once per trial and year. The original blend and the first ten research trials are distinct. "
              "The first ten and each following batch appear above, with any partial group ending at the requested trial.",
              "",
              "The independent replay matched every archived annual return and cumulative result at 10 and 50 basis points "
              "and checked original closing balances and 10-basis-point fees. It then kept all recorded weights and security "
              "choices fixed and replaced only unresolved annual marks with the [documented scenarios](README.md). "
              "The table uses 10 basis points. Turnover is recalculated against the previous closing positions, "
              "including successor shares. Cash proceeds earn zero. Rebalances start from $10,000 and compound through five years.",
              "",
              "Low and high refer to the contingent payment and annual-report rounding assumptions. The endpoints are "
              "illustrative and do not cover every uncertainty. The bank write-offs remain unchanged in both replays. "
              "No daily risk estimates, random benchmarks, significance tests, rankings or live orders were recalculated.",
              "",
              "[All trials and fee stress](campaign_trials.csv) · [Selected positions](campaign_selections.csv) · "
              "[All missing labels](campaign_gaps.csv) · [Source evidence](evidence.csv)", "",
              f"Snapshot SHA-256 `{digest}`.", ""]
    (HERE / "CAMPAIGN.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines[:6]))
    print(f"Reconciled {n} trials at both fee levels.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--through", type=int, help="Last completed trial to include, 1–50. Defaults to latest.")
    args = parser.parse_args()
    protocol = json.loads((RUN / "protocol.json").read_text())
    trials = completed(RUN, protocol, args.through)
    years, digest = snapshot(protocol)
    missing, counts = outcomes(years)
    summary, selected = assess(years, trials, missing)
    report(summary, selected, missing, counts, digest)


if __name__ == "__main__":
    main()
