# ClimateRisk AI

**Forecasting country-level CO₂ emissions** · CPE 595 Applied Machine Learning course project

ClimateRisk AI forecasts annual CO₂ emissions for 50 countries for 2027–2031, with a 90% prediction
interval, from 2000–2026 data on emissions, population and energy mix. An interactive web app lets
you explore each country's history and forecast, compare countries, and see how accurate the model
is at each forecast horizon.

![ClimateRisk AI dashboard](docs/app_screenshot.png)

## Results at a glance

| Forecast year | Years ahead | Average test error (MAPE) | 90% interval coverage on test |
|---|---|---|---|
| 2027 | 1 | 2.0% | 94% |
| 2028 | 2 | 2.8% | 94% |
| 2029 | 3 | 3.4% | 93% |
| 2030 | 4 | 4.7% | 85% (exploratory) |
| 2031 | 5 | 5.4% | 85% (exploratory) |

- The final model is a 50/50 blend of ridge regression and each country's long-run growth trend,
  with a separate model for each horizon. It was the most accurate on test at every horizon.
- Every learned model beats the simple baselines one year ahead, but only by about 10%.
- Forecasts stop at 2031 because uncertainty more than doubles beyond it.

Details are in [Machine learning modeling](#machine-learning-modeling) below.

## Repository layout

```
├── data/
│   ├── *.csv                  Source datasets from Kaggle (see Data)
│   └── raw_emissions.csv      Merged country-year table built by the notebook; used by the model
├── eda/
│   ├── data-preprocessing.ipynb   Cleans and merges the datasets, plus exploratory plots
│   └── figures/               Figures saved by the notebook
├── modeling/
│   ├── evaluate.py            One-year-ahead model comparison and robustness checks
│   ├── multi_horizon.py       Final 2027-2031 forecasts -> results/forecasts.json
│   ├── make_figures.py        Figures used in this README
│   ├── results/               Metrics tables and forecasts.json
│   └── figures/
├── backend/main.py            FastAPI server: serves the app and the forecast API
├── frontend/                  React dashboard (built into backend/dist)
└── docs/                      README images
```

## Data

The datasets in [`data/`](data/) come from the Kaggle dataset
[Global Climate and Energy Transition 2000–2026](https://www.kaggle.com/datasets/sergionefedov/global-climate-and-energy-transition-2000-2026).
As of December 2026 that page is no longer available.

| File | Contents | Used by the model |
|---|---|---|
| `co2_emissions_yearly.csv` | CO₂ emissions, population, per-capita and intensity figures; 50 countries, 2000–2026 | Yes |
| `energy_mix_yearly.csv` | Share of energy from coal, oil, gas, nuclear, hydro, solar, wind and other renewables | Yes |
| `temperature_anomaly_monthly.csv` | Monthly temperature anomalies for 8 world regions | No: the same value applies to every country in a year, so it can't explain differences between countries |
| `climate_events.csv` | 50 notable climate events and policies | No: 50 events over 27 years leave almost every country-year with none, and many are tagged with places that don't map to one country (e.g. "Atlantic", "Asia", "global") |
| `carbon_prices_daily.csv` | Daily carbon prices for 5 emissions-trading markets (EU, UK, China, California, RGGI) | No: most of the 50 countries are in none of these markets, and prices start in 2005 |

[`eda/data-preprocessing.ipynb`](eda/data-preprocessing.ipynb) merges the emissions, energy-mix
and yearly-averaged temperature data into [`data/raw_emissions.csv`](data/raw_emissions.csv) (one
row per country per year) and saves the exploratory figures in [`eda/figures/`](eda/figures/).
Temperature anomalies are kept in that table for reference, but the model does not use them.

**The data appears to be simulated.** For example, the 2020 COVID drop is far smaller than the real
one, and full-year 2026 values already exist. Treat all results as exploratory.

## How to run

Requires Python 3.11+ and Node.js 18+. Run all commands from the main project folder.

**1. Install the Python packages**

```bash
python -m pip install -r requirements.txt
```

This installs everything. To install only one part, use `backend/requirements.txt` (web app) or
`modeling/requirements.txt` (modeling scripts).

**2. Run the web app**

```bash
cd frontend
npm install
npm run build        # builds the React app into backend/dist
cd ../backend
python -m uvicorn main:app --host 127.0.0.1 --port 3000
```

Then open http://127.0.0.1:3000. The app reads its forecasts from `modeling/results/forecasts.json`,
which is committed, so you don't need to retrain first.

| Endpoint | Returns |
|---|---|
| `GET /api/forecasts` | History, 2027–2031 forecasts and intervals for every country, plus test metrics by horizon |
| `GET /model-status` | Whether forecasts are available, which model made them, and the years covered |
| `GET /health` | Liveness check |

**3. Re-run the modeling pipeline (optional)**

```bash
python modeling/evaluate.py        # one-year-ahead model comparison -> modeling/results/
python modeling/multi_horizon.py   # 2027-2031 forecasts -> modeling/results/forecasts.json
python modeling/make_figures.py    # figures -> modeling/figures/
```

The pipeline takes about 30 seconds and is deterministic: re-running it reproduces the committed
results (newer library versions can differ in the last floating-point digit). Restart the server
to pick up new forecasts.

**4. Re-run the preprocessing notebook (optional)**

Open `eda/data-preprocessing.ipynb` in Jupyter or VS Code and run all cells. It rewrites
`data/raw_emissions.csv` and `eda/figures/`.

## Machine learning modeling

The modeling forecasts each country's CO₂ emissions for 2027–2031 from `data/raw_emissions.csv`
(50 countries, 2000–2026). All code is in [`modeling/`](modeling/).

### Setup

- **Sample:** one country with a 5-year window of features (years t-4 to t), predicting a later year.
  That gives 22 one-year-ahead windows per country, 1,100 in total.
- **Target:** growth on a log scale, `log(CO2[t+h]) - log(CO2[t])`, converted back to Mt for the app.
  This lets one model serve both China (~12,000 Mt) and Kenya (~27 Mt).
- **Features:** recent growth rates, long-run average growth, log CO2, population and its growth,
  coal/oil/gas/nuclear shares and their 4-year change, and region. Renewables share is left out
  because the shares add to 100%. Temperature columns are left out because they are identical
  for every country in a given year.
- **Splits by year:** train on targets through 2021, validate on 2022-2023, test on 2024-2026.

### Model selection

**One year ahead.** Every learned model beats every baseline, but only by about 10%. The
differences between LightGBM, random forest and ridge (about 0.1 points over 150 test rows) are
within noise.

![One-year-ahead model comparison](modeling/figures/1_one_year_models.png)

**Multiple years ahead.** For the 2027+ forecasts, a separate model is trained for each horizon
(1-5 years ahead), each predicting directly from the 2026 window. This avoids having to guess future
population and energy mix, and avoids compounding errors. Ridge and the long-run trend each won
at some horizons, and validation and test disagreed on which, so the final model is a fixed
50/50 average of the two. It is the most accurate on test at every horizon and gives smooth
forecast lines.

![Error by forecast horizon](modeling/figures/2_error_by_horizon.png)

### Forecast horizon: 2035 planned, 2031 delivered

The app's slider was originally planned to run to 2035. Each extra year ahead removes one
training window per country (17 at 2027 down to 9 at 2035), and the 90% interval more than doubles
past 2031 (about ±10% at 2031 to ±16-26% for 2032-2035). Forecasts that far out are too uncertain
to be useful, so the forecasts stop at 2031. Even within 2027-2031, the 2030-2031 intervals
covered 85% of test values rather than 90%, so the app labels those years exploratory.

![Why the horizon stops at 2031](modeling/figures/3_horizon_cap.png)

![Example forecasts](modeling/figures/4_example_forecasts.png)

### Robustness checks

| Check | Result |
|---|---|
| COVID (2020), trained only on data before | LightGBM best (2.06 pts); naive worst (3.20) |
| Energy crisis (2022), trained only on data before | Long-run trend best (1.80); ridge 1.87 |
| Leave one region out | Learned models generalize to most regions, but with Europe held out the long-run trend wins (2.16 vs 2.71-3.11): models that haven't seen steady declines don't predict them |

Full tables are in `modeling/results/`.

### Assumptions and limitations

- **No future inputs are assumed.** Each horizon's model only uses data through 2026, so there are
  no projections of population or energy mix.
- **The long-run trend carries old growth forward.** It averages growth since 2001, so countries
  that grew fast in the 2000s (e.g. China, India) are projected to keep growing quickly (China about 3.4% a year through 2031).
- **The data appears simulated** (see [Data](#data)). Results should be treated as exploratory.
- **Correlation, not causation.** The model learns patterns; it does not show what drives emissions.
- **Regions are merged for modeling.** Regions with only 1-3 countries (e.g. North America, Oceania)
  are grouped as "Other" so the leave-one-region-out check is meaningful. The app shows each
  country's original region.
