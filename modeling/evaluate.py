"""Baseline + Ridge + tree-model evaluation for next-year CO2 forecasting.

Each sample is (country, t): features from years t-4..t, target is
log(CO2_{t+1}) - log(CO2_t). Splits are by the last observed year t:
    train t <= 2020, validation t in 2021-2022, test t in 2023-2025.

Run from the project root:  python modeling/evaluate.py
Writes CSVs to modeling/results/.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "modeling" / "results"
WINDOW = 5
SEED = 0

# Renewables are omitted because coal+oil+gas+nuclear+renewables = 100%.
SHARES = ["coal_pct", "oil_pct", "gas_pct", "nuclear_pct"]
# Regions with 1-3 countries are merged so leave-one-region-out folds are meaningful.
REGION_MERGE = {"Oceania": "Other", "Eurasia": "Other", "North America": "Other"}


# ---------------------------------------------------------------- features
def build_table(path=ROOT / "data" / "raw_emissions.csv", horizon=1):
    """Feature table with target y = log(CO2_{t+h}) - log(CO2_t); rows without a target dropped."""
    X, df = build_features(path)
    g = df.groupby("country")
    X["y"] = g["log_co2"].shift(-horizon) - df["log_co2"]
    X["co2_next"] = g["co2_emissions_mt"].shift(-horizon)
    return X.dropna().reset_index(drop=True)


def build_features(path=ROOT / "data" / "raw_emissions.csv"):
    """Features for every (country, t) with a full 5-year window, plus the full source frame."""
    df = pd.read_csv(path).sort_values(["country", "year"]).reset_index(drop=True)
    df["region"] = df["region"].replace(REGION_MERGE)
    df["log_co2"] = np.log(df["co2_emissions_mt"])
    df["log_pop"] = np.log(df["population_millions"])
    g = df.groupby("country")
    df["growth"] = g["log_co2"].diff()

    X = df[["country", "region", "year", "co2_emissions_mt"]].copy()
    # Recent growth rates (g_lag0 = growth from t-1 to t, etc.)
    for k in range(WINDOW - 1):
        X[f"g_lag{k}"] = g["growth"].shift(k)
    X["g_avg4"] = (df["log_co2"] - g["log_co2"].shift(WINDOW - 1)) / (WINDOW - 1)
    # Long-run trend: mean of all growth observed up to t (no look-ahead).
    X["g_expanding"] = g["growth"].transform(lambda s: s.expanding().mean())
    X["log_co2"] = df["log_co2"]
    X["log_pop"] = df["log_pop"]
    X["pop_growth"] = (df["log_pop"] - g["log_pop"].shift(WINDOW - 1)) / (WINDOW - 1)
    for c in SHARES:
        X[c] = df[c]
        X[f"d_{c}"] = df[c] - g[c].shift(WINDOW - 1)
    X = pd.concat([X, pd.get_dummies(df["region"], prefix="reg", dtype=float)], axis=1)
    return X.dropna(), df  # X keeps df's index, so series computed on df align with X


META = ["country", "region", "year", "co2_emissions_mt", "y", "co2_next"]


def feature_cols(X):
    return [c for c in X.columns if c not in META]


# ---------------------------------------------------------------- models
def baselines():
    return {
        "naive": lambda d: np.zeros(len(d)),
        "momentum_3y": lambda d: d[["g_lag0", "g_lag1", "g_lag2"]].mean(axis=1).to_numpy(),
        "trend_longrun": lambda d: d["g_expanding"].to_numpy(),
    }


def model_grid():
    for a in [1, 10, 100, 300, 1000, 3000, 10000]:
        yield "ridge", {"alpha": a}, lambda a=a: make_pipeline(StandardScaler(), Ridge(alpha=a))
    for depth in [3, 5, 8]:
        for leaf in [10, 25]:
            yield "random_forest", {"max_depth": depth, "min_samples_leaf": leaf}, (
                lambda d=depth, l=leaf: RandomForestRegressor(
                    n_estimators=300, max_depth=d, min_samples_leaf=l,
                    max_features=0.5, random_state=SEED, n_jobs=1))
    for leaves in [4, 8]:
        for lr in [0.02, 0.05]:
            yield "lightgbm", {"num_leaves": leaves, "learning_rate": lr}, (
                lambda nl=leaves, lr=lr: LGBMRegressor(
                    n_estimators=300, num_leaves=nl, learning_rate=lr, max_depth=3,
                    min_child_samples=20, subsample=0.8, subsample_freq=1,
                    colsample_bytree=0.7, reg_lambda=1.0, random_state=SEED, verbose=-1))


# ---------------------------------------------------------------- metrics
def metrics(d, pred):
    pred_mt = d["co2_emissions_mt"].to_numpy() * np.exp(pred)
    true_mt = d["co2_next"].to_numpy()
    return {
        "mae_growth_pp": 100 * np.mean(np.abs(d["y"].to_numpy() - pred)),
        "mape_pct": 100 * np.mean(np.abs(pred_mt - true_mt) / true_mt),
        "mae_mt": np.mean(np.abs(pred_mt - true_mt)),
        "n": len(d),
    }


def fit_predict(make, train, test, cols):
    m = make()
    m.fit(train[cols], train["y"])
    return m.predict(test[cols]), m


# ---------------------------------------------------------------- main
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    X = build_table()
    cols = feature_cols(X)
    train = X[X.year <= 2020]
    val = X[X.year.between(2021, 2022)]
    test = X[X.year >= 2023]
    trainval = X[X.year <= 2022]
    print(f"rows: train={len(train)} val={len(val)} test={len(test)}  features={len(cols)}")

    # 1. Tune each model family on validation.
    val_rows, best = [], {}
    for name, params, make in model_grid():
        pred, _ = fit_predict(make, train, val, cols)
        m = metrics(val, pred)
        val_rows.append({"model": name, **params, **m})
        if name not in best or m["mae_growth_pp"] < best[name][1]:
            best[name] = (make, m["mae_growth_pp"], params)
    for name, fn in baselines().items():
        val_rows.append({"model": name, **metrics(val, fn(val))})
    val_df = pd.DataFrame(val_rows).sort_values("mae_growth_pp")
    val_df.to_csv(OUT / "validation_grid.csv", index=False)
    print("\nBest params on validation:")
    for name, (_, score, params) in best.items():
        print(f"  {name:14s} {params}  val MAE={score:.3f} pp")

    # 2. Refit best of each family on train+val, score on test.
    test_rows, test_preds = [], {}
    for name, fn in baselines().items():
        test_preds[name] = fn(test)
    for name, (make, _, _) in best.items():
        test_preds[name], _ = fit_predict(make, trainval, test, cols)
    for name, pred in test_preds.items():
        test_rows.append({"model": name, **metrics(test, pred)})
        for yr, d in test.groupby("year"):
            test_rows.append({"model": name, "target_year": yr + 1,
                              **metrics(d, pred[(test.year == yr).to_numpy()])})
    test_df = pd.DataFrame(test_rows)
    test_df.to_csv(OUT / "test_results.csv", index=False)
    overall = test_df[test_df.target_year.isna()].drop(columns="target_year")
    print("\nTest (targets 2024-2026), models refit on train+val:")
    print(overall.sort_values("mae_growth_pp").to_string(index=False, float_format="%.3f"))

    # 3. Shock years: rolling-origin backtest for target years 2020 and 2022.
    shock_rows = []
    for target_year in [2020, 2022]:
        t = target_year - 1
        tr, te = X[X.year < t], X[X.year == t]
        for name, fn in baselines().items():
            shock_rows.append({"target_year": target_year, "model": name, **metrics(te, fn(te))})
        for name, (make, _, _) in best.items():
            pred, _ = fit_predict(make, tr, te, cols)
            shock_rows.append({"target_year": target_year, "model": name, **metrics(te, pred)})
    shock_df = pd.DataFrame(shock_rows)
    shock_df.to_csv(OUT / "shock_years.csv", index=False)
    print("\nShock years (trained only on data before the shock), MAE growth pp:")
    print(shock_df.pivot(index="model", columns="target_year", values="mae_growth_pp")
          .to_string(float_format="%.3f"))

    # 4. Leave-one-region-out: hold out all countries in a region, test on its 2023+ rows.
    loro_rows = []
    for region in sorted(X.region.unique()):
        tr = trainval[trainval.region != region]
        te = test[test.region == region]
        for name, fn in baselines().items():
            loro_rows.append({"held_out": region, "model": name, **metrics(te, fn(te))})
        for name, (make, _, _) in best.items():
            pred, _ = fit_predict(make, tr, te, cols)
            loro_rows.append({"held_out": region, "model": name, **metrics(te, pred)})
    loro_df = pd.DataFrame(loro_rows)
    loro_df.to_csv(OUT / "leave_one_region_out.csv", index=False)
    print("\nLeave-one-region-out (test years), MAE growth pp:")
    print(loro_df.pivot(index="held_out", columns="model", values="mae_growth_pp")
          .to_string(float_format="%.3f"))

    # 5. Split-conformal 90% interval for the best learned model.
    top = min(best, key=lambda k: best[k][1])  # chosen on validation, not test
    pred_val, _ = fit_predict(best[top][0], train, val, cols)
    q = np.quantile(np.abs(val["y"] - pred_val), 0.9 * (1 + 1 / len(val)))
    pred_test = test_preds[top]
    covered = np.mean(np.abs(test["y"] - pred_test) <= q)
    print(f"\nConformal 90% interval for {top}: +/-{100 * q:.2f} pp growth "
          f"(~ +/-{100 * (np.exp(q) - 1):.1f}% of CO2); test coverage = {100 * covered:.1f}%")

    pd.DataFrame({
        "country": test.country, "year_t": test.year, "target_year": test.year + 1,
        "co2_t": test.co2_emissions_mt, "co2_actual": test.co2_next,
        "co2_pred": test.co2_emissions_mt * np.exp(pred_test),
        "co2_lo": test.co2_emissions_mt * np.exp(pred_test - q),
        "co2_hi": test.co2_emissions_mt * np.exp(pred_test + q),
    }).to_csv(OUT / f"test_predictions_{top}.csv", index=False)
    print(f"\nResults written to {OUT}")


if __name__ == "__main__":
    main()
