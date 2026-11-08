# ClimateRisk AI

## How to Run

1. Install Node.js and Python.
2. Open the project folder in VS Code.
3. In a terminal, run:

```bash
cd frontend
npm install
npm run build
```

4. Open a second terminal from the main project folder and run:

```bash
cd backend
python -m pip install fastapi uvicorn
python -m uvicorn main:app --host 127.0.0.1 --port 3000
```

5. Open http://127.0.0.1:3000 in your browser.

## Machine Learning Modeling

Forecasts each country's CO2 emissions for 2027-2031 from `raw_emissions.csv`
(50 countries, 2000-2026). All code is in [`modeling/`](modeling/).

### How to run

From the main project folder:

```bash
python -m pip install -r modeling/requirements.txt
python modeling/evaluate.py        # one-year-ahead model comparison
python modeling/multi_horizon.py   # 2027-2031 forecasts -> modeling/results/forecasts.json
python modeling/make_figures.py    # figures below -> modeling/figures/
```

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
covered 85% of test values rather than 90%, so those years should be labeled exploratory.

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
- **The data appears simulated.** The 2020 drop is far smaller than the real one (US -4.5% vs about
  -11%), and full-year 2026 values exist already. Results should be treated as exploratory.
- **Correlation, not causation.** The model learns patterns; it does not show what drives emissions.
