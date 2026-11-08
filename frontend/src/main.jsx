import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  AreaChart,
  Area,
  LineChart,
  Line,
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";
import {
  Leaf,
  Globe2,
  TrendingDown,
  BarChart3,
  Info,
  Wind,
  Sun,
  Factory,
} from "lucide-react";
import "./style.css";
const countries = [
  "United States",
  "China",
  "India",
  "Germany",
  "United Kingdom",
  "France",
  "Japan",
  "Brazil",
  "Canada",
  "Australia",
  "South Korea",
  "Mexico",
  "Indonesia",
  "Italy",
  "Spain",
  "Turkey",
  "Saudi Arabia",
  "South Africa",
  "Argentina",
  "Nigeria",
  "Egypt",
  "Pakistan",
  "Bangladesh",
  "Vietnam",
  "Thailand",
  "Malaysia",
  "Philippines",
  "Singapore",
  "New Zealand",
  "Norway",
  "Sweden",
  "Finland",
  "Denmark",
  "Netherlands",
  "Belgium",
  "Poland",
  "Ukraine",
  "Russia",
  "Kazakhstan",
  "United Arab Emirates",
  "Israel",
  "Chile",
  "Colombia",
  "Peru",
  "Kenya",
  "Ethiopia",
  "Morocco",
  "Algeria",
  "Portugal",
  "Greece",
];
const base = {
  "United States": 4850,
  China: 11500,
  India: 3100,
  Germany: 680,
  "United Kingdom": 330,
  France: 290,
  Japan: 1050,
  Brazil: 490,
  Canada: 560,
  Australia: 390,
};
function seed(s) {
  return [...s].reduce((a, c) => a + c.charCodeAt(0), 0);
}
function emissions(country, year) {
  const b = base[country] ?? 120 + (seed(country) % 750);
  const trend = ((seed(country) % 9) - 5) / 100;
  return Math.round(
    b *
      Math.pow(1 + trend, year - 2026) *
      (1 + 0.012 * Math.sin((year - 2018) * 1.2 + seed(country))),
  );
}
function App() {
  const [country, setCountry] = useState("United States");
  const [year, setYear] = useState(2027);
  const [other, setOther] = useState("China");
  const [tab, setTab] = useState("forecast");
  const series = useMemo(
    () =>
      Array.from({ length: 18 }, (_, i) => {
        const y = 2018 + i;
        return {
          year: y,
          Historical: y <= 2026 ? emissions(country, y) : null,
          "Illustrative forecast": y >= 2026 ? emissions(country, y) : null,
        };
      }),
    [country],
  );
  const comparison = useMemo(
    () =>
      [country, other]
        .filter((v, i, a) => a.indexOf(v) === i)
        .map((c) => ({
          country: c,
          2026: emissions(c, 2026),
          [year]: emissions(c, year),
        })),
    [country, other, year],
  );
  const current = emissions(country, 2026),
    future = emissions(country, year),
    change = (future / current - 1) * 100;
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
              Explore country-level CO₂ trends, compare energy-transition
              patterns, and preview how machine learning could support future
              emissions forecasts.
            </p>
            <button
              onClick={() =>
                document
                  .getElementById("dashboard")
                  .scrollIntoView({ behavior: "smooth" })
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
        <section id="dashboard" className="dashboard">
          <div className="section-head">
            <div>
              <span className="eyebrow">CLIMATE DATA EXPLORER</span>
              <h2>Emissions dashboard</h2>
              <p>Interactive demonstration using illustrative data.</p>
            </div>
            <div className="filters">
              <label>
                Country
                <select
                  value={country}
                  onChange={(e) => setCountry(e.target.value)}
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
            <span>2027</span>
            <input
              aria-label="Forecast year"
              type="range"
              min="2027"
              max="2035"
              value={year}
              onChange={(e) => setYear(+e.target.value)}
            />
            <span>2035</span>
          </div>
          <div className="stats">
            <article>
              <div className="stat-icon blue">
                <Globe2 />
              </div>
              <span>2026 baseline CO₂</span>
              <strong>
                {current.toLocaleString()} <small>Mt</small>
              </strong>
              <p>Illustrative historical baseline</p>
            </article>
            <article>
              <div className="stat-icon green">
                <BarChart3 />
              </div>
              <span>{year} projected CO₂</span>
              <strong>
                {future.toLocaleString()} <small>Mt</small>
              </strong>
              <p>Simulated forecast, not an ML result</p>
            </article>
            <article>
              <div className="stat-icon orange">
                <TrendingDown />
              </div>
              <span>Change vs. 2026</span>
              <strong>
                {change > 0 ? "+" : ""}
                {change.toFixed(1)}
                <small>%</small>
              </strong>
              <p>Illustrative scenario change</p>
            </article>
          </div>
          <div className="tabs">
            <button
              className={tab === "forecast" ? "active" : ""}
              onClick={() => setTab("forecast")}
            >
              Emissions forecast
            </button>
            <button
              className={tab === "compare" ? "active" : ""}
              onClick={() => setTab("compare")}
            >
              Compare countries
            </button>
            <button
              className={tab === "factors" ? "active" : ""}
              onClick={() => setTab("factors")}
            >
              Model inputs
            </button>
          </div>
          {tab === "forecast" && (
            <div className="panel">
              <h3>Historical & projected CO₂ emissions</h3>
              <p>
                Country: {country} · Million metric tons (Mt) · Projection to
                2035
              </p>
              <div className="chart">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={series}
                    margin={{ top: 12, right: 18, left: 0, bottom: 0 }}
                  >
                    <CartesianGrid strokeDasharray="3 5" stroke="#e5eaf4" />
                    <XAxis
                      dataKey="year"
                      tick={{ fill: "#65718d", fontSize: 12 }}
                    />
                    <YAxis
                      tick={{ fill: "#65718d", fontSize: 12 }}
                      width={62}
                    />
                    <Tooltip />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey="Historical"
                      stroke="#354e97"
                      strokeWidth={3}
                      dot={false}
                      connectNulls
                    />
                    <Line
                      type="monotone"
                      dataKey="Illustrative forecast"
                      stroke="#31a17b"
                      strokeWidth={3}
                      strokeDasharray="7 5"
                      dot={false}
                      connectNulls
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <div className="notice">
                <Info size={18} /> Figures are generated for UI demonstration
                only. Historical values are not verified observations; future
                values are not trained-model predictions.
              </div>
            </div>
          )}
          {tab === "compare" && (
            <div className="panel">
              <div className="panel-top">
                <div>
                  <h3>Compare country emissions</h3>
                  <p>Illustrative 2026 baseline versus {year} projection</p>
                </div>
                <label>
                  Compare with
                  <select
                    value={other}
                    onChange={(e) => setOther(e.target.value)}
                  >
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
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="2026" fill="#354e97" radius={[5, 5, 0, 0]} />
                    <Bar
                      dataKey={String(year)}
                      fill="#31a17b"
                      radius={[5, 5, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
          {tab === "factors" && (
            <div className="panel">
              <h3>Planned machine learning inputs</h3>
              <p>
                Five years of historical features will be used to predict the
                following year's emissions.
              </p>
              <div className="factor-grid">
                <div>
                  <Globe2 />
                  <strong>Population</strong>
                  <span>Population by country and year</span>
                </div>
                <div>
                  <Sun />
                  <strong>Temperature anomalies</strong>
                  <span>Climate conditions over time</span>
                </div>
                <div>
                  <Wind />
                  <strong>Energy mix</strong>
                  <span>Fossil fuel and renewable shares</span>
                </div>
                <div>
                  <Factory />
                  <strong>Climate events</strong>
                  <span>Historical climate-event indicators</span>
                </div>
              </div>
              <div className="pipeline">
                <span>2022–2026 input features</span>
                <b>→</b>
                <span>Python ML model (planned)</span>
                <b>→</b>
                <span>2027 CO₂ forecast</span>
              </div>
              <div className="notice">
                <Info size={18} /> Feature contributions cannot be calculated
                until the model is trained and evaluated.
              </div>
            </div>
          )}
        </section>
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
