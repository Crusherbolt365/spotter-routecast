import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  Route as RouteIcon,
  ShieldCheck,
  Wind,
  CloudRain,
  Clock3,
  MapPin,
  Weight,
  CalendarDays,
  Play,
  Pause,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  Info,
  AlertTriangle,
  Check,
  SlidersHorizontal,
  ArrowDownUp,
  CloudSun,
  Navigation,
} from "lucide-react";
import TripMap from "./TripMap";
import {
  COLORS,
  RISK_NAMES,
  duration,
  localTime,
  type Plan,
  type Route,
} from "./types";

const API = import.meta.env.VITE_API_URL || "";
function initialDeparture() {
  const d = new Date(Date.now() + 2 * 3600000);
  d.setMinutes(0, 0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
}

function apiError(body: unknown): string {
  if (!body || typeof body !== "object")
    return "The trip could not be planned. Please try again.";
  const fields = body as Record<string, unknown>;
  if (typeof fields.detail === "string") return fields.detail;
  const labels: Record<string, string> = {
    origin: "Origin",
    destination: "Destination",
    departure: "Departure",
    load_lb: "Load weight",
    spacing_mi: "Checkpoint spacing",
  };
  return (
    Object.entries(fields)
      .map(([field, value]) => {
        const message = Array.isArray(value) ? value.join(" ") : String(value);
        return labels[field] ? `${labels[field]}: ${message}` : message;
      })
      .join(" ") || "The trip could not be planned. Please try again."
  );
}

export default function App() {
  const [origin, setOrigin] = useState("Chicago, IL"),
    [destination, setDestination] = useState("Denver, CO"),
    [departure, setDeparture] = useState(initialDeparture),
    [load, setLoad] = useState(42000),
    [spacing, setSpacing] = useState(25);
  const [plan, setPlan] = useState<Plan | null>(null),
    [selected, setSelected] = useState(""),
    [hour, setHour] = useState(0),
    [playing, setPlaying] = useState(false),
    [heat, setHeat] = useState(true),
    [loading, setLoading] = useState(false),
    [error, setError] = useState(""),
    [collapsed, setCollapsed] = useState(false),
    [details, setDetails] = useState(false),
    [plannedInput, setPlannedInput] = useState("");
  const controller = useRef<AbortController | null>(null),
    booted = useRef(false);
  const route = plan?.routes.find((r) => r.id === selected);
  async function requestPlan(demo = false) {
    controller.current?.abort();
    const abort = new AbortController();
    controller.current = abort;
    setLoading(true);
    setError("");
    setPlaying(false);
    try {
      const response = await fetch(`${API}/api/${demo ? "demo" : "plan"}`, {
        method: "POST",
        signal: abort.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          origin,
          destination,
          departure: new Date(departure).toISOString(),
          load_lb: load,
          spacing_mi: spacing,
        }),
      });
      const body: unknown = await response.json().catch(() => ({
        detail:
          "The server did not return a complete response. Please try again.",
      }));
      if (!response.ok) throw new Error(apiError(body));
      if (
        !body ||
        typeof body !== "object" ||
        !("routes" in body) ||
        !Array.isArray(body.routes) ||
        body.routes.length === 0
      )
        throw new Error("No route data was returned. Please try again.");
      const result = body as Plan;
      setPlan(result);
      setSelected(result.recommended_route_id || result.routes[0].id);
      setHour(0);
      setDetails(false);
      setPlannedInput(
        JSON.stringify([origin, destination, departure, load, spacing]),
      );
    } catch (e) {
      if (!abort.signal.aborted)
        setError(
          e instanceof Error
            ? e.message
            : "Could not plan the trip. Try again.",
        );
    } finally {
      if (!abort.signal.aborted) setLoading(false);
    }
  }
  useEffect(() => {
    if (!booted.current) {
      booted.current = true;
      void requestPlan(true);
    }
  }, []); // Explicitly labelled, repeatable sample; never a live fallback.
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(
      () =>
        setHour((h) => {
          if (h >= 48) {
            setPlaying(false);
            return 48;
          }
          return h + 1;
        }),
      750,
    );
    return () => clearInterval(timer);
  }, [playing]);
  function submit(e: FormEvent) {
    e.preventDefault();
    void requestPlan();
  }
  const dirty =
    !!plan &&
    plannedInput !==
      JSON.stringify([origin, destination, departure, load, spacing]);
  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="Routecast home">
          <span className="brand-mark">
            <RouteIcon size={23} />
          </span>
          routecast<span className="brand-tag">DRIVER INTELLIGENCE</span>
        </a>
        <div className="header-right">
          <span className="workspace-label">
            <CloudSun size={17} />
            Weather-aware routing
          </span>
          <span className="assessment-pill">Trip planner</span>
        </div>
      </header>
      <main className="workspace">
        <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
          <div className="panel-heading">
            <div>
              <span className="eyebrow">PLAN WITH CONFIDENCE</span>
              <h1>A clearer road ahead.</h1>
              <p>Better routes start with the forecast.</p>
            </div>
            <button
              className="mobile-toggle"
              aria-label={
                collapsed ? "Expand trip panel" : "Collapse trip panel"
              }
              onClick={() => setCollapsed(!collapsed)}
            >
              {collapsed ? <ChevronDown /> : <ChevronUp />}
            </button>
          </div>
          <div className="panel-body">
            <form onSubmit={submit}>
              <div className="location-pair">
                <label>
                  <span>
                    <MapPin size={14} /> Origin
                  </span>
                  <input
                    required
                    minLength={2}
                    maxLength={180}
                    value={origin}
                    onChange={(e) => setOrigin(e.target.value)}
                    placeholder="City, state or lat,lon"
                  />
                </label>
                <button
                  className="swap"
                  type="button"
                  aria-label="Swap origin and destination"
                  onClick={() => {
                    setOrigin(destination);
                    setDestination(origin);
                  }}
                >
                  <ArrowDownUp size={16} />
                </button>
                <label>
                  <span>
                    <Navigation size={14} /> Destination
                  </span>
                  <input
                    required
                    minLength={2}
                    maxLength={180}
                    value={destination}
                    onChange={(e) => setDestination(e.target.value)}
                    placeholder="City, state or lat,lon"
                  />
                </label>
              </div>
              <label className="field">
                <span>
                  <CalendarDays size={14} /> Departure{" "}
                  <small>your local time</small>
                </span>
                <input
                  required
                  type="datetime-local"
                  value={departure}
                  onChange={(e) => setDeparture(e.target.value)}
                />
              </label>
              <label className="field">
                <span>
                  <Weight size={14} /> Load weight
                </span>
                <div className="unit-input">
                  <input
                    required
                    type="number"
                    min={0}
                    max={100000}
                    step={1}
                    value={load}
                    onChange={(e) => setLoad(Number(e.target.value))}
                  />
                  <span>lb</span>
                </div>
              </label>
              <fieldset className="spacing">
                <legend>
                  <SlidersHorizontal size={14} /> Weather checkpoints
                </legend>
                <div className="segments">
                  {[10, 25, 50].map((n) => (
                    <button
                      type="button"
                      key={n}
                      aria-pressed={n === spacing}
                      className={n === spacing ? "active" : ""}
                      onClick={() => setSpacing(n)}
                    >
                      {n} miles
                    </button>
                  ))}
                </div>
              </fieldset>
              <button
                className="primary plan-button"
                disabled={loading}
                type="submit"
              >
                {loading ? (
                  <RefreshCw size={17} className="spin" />
                ) : (
                  <RouteIcon size={17} />
                )}{" "}
                {loading ? "Checking the road…" : "Plan live routes"}
              </button>
              <button
                className="demo-button"
                disabled={loading}
                type="button"
                onClick={() => void requestPlan(true)}
              >
                Explore illustrative demo
              </button>
            </form>
            {error && (
              <div className="error-box" role="alert">
                <AlertTriangle size={17} />
                <div>{error}</div>
              </div>
            )}
            {loading && (
              <p className="loading-note" role="status">
                Finding alternatives and checking weather at arrival. The server
                may need a moment to wake up.
              </p>
            )}
            {plan && (
              <section className="route-options" aria-label="Route comparison">
                <div className="section-title">
                  <h2>Your route options</h2>
                  <span>{plan.routes_found} found</span>
                </div>
                <p className="subtle">
                  {plan.mode === "demo"
                    ? "Chicago to Denver · illustrative demo"
                    : `${plan.origin.label.split(",")[0]} to ${plan.destination.label.split(",")[0]}`}
                </p>
                {plan.routes.map((r) => (
                  <RouteCard
                    key={r.id}
                    route={r}
                    recommended={r.id === plan.recommended_route_id}
                    active={r.id === selected}
                    onClick={() => {
                      setSelected(r.id);
                      setDetails(false);
                    }}
                  />
                ))}
              </section>
            )}
            <div className="panel-foot">
              <Info size={14} />
              <p>
                Standard road routing. Load changes weather risk; truck
                clearance and road restrictions are not included.
              </p>
            </div>
          </div>
        </aside>
        <section className="map-workspace" aria-label="Trip overview">
          <TripMap
            plan={plan}
            selected={selected}
            hour={hour}
            heat={heat}
            onSelect={setSelected}
          />
          <div className="map-top">
            <div className="trip-chip">
              <span
                className={`data-tag ${plan?.mode === "live" ? "live" : ""}`}
              >
                {plan?.mode === "live" ? "LIVE FORECAST" : "ILLUSTRATIVE DEMO"}
              </span>
              <span>
                {plan
                  ? `${plan.origin.label.split(",")[0]} / ${plan.destination.label.split(",")[0]}`
                  : "Your next trip"}
              </span>
            </div>
            <button
              className={`heat-toggle ${heat ? "on" : ""}`}
              aria-label="Toggle weather layer"
              aria-pressed={heat}
              onClick={() => setHeat(!heat)}
            >
              <CloudRain size={16} />
              <span>Weather layer</span>
              <span className="toggle-track" />
            </button>
          </div>
          {plan && (
            <div
              className={`recommendation ${!plan.recommended_route_id ? "caution" : ""}`}
            >
              <span className="recommendation-icon">
                {plan.recommended_route_id ? (
                  <ShieldCheck size={21} />
                ) : (
                  <AlertTriangle size={21} />
                )}
              </span>
              <div>
                <strong>
                  {plan.recommended_route_id
                    ? `${plan.routes.find((r) => r.id === plan.recommended_route_id)?.name} is the best weather option`
                    : "Reassess before departure"}
                </strong>
                <p>{plan.recommendation_reason}</p>
              </div>
            </div>
          )}
          {route && (
            <div className="selected-summary">
              <div>
                <span
                  className="eyebrow"
                  style={
                    route.summary.blocked ? { color: COLORS[5] } : undefined
                  }
                >
                  SELECTED · {route.name.toUpperCase()}
                  {route.summary.blocked
                    ? " · NO TRAVEL"
                    : route.summary.incomplete
                      ? " · INCOMPLETE FORECAST"
                      : ""}
                </span>
                <strong>
                  {duration(route.duration_s)}{" "}
                  <span>
                    / {Math.round(route.distance_mi).toLocaleString()} mi
                  </span>
                </strong>
              </div>
              <div className="arrival">
                <span>Estimated arrival</span>
                <strong>{localTime(route.eta_arrival_utc)}</strong>
              </div>
              <button
                className="detail-button"
                aria-expanded={details}
                onClick={() => setDetails(!details)}
              >
                Checkpoints{" "}
                {details ? <ChevronDown size={16} /> : <ChevronUp size={16} />}
              </button>
            </div>
          )}
          {details && route && (
            <section
              className="checkpoint-drawer"
              aria-label="Accessible checkpoint weather table"
            >
              <div className="drawer-head">
                <h2>Weather at arrival</h2>
                <span>{route.checkpoints.length} checkpoints</span>
                <button
                  onClick={() => setDetails(false)}
                  aria-label="Close checkpoint table"
                >
                  Close
                </button>
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Mile</th>
                      <th>Local ETA</th>
                      <th>Wind / gust mph</th>
                      <th>Rain / snow in/hr</th>
                      <th>Risk / cause</th>
                    </tr>
                  </thead>
                  <tbody>
                    {route.checkpoints.map((c) => (
                      <tr key={c.index}>
                        <td>{Math.round(c.mile)}</td>
                        <td>{localTime(c.eta_utc)}</td>
                        <td>
                          {c.weather
                            ? `${c.weather.wind_mph.toFixed(1)} / ${c.weather.gust_mph.toFixed(1)}`
                            : "—"}
                        </td>
                        <td>
                          {c.weather
                            ? `${c.weather.rain_in_hr.toFixed(2)} / ${c.weather.snow_in_hr.toFixed(2)}`
                            : "—"}
                        </td>
                        <td>
                          <span style={{ color: COLORS[c.risk.level + 1] }}>
                            {c.risk.label}
                          </span>
                          <small>{c.risk.driver}</small>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          <div className="forecast-dock">
            <div className="forecast-heading">
              <div>
                <span className="eyebrow">EXPLORE THE FORECAST</span>
                <h2>
                  {plan
                    ? localTime(
                        new Date(
                          new Date(plan.departure_utc).getTime() +
                            hour * 3600000,
                        ).toISOString(),
                      )
                    : "48 hours of visibility"}{" "}
                  <span>+{hour}h</span>
                </h2>
              </div>
              <div className="planning-badge">
                <Clock3 size={14} /> Points = arrival risk
              </div>
            </div>
            <div className="slider-row">
              <button
                className="play-button"
                disabled={!plan}
                aria-label={playing ? "Pause forecast" : "Play forecast"}
                onClick={() => {
                  if (hour === 48) setHour(0);
                  setPlaying(!playing);
                }}
              >
                {playing ? <Pause size={17} /> : <Play size={17} />}
              </button>
              <div className="timeline">
                <input
                  aria-label="Forecast hour"
                  type="range"
                  min="0"
                  max="48"
                  step="1"
                  value={hour}
                  disabled={!plan}
                  onChange={(e) => {
                    setHour(Number(e.target.value));
                    setPlaying(false);
                  }}
                />
                <div className="ticks">
                  {[0, 12, 24, 36, 48].map((h) => (
                    <button
                      key={h}
                      onClick={() => {
                        setHour(h);
                        setPlaying(false);
                      }}
                      disabled={!plan}
                    >
                      {h === 0 ? "Departure" : `+${h}h`}
                    </button>
                  ))}
                </div>
              </div>
            </div>
            <div className="legend">
              {RISK_NAMES.map((n, i) => (
                <span key={n}>
                  <i style={{ background: COLORS[i] }} />
                  {n}
                </span>
              ))}
            </div>
            <p className="forecast-note">
              Corridor & lines: weather at the selected hour. Checkpoints &
              recommendations: weather at each arrival time.
            </p>
          </div>
        </section>
      </main>
      <footer className="statusbar">
        <span>
          {plan?.mode === "demo"
            ? "Demo uses simulated weather and simplified roads."
            : plan
              ? "Forecast snapshot saved at " + localTime(plan.generated_at_utc)
              : "Ready to plan."}
        </span>
        <span>
          {dirty && plan?.mode === "live"
            ? "Inputs changed · plan again to update results"
            : plan?.warnings
                .filter((w) => !w.startsWith("Illustrative"))
                .join(" ") ||
              "Forecasts inform a decision. Follow road closures and local advisories."}
        </span>
      </footer>
    </div>
  );
}

function RouteCard({
  route: r,
  recommended,
  active,
  onClick,
}: {
  route: Route;
  recommended: boolean;
  active: boolean;
  onClick: () => void;
}) {
  const s = r.summary,
    total = r.distance_mi;
  return (
    <button
      type="button"
      className={`route-card ${active ? "selected" : ""}`}
      aria-pressed={active}
      onClick={onClick}
    >
      <div className="card-top">
        <span className="route-name">
          <span className="radio-dot">{active && <span />}</span>
          {r.name}
        </span>
        {recommended ? (
          <span className="recommended-badge">
            <Check size={12} /> Recommended
          </span>
        ) : s.blocked ? (
          <span className="blocked-badge">No Travel</span>
        ) : s.incomplete ? (
          <span className="blocked-badge">Incomplete</span>
        ) : (
          <span className="alternate-badge">Alternative</span>
        )}
      </div>
      <div className="card-metrics">
        <strong>{duration(r.duration_s)}</strong>
        <span>
          {Math.round(total).toLocaleString()} mi
          {r.via_detour ? " · via detour" : ""}
        </span>
      </div>
      <div className="risk-strip">
        {[
          s.low_mi,
          s.moderate_mi,
          s.high_mi,
          s.severe_mi,
          s.no_travel_mi,
          s.no_forecast_mi,
        ].map((n, i) => (
          <i
            key={i}
            style={{
              width: `${(n / total) * 100}%`,
              background: COLORS[i === 5 ? 0 : i + 1],
            }}
          />
        ))}
      </div>
      <div className="risk-numbers">
        <span>
          <b>{s.no_travel_mi.toFixed(0)}</b> No Travel mi
        </span>
        <span>
          <b>{s.severe_mi.toFixed(0)}</b> Severe mi
        </span>
        <span>
          <b>{s.high_mi.toFixed(0)}</b> High mi
        </span>
      </div>
      <div className="card-bottom">
        <span>
          <Wind size={13} /> Avg risk{" "}
          {s.avg_risk === null ? "unavailable" : s.avg_risk.toFixed(2) + "/4"}
        </span>
        <span>{s.coverage_pct.toFixed(0)}% covered</span>
      </div>
    </button>
  );
}
