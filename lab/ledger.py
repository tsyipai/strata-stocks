"""Independent, self-financing reconstruction of annual equal-weight accounts."""
from math import fsum, isfinite
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
FAILURES = {"SIVB": "2023-03-10", "SBNY": "2023-03-13", "FRC": "2023-05-01"}


def _dated(frame):
    days = pd.DatetimeIndex(pd.to_datetime(frame.index))
    if (days.hasnans or days.has_duplicates or days.tz is not None or
            not days.is_monotonic_increasing or not days.equals(days.normalize())
            or not frame.columns.is_unique):
        raise ValueError("Expected unique tickers and ascending daily observations")
    return frame.set_axis(days.strftime("%Y-%m-%d").rename("date"))


def _slot_size(wealth, positions, orders, rate):
    """Solve the cash budget directly by bisection, in dollars per target slot.

    orders includes cash slots (False). One trade per ticker nets the old and
    new allocations. Removed positions are sold in full, including at stale marks.
    """
    liquidations = fsum(v for k, v in positions.items() if not orders.get(k))
    previous = [positions.get(k, 0.) for k, execute in orders.items() if execute]
    low, high = 0., wealth / len(orders)
    for _ in range(60):
        size = (low + high) / 2
        volume = liquidations + fsum(abs(size - v) for v in previous)
        if len(orders) * size + rate * volume <= wealth:
            low = size
        else:
            high = size
    return low


def _marks(series, ticker):
    values = series.to_numpy(dtype=float, copy=True)
    if np.isinf(values).any() or (values <= 0).any():
        raise ValueError(f"Invalid adjusted price for {ticker}")
    observed = np.flatnonzero(~np.isnan(values))
    if not len(observed) or observed[0] != 0:
        return None, "entry unavailable, cash", None
    final = observed[-1]
    last = series.index[final]
    issues = []
    if final + 1 > len(observed):
        issues.append("interior quote gap, carry")
    # Last-observation carry without using subsequent prices to fill past days.
    values = values[np.maximum.accumulate(np.where(np.isnan(values), 0, np.arange(len(values))))]
    if final < len(series) - 1:
        failure = FAILURES.get(ticker)
        if failure and failure <= series.index[-1]:
            values[series.index >= failure] = 0.
            issues.append("bank failure, write off")
        else:
            issues.append("last mark held flat")
    return values, " / ".join(issues) or "observed", last


def reconstruct(quotes, picks, daily=None, *, capital=10000., bps=10., atol=1e-6, settlements=None):
    """Return trade ledger, annual reconciliation, and USD NAV by date and model.

    Pass a wide adjusted-close panel, long picks (model/year/trade/ticker), and
    optionally a wide reference NAV panel. The reference is used only for testing.
    When settlements are supplied, use economic marks including acquisition
    proceeds. At year-end settle each predecessor into its cash or successor
    position before pricing the next set of orders.
    """
    if not (isfinite(capital) and capital > 0 and 0 <= bps <= 100
            and isfinite(atol) and atol >= 0):
        raise ValueError("Invalid account parameters")
    prices = _dated(quotes)
    reference = _dated(daily) if daily is not None else None
    p = picks.copy()
    if "trade" not in p and "entry" in p:
        p = p.rename(columns={"entry": "trade"})
    required = ["model", "year", "trade", "ticker"]
    if (p.empty or not set(required).issubset(p) or p[required].isna().any().any()
            or not set(p.ticker).issubset(prices.columns)):
        raise ValueError("Missing picks, fields or ticker history")
    years = pd.to_numeric(p.year)
    if not (years == years.astype(int)).all():
        raise ValueError("Invalid selection year")
    p["year"] = years.astype(int)
    p["trade"] = pd.to_datetime(p.trade).dt.strftime("%Y-%m-%d")
    if "signal" in p:
        if not (pd.to_datetime(p.signal).dt.strftime("%Y-%m-%d") < p.trade).all():
            raise ValueError("Signals must precede execution")
    rate = bps / 10000
    trades, summaries, curves = [], [], {}
    for model, records in p.groupby("model", sort=False):
        portfolio = {}  # ticker -> (adjusted units, last marked price, last quote date)
        cash = capital
        running = []
        end = None
        for year, selection in records.groupby("year", sort=True):
            trade = selection.trade.iloc[0]
            tickers = selection.ticker.tolist()
            n = len(tickers)
            if not 1 <= n <= 20 or len(set(tickers)) != n:
                raise ValueError(f"Invalid annual portfolio for {model} in {year}")
            if "weight" in selection and not np.allclose(selection.weight, 1 / n, atol=1e-8, rtol=0):
                raise ValueError("Ledger requires equal weights")
            prior = prices.index[prices.index < f"{year}-01-01"]
            if (not len(prior) or prior[-1] != trade or not trade.startswith(f"{year-1}-12-")
                    or selection.trade.nunique() != 1 or (end is not None and end != trade)):
                raise ValueError(f"Nonconsecutive or invalid rebalance for {model} in {year}")
            window = prices.loc[trade:f"{year}-12-31", tickers]
            if len(window) < 2:
                raise ValueError(f"No holding period for {model} in {year}")
            end = window.index[-1]
            opening = {k: q * mark for k, (q, mark, _) in portfolio.items()}
            wealth = cash + fsum(opening.values())
            if not running:
                running.append(pd.Series([wealth], index=window.index[:1]))
            elif abs(wealth - running[-1].iloc[-1]) > max(1e-8, wealth * 1e-12):
                raise ValueError("Opening balance does not match prior close")
            orders = window.iloc[0].notna().to_dict()
            slot = _slot_size(wealth, opening, orders, rate)
            cash_before = cash
            fills = {}
            # Exits appear as separate rows so fees reconcile even when the
            # portfolio turns over completely. Use the previous final marks.
            names = tickers + sorted(set(portfolio) - set(tickers))
            nav = np.zeros(len(window))
            year_rows = []
            for ticker in names:
                old_units, old_mark, old_day = portfolio.get(ticker, (0., 0., None))
                beginning = opening.get(ticker, 0.)
                selected = ticker in orders
                if selected:
                    marks, status, last = _marks(window[ticker], ticker)
                    missing = int(window[ticker].isna().sum())
                else:
                    marks, status, last, missing = None, "exit", old_day, 0
                if marks is None:
                    units, invested, closing = 0., 0., 0.
                    price = old_mark if ticker in portfolio else None
                    if beginning and old_day != trade:
                        status += " / stale sale"
                else:
                    price = marks[0]
                    units = slot / price
                    invested, closing = units * price, units * marks[-1]
                    fills[ticker] = (units, marks[-1], last)
                    nav += units * marks
                change = invested - beginning
                fee = abs(change) * rate
                cash -= change + fee
                year_rows.append(dict(model=model, year=year, trade=trade, end=end, ticker=ticker,
                    selected=selected, opening=beginning, opening_units=old_units,
                    trade_price=price, traded_units=units-old_units, traded=change, fee=fee,
                    units=units, invested=invested,
                    reserved_cash=slot if selected and marks is None else 0.,
                    end_price=None if marks is None else marks[-1], ending=closing,
                    last_quote=last, missing_days=missing, status=status))
            trades.extend(year_rows)
            portfolio = fills
            fees = fsum(r["fee"] for r in year_rows)
            volume = fsum(abs(r["traded"]) for r in year_rows)
            reserve = fsum(r["reserved_cash"] for r in year_rows)
            rounding = max(1e-8, wealth * 1e-12)
            if abs(cash - reserve) > rounding or abs(wealth - fees - cash - nav[0]) > rounding:
                raise ValueError(f"Unbalanced account for {model} in {year}")
            cash = reserve  # remove only floating-point residue
            nav += cash
            # The rebalance close is marked before charging the new order fees.
            if settlements is not None:
                for event in settlements.itertuples():
                    if not (trade < event.effective <= end and event.ticker in portfolio):
                        continue
                    quantity, final_mark, _ = portfolio.pop(event.ticker)
                    proceeds = quantity * final_mark
                    if event.action == 'cash':
                        cash += proceeds
                    elif event.action == 'stock':
                        price = prices.at[end, event.successor]
                        if not np.isfinite(price) or price <= 0:
                            raise ValueError("Cannot value merger shares")
                        # Mixed deals leave the cash component idle until the
                        # rebalance. Only successor shares can offset new buys.
                        if getattr(event, 'cash_component', 0) > 0:
                            fraction = event.reference_adjusted / event.last_raw
                            fixed = quantity * fraction * event.cash_component
                            if not 0 <= fixed <= proceeds:
                                raise ValueError("Invalid cash component")
                            cash += fixed
                            proceeds -= fixed
                        previous_units = portfolio.get(event.successor, (0.,))[0]
                        portfolio[event.successor] = (previous_units+proceeds/price,price,end)
                    else:
                        raise ValueError("Invalid settlement")
                    row = next(r for r in year_rows if r['ticker']==event.ticker)
                    row['status'] = 'merger to ' + ('cash' if event.action=='cash' else event.successor)
                if abs(cash + fsum(q*price for q,price,_ in portfolio.values()) - nav[-1]) > 1e-6:
                    raise ValueError("Unbalanced settlement")
            nav[0] = wealth
            running.append(pd.Series(nav[1:], index=window.index[1:]))
            error = None
            if reference is not None:
                if model not in reference or not window.index.equals(reference.loc[trade:end].index):
                    raise ValueError(f"Incomplete reference calendar for {model} in {year}")
                diff = np.abs(nav - reference.loc[trade:end, model].to_numpy(dtype=float))
                error = diff.max()
                if not np.isfinite(error) or error > atol:
                    raise ValueError(f"NAV mismatch for {model} on {window.index[diff.argmax()]}: {error}")
            summaries.append(dict(model=model, year=year, trade=trade, end=end, picks=n,
                filled=sum(orders.values()), opening=wealth, cash_before=cash_before, traded=volume,
                fees=fees, cash_after=reserve, closing=nav[-1], turnover=volume / wealth if wealth else 0.,
                sessions=len(nav)-1, missing_days=int(window.isna().any(axis=1).sum()),
                missing_quotes=int(window.isna().sum().sum()), max_error=error))
        curves[model] = pd.concat(running)
    return pd.DataFrame(trades), pd.DataFrame(summaries), pd.DataFrame(curves)


def main():
    quotes = pd.read_parquet(ROOT / "data" / "quotes.parquet")
    selections = pd.read_csv(RESULTS / "picks.csv")
    reference = pd.read_csv(RESULTS / "daily.csv", index_col="date")
    ledger, check, nav = reconstruct(quotes, selections, reference)
    if not nav.index.equals(reference.index) or nav.isna().any().any():
        raise ValueError("Daily reference and model coverage differ")
    ledger.to_csv(RESULTS / "ledger.csv", index=False)
    check.to_csv(RESULTS / "reconciliation.csv", index=False)
    print(f"{nav.size:,} daily marks across {len(nav.columns)} models. Max error ${check.max_error.max():.9f}")
    print(ledger.loc[~ledger.status.isin(["observed", "exit"]),
                     ["model", "year", "ticker", "status", "missing_days"]].to_string(index=False))


if __name__ == "__main__":
    main()
