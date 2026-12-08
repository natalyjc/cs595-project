import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  ErrorBar,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Factory,
  Globe2,
  Info,
  Leaf,
  MapPin,
  TrendingDown,
  TrendingUp,
  Users,
} from "lucide-react";
import "./style.css";

const NOMINAL_COVERAGE = 90;

function fmt(v) {
  if (v == null) return "–";
  return v.toLocaleString(undefined, { maximumFractionDigits: v < 100 ? 1 : 0 });
}

function useForecasts() {
  const [state, setState] = useState({ data: null, error: null });
  useEffect(() => {
    fetch("/api/forecasts")
      .then((r) => {
        if (!r.ok) throw new Error(`Server returned ${r.status}`);
        return r.json();
      })
      .then((data) => setState({ data, error: null }))
      .catch((error) => setState({ data: null, error }));
  }, []);
  return state;
}

function ForecastTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <div className="tooltip">
      <strong>{label}</strong>
      {row.Observed != null && <div>Observed: {fmt(row.Observed)} Mt</div>}
      {row.Forecast != null && label > row.lastObserved && (
        <>
          <div>Forecast: {fmt(row.Forecast)} Mt</div>
          <div className="muted">
            90% range: {fmt(row.band[0])} – {fmt(row.band[1])} Mt
          </div>
        </>
      )}
    </div>
  );
}

function App() {
  const { data, error } = useForecasts();

  if (error) {
    return (
      <Shell>
        <div className="panel state error">
          <AlertTriangle /> Could not load forecasts ({error.message}). Make
          sure the backend is running and that modeling/results/forecasts.json
          exists.
        </div>
      </Shell>
    );
  }
  if (!data) {
    return (
      <Shell>
        <div className="panel state">Loading forecasts…</div>
      </Shell>
    );
  }
  return (
    <Shell>
      <Dashboard data={data} />
    </Shell>
  );
}

function Dashboard({ data }) {
  const lastObserved = data.last_observed_year;
  const countries = useMemo(() => Object.keys(data.countries).sort(), [data]);
  const forecastYears = data.countries[countries[0]].forecast.map((f) => f.year);
  const firstYear = forecastYears[0];
  const lastYear = forecastYears[forecastYears.length - 1];
  const metricsByYear = Object.fromEntries(
    data.metrics.map((m) => [lastObserved + m.horizon, m]),
  );

  const [country, setCountry] = useState(
    countries.includes("United States") ? "United States" : countries[0],
  );
  const [other, setOther] = useState(
    countries.find((c) => c === "China" && c !== country) ??
      countries.find((c) => c !== country),
  );
  const [year, setYear] = useState(firstYear);
  const [tab, setTab] = useState("forecast");

  const info = data.countries[country];
  const observed = info.history[lastObserved];
  const forecastAt = (c, y) => data.countries[c].forecast.find((f) => f.year === y);
  const selected = forecastAt(country, year);
  const change = (selected.co2_mt / observed - 1) * 100;
  const yearMetrics = metricsByYear[year];
  const exploratory =
    yearMetrics && yearMetrics.test_coverage_pct < NOMINAL_COVERAGE;

  const series = useMemo(() => {
    const rows = Object.entries(info.history).map(([y, v]) => ({
      year: +y,
      Observed: v,
      lastObserved,
    }));
    // Anchor the forecast line and band at the last observed value so they connect.
    const anchor = rows.find((r) => r.year === lastObserved);
    anchor.Forecast = anchor.Observed;
    anchor.band = [anchor.Observed, anchor.Observed];
    for (const f of info.forecast) {
      rows.push({ year: f.year, Forecast: f.co2_mt, band: [f.lo, f.hi], lastObserved });
    }
    return rows;
  }, [info, lastObserved]);

  const comparison = useMemo(
    () =>
      [country, other].map((c) => {
        const f = forecastAt(c, year);
        return {
          country: c,
          [lastObserved]: data.countries[c].history[lastObserved],
          [year]: f.co2_mt,
          err: [f.co2_mt - f.lo, f.hi - f.co2_mt],
        };
      }),
    [country, other, year, data],
  );

  return (
    <section id="dashboard" className="dashboard">
      <div className="section-head">
        <div>
          <span className="eyebrow">CLIMATE DATA EXPLORER</span>
          <h2>Emissions dashboard</h2>
          <p>
            Observed {Object.keys(info.history)[0]}–{lastObserved} and model
            forecasts {firstYear}–{lastYear} for {countries.length} countries.
          </p>
        </div>
        <div className="filters">
          <label>
            Country
            <select
              value={country}
              onChange={(e) => {
                const c = e.target.value;
                setCountry(c);
                if (c === other) setOther(countries.find((x) => x !== c));
              }}
            >
              {countries.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label>
            Forecast year<strong className="year">{year}</strong>
          </label>
        </div>
      </div>
      <div className="slider">
        <span>{firstYear}</span>
        <input
          aria-label="Forecast year"
          type="range"
          min={firstYear}
          max={lastYear}
          value={year}
          onChange={(e) => setYear(+e.target.value)}
        />
        <span>{lastYear}</span>
      </div>
      {exploratory && (
        <div className="notice warn">
          <AlertTriangle size={18} /> {year} is {year - lastObserved} years
          ahead. At this horizon the 90% range contained only{" "}
          {yearMetrics.test_coverage_pct}% of test values, so treat this
          forecast as exploratory.
        </div>
      )}
      <div className="stats">
        <article>
          <div className="stat-icon blue">
            <Globe2 />
          </div>
          <span>{lastObserved} observed CO₂</span>
          <strong>
            {fmt(observed)} <small>Mt</small>
          </strong>
          <p>
            <MapPin size={12} /> {country} · {info.region}
          </p>
        </article>
        <article>
          <div className="stat-icon green">
            <BarChart3 />
          </div>
          <span>{year} forecast CO₂</span>
          <strong>
            {fmt(selected.co2_mt)} <small>Mt</small>
          </strong>
          <p>
            90% range {fmt(selected.lo)} – {fmt(selected.hi)} Mt
          </p>
        </article>
        <article>
          <div className="stat-icon orange">
            {change > 0 ? <TrendingUp /> : <TrendingDown />}
          </div>
          <span>Change vs. {lastObserved}</span>
          <strong>
            {change > 0 ? "+" : ""}
            {change.toFixed(1)}
            <small>%</small>
          </strong>
          <p>
            {yearMetrics
              ? `Average test error at this horizon: ${yearMetrics.test_mape_pct.toFixed(1)}%`
              : "Point forecast from the blended model"}
          </p>
        </article>
      </div>
      <div className="tabs">
        {[
          ["forecast", "Emissions forecast"],
          ["compare", "Compare countries"],
          ["model", "About the model"],
        ].map(([id, label]) => (
          <button
            key={id}
            className={tab === id ? "active" : ""}
            onClick={() => setTab(id)}
          >
            {label}
          </button>
        ))}
      </div>
      {tab === "forecast" && (
        <div className="panel">
          <h3>Observed & forecast CO₂ emissions</h3>
          <p>
            {country} · million metric tons (Mt) · shaded band is the{" "}
            {data.interval} interval
          </p>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart
                data={series}
                margin={{ top: 24, right: 18, left: 0, bottom: 0 }}
              >
                <CartesianGrid strokeDasharray="3 5" stroke="#e5eaf4" />
                <XAxis
                  dataKey="year"
                  type="number"
                  domain={["dataMin", "dataMax"]}
                  tickCount={8}
                  tick={{ fill: "#65718d", fontSize: 12 }}
                />
                <YAxis
                  tick={{ fill: "#65718d", fontSize: 12 }}
                  width={62}
                  domain={["auto", "auto"]}
                  tickFormatter={fmt}
                />
                <Tooltip content={<ForecastTooltip />} />
                <Legend />
                <ReferenceLine
                  x={year}
                  stroke="#cc8a37"
                  strokeDasharray="3 3"
                  label={{ value: String(year), position: "top", fill: "#cc8a37", fontSize: 11 }}
                />
                <Area
                  dataKey="band"
                  name="90% interval"
                  legendType="square"
                  stroke="none"
                  fill="#31a17b"
                  fillOpacity={0.18}
                  isAnimationActive={false}
                />
                <Line
                  dataKey="Observed"
                  stroke="#354e97"
                  strokeWidth={3}
                  dot={false}
                  isAnimationActive={false}
                />
                <Line
                  dataKey="Forecast"
                  stroke="#31a17b"
                  strokeWidth={3}
                  strokeDasharray="7 5"
                  dot={{ r: 3 }}
                  isAnimationActive={false}
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
          <div className="notice">
            <Info size={18} /> Forecasts extend recent and long-run growth
            trends using data through {lastObserved} only; they do not assume
            any future policy, population, or energy-mix changes.
          </div>
        </div>
      )}
      {tab === "compare" && (
        <div className="panel">
          <div className="panel-top">
            <div>
              <h3>Compare country emissions</h3>
              <p>
                {lastObserved} observed versus {year} forecast · error bars
                show the 90% interval
              </p>
            </div>
            <label>
              Compare with
              <select value={other} onChange={(e) => setOther(e.target.value)}>
                {countries
                  .filter((c) => c !== country)
                  .map((c) => (
                    <option key={c}>{c}</option>
                  ))}
              </select>
            </label>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={comparison}>
                <CartesianGrid strokeDasharray="3 5" stroke="#e5eaf4" />
                <XAxis dataKey="country" />
                <YAxis tickFormatter={fmt} width={62} />
                <Tooltip formatter={(v) => (Array.isArray(v) ? v : `${fmt(v)} Mt`)} />
                <Legend />
                <Bar
                  dataKey={String(lastObserved)}
                  name={`${lastObserved} observed`}
                  fill="#354e97"
                  radius={[5, 5, 0, 0]}
                />
                <Bar
                  dataKey={String(year)}
                  name={`${year} forecast`}
                  fill="#31a17b"
                  radius={[5, 5, 0, 0]}
                >
                  <ErrorBar dataKey="err" width={8} stroke="#1d6b50" />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="notice">
            <Info size={18} /> Emissions differ by orders of magnitude between
            countries; compare percentage change using the stats above when
            one bar dwarfs the other.
          </div>
        </div>
      )}
      {tab === "model" && (
        <div className="panel">
          <h3>How the forecasts are made</h3>
          <p>
            Each country's last five years of data predict growth in CO₂ on a
            log scale, which is converted back to Mt.
          </p>
          <div className="factor-grid">
            <div>
              <Activity />
              <strong>Emission trends</strong>
              <span>Recent growth rates, long-run average growth, log CO₂</span>
            </div>
            <div>
              <Users />
              <strong>Population</strong>
              <span>Population and its growth rate</span>
            </div>
            <div>
              <Factory />
              <strong>Energy mix</strong>
              <span>Coal, oil, gas and nuclear shares and their 4-year change</span>
            </div>
            <div>
              <Globe2 />
              <strong>Region</strong>
              <span>World region of each country</span>
            </div>
          </div>
          <div className="pipeline">
            <span>{lastObserved - 4}–{lastObserved} features</span>
            <b>→</b>
            <span>Ridge regression + long-run trend (50/50 blend, one model per horizon)</span>
            <b>→</b>
            <span>{firstYear}–{lastYear} forecast with 90% interval</span>
          </div>
          {data.metrics.length > 0 && (
            <table className="metrics">
              <thead>
                <tr>
                  <th>Forecast year</th>
                  <th>Years ahead</th>
                  <th>Test error (MAPE)</th>
                  <th>90% interval coverage</th>
                  <th>Training windows</th>
                </tr>
              </thead>
              <tbody>
                {data.metrics.map((m) => (
                  <tr key={m.horizon} className={lastObserved + m.horizon === year ? "current" : ""}>
                    <td>{lastObserved + m.horizon}</td>
                    <td>{m.horizon}</td>
                    <td>{m.test_mape_pct.toFixed(1)}%</td>
                    <td className={m.test_coverage_pct < NOMINAL_COVERAGE ? "low" : ""}>
                      {m.test_coverage_pct.toFixed(1)}%
                    </td>
                    <td>{m.n_train.toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="notice">
            <Info size={18} /> Temperature anomalies were left out because they
            are identical for every country in a given year, and renewables
            share because the energy shares add to 100%. The model finds
            correlations; it does not identify what causes emissions to change.
          </div>
        </div>
      )}
    </section>
  );
}

function Shell({ children }) {
  return (
    <div className="app">
      <header>
        <div className="brand">
          <span className="brand-icon">
            <Leaf size={24} />
          </span>
          <div>
            <strong>
              ClimateRisk <em>AI</em>
            </strong>
            <small>Forecasting Country-Level CO₂ Emissions</small>
          </div>
        </div>
      </header>
      <main>
        <section className="hero">
          <div>
            <span className="eyebrow">EXPLORE THE FUTURE OF OUR PLANET</span>
            <h1>
              Understand emissions.
              <br />
              <span>Plan a cleaner future.</span>
            </h1>
            <p>
              Explore country-level CO₂ trends, compare countries, and see
              machine-learning forecasts of emissions with their uncertainty.
            </p>
            <button
              onClick={() =>
                document
                  .getElementById("dashboard")
                  ?.scrollIntoView({ behavior: "smooth" })
              }
            >
              Explore dashboard ↓
            </button>
          </div>
          <div className="landscape" aria-hidden="true">
            <div className="cloud c1">☁</div>
            <div className="cloud c2">☁</div>
            <div className="sun">☀</div>
            <div className="hill h1"></div>
            <div className="hill h2"></div>
            <div className="city">▥ ▤ ▥ ▤</div>
            <div className="turbine t1">✳</div>
            <div className="turbine t2">✳</div>
            <div className="trees">♣ ♣ ♣ ♣</div>
          </div>
        </section>
        {children}
        <section className="about">
          <span className="eyebrow">ABOUT THE PROJECT</span>
          <h2>Climate intelligence for better decisions</h2>
          <p>
            ClimateRisk AI is an exploratory tool intended to help users
            understand emissions trends and support sustainability planning,
            energy-transition research, and cross-country comparisons. It is not
            designed for regulatory compliance or precise scientific
            reconstruction.
          </p>
        </section>
      </main>
      <footer>
        <span>🌱 ClimateRisk AI · CPE 595 Applied Machine Learning</span>
      </footer>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
