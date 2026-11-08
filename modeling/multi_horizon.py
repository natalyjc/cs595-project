"""Direct multi-horizon CO2 forecasts (h = 1..5 years ahead): 50/50 blend of Ridge and long-run trend.

For each horizon h, the target is log(CO2_{t+h}) - log(CO2_t), predicted from the
5-year window ending at t. Splits are by TARGET year so no target leaks across splits:
    train: t+h <= 2021   validation: t+h in 2022-2023   test: t+h in 2024-2026

Per horizon:
  1. Tune Ridge alpha on validation.
  2. Refit on train+val, score Ridge, trend, naive and the blend on test;
     check conformal 90% interval coverage for the blend.
  3. Refit Ridge on all rows and forecast 2027..2031 from t = 2026 with the blend.

Run from the project root:  python modeling/multi_horizon.py
Writes modeling/results/multi_horizon_*.csv and forecasts.json.
"""
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from evaluate import OUT, ROOT, build_features, build_table, feature_cols, metrics

HORIZONS = range(1, 6)
LAST_YEAR = 2026
ALPHAS = [1, 10, 100, 300, 1000, 3000, 10000]
COVERAGE = 0.9


def ridge(alpha):
    return make_pipeline(StandardScaler(), Ridge(alpha=alpha))


def trend(d, h):
    return h * d["g_expanding"].to_numpy()


def conformal_q(residuals):
    n = len(residuals)
    return np.quantile(np.abs(residuals), min(1.0, COVERAGE * (1 + 1 / n)))


def evaluate_horizon(h):
    X = build_table(horizon=h)
    cols = feature_cols(X)
    target_year = X.year + h
    train = X[target_year <= 2021]
    val = X[target_year.between(2022, 2023)]
    test = X[target_year >= 2024]
    trainval = pd.concat([train, val])

    # Tune Ridge on validation.
    val_scores = {}
    for a in ALPHAS:
        m = ridge(a).fit(train[cols], train.y)
        val_scores[a] = metrics(val, m.predict(val[cols]))["mae_growth_pp"]
    alpha = min(val_scores, key=val_scores.get)

    m_tr = ridge(alpha).fit(train[cols], train.y)
    val_pred = {"ridge": m_tr.predict(val[cols]), "trend_longrun": trend(val, h),
                "naive": np.zeros(len(val))}
    m_tv = ridge(alpha).fit(trainval[cols], trainval.y)
    test_pred = {"ridge": m_tv.predict(test[cols]), "trend_longrun": trend(test, h),
                 "naive": np.zeros(len(test))}
    for p in (val_pred, test_pred):
        p["blend"] = (p["ridge"] + p["trend_longrun"]) / 2

    rows = []
    for name in val_pred:
        v, t = metrics(val, val_pred[name]), metrics(test, test_pred[name])
        rows.append({"horizon": h, "model": name,
                     "alpha": alpha if name == "ridge" else None,
                     "n_train": len(train), "n_val": len(val), "n_test": len(test),
                     "val_mae_growth_pp": v["mae_growth_pp"],
                     "test_mae_growth_pp": t["mae_growth_pp"],
                     "test_mape_pct": t["mape_pct"], "test_mae_mt": t["mae_mt"]})

    # Fixed 50/50 blend at every horizon: picking ridge vs trend per horizon on validation
    # was noisy (val and test disagreed) and made forecast paths jump between horizons.
    chosen = "blend"
    q_val = conformal_q(val.y - val_pred[chosen])
    test_cov = np.mean(np.abs(test.y - test_pred[chosen]) <= q_val)
    # Final interval uses all out-of-sample residuals (val from train fit, test from train+val fit).
    q_final = conformal_q(np.concatenate([val.y - val_pred[chosen], test.y - test_pred[chosen]]))

    summary = {"horizon": h, "chosen": chosen, "alpha": alpha,
               "q_val": q_val, "test_coverage": test_cov, "q_final": q_final}
    return rows, summary, X, cols


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    feats, df = build_features()
    origin = feats[feats.year == LAST_YEAR]

    all_rows, summaries, forecasts = [], [], []
    q_prev = 0.0
    for h in HORIZONS:
        rows, s, X, cols = evaluate_horizon(h)
        all_rows += rows
        # Intervals should not shrink as the horizon grows.
        s["q_final"] = max(s["q_final"], q_prev)
        q_prev = s["q_final"]
        summaries.append(s)

        pred = (ridge(s["alpha"]).fit(X[cols], X.y).predict(origin[cols]) + trend(origin, h)) / 2
        base = origin.co2_emissions_mt.to_numpy()
        forecasts.append(pd.DataFrame({
            "country": origin.country.to_numpy(), "region": origin.region.to_numpy(),
            "year": LAST_YEAR + h, "horizon": h, "model": s["chosen"],
            "co2_pred_mt": base * np.exp(pred),
            "co2_lo_mt": base * np.exp(pred - s["q_final"]),
            "co2_hi_mt": base * np.exp(pred + s["q_final"]),
        }))

    res = pd.DataFrame(all_rows)
    res.to_csv(OUT / "multi_horizon_results.csv", index=False)
    summ = pd.DataFrame(summaries)
    summ.to_csv(OUT / "multi_horizon_summary.csv", index=False)
    fc = pd.concat(forecasts, ignore_index=True).sort_values(["country", "year"])
    fc.to_csv(OUT / "multi_horizon_forecasts.csv", index=False)

    print("Test MAE in growth (pct points) by horizon:")
    print(res.pivot(index="horizon", columns="model", values="test_mae_growth_pp")
          .to_string(float_format="%.2f"))
    print("\nValidation MAE in growth (pct points):")
    print(res.pivot(index="horizon", columns="model", values="val_mae_growth_pp")
          .to_string(float_format="%.2f"))
    print("\nRows per split:")
    print(res[res.model == "ridge"][["horizon", "n_train", "n_val", "n_test", "alpha"]]
          .to_string(index=False))
    print("\n90% interval for the blend by horizon:")
    for s in summaries:
        print(f"  h={s['horizon']} {s['chosen']:14s} val-calibrated +/-{100*(np.exp(s['q_val'])-1):.1f}% "
              f"(test coverage {100*s['test_coverage']:.0f}%), final +/-{100*(np.exp(s['q_final'])-1):.1f}%")

    # JSON for the app: history + forecast per country.
    hist = df[["country", "year", "co2_emissions_mt"]]
    payload = {"last_observed_year": LAST_YEAR, "interval": f"{int(COVERAGE*100)}% conformal",
               "countries": {}}
    for c, d in fc.groupby("country"):
        h_ = hist[hist.country == c]
        payload["countries"][c] = {
            "region": d.region.iloc[0],
            "history": {int(y): float(v) for y, v in zip(h_.year, h_.co2_emissions_mt)},
            "forecast": [{"year": int(r.year), "model": r.model, "co2_mt": round(r.co2_pred_mt, 2),
                          "lo": round(r.co2_lo_mt, 2), "hi": round(r.co2_hi_mt, 2)}
                         for r in d.itertuples()],
        }
    (OUT / "forecasts.json").write_text(json.dumps(payload, indent=1))
    print(f"\nWrote forecasts for {fc.country.nunique()} countries, "
          f"{LAST_YEAR + 1}-{LAST_YEAR + max(HORIZONS)}, to {OUT}")
    print(fc[fc.country.isin(["China", "United States", "Germany", "Kenya"])]
          .pivot(index="country", columns="year", values="co2_pred_mt").round(1).to_string())


if __name__ == "__main__":
    main()
