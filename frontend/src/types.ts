export interface Weather {
  wind_mph: number;
  gust_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
}
export interface Risk {
  level: number;
  label: string;
  driver: string;
}
export interface Checkpoint {
  index: number;
  mile: number;
  lon: number;
  lat: number;
  eta_utc: string;
  elapsed_s: number;
  owned_miles: number;
  segment: number[][];
  weather: Weather | null;
  risk: Risk;
  hourly_risk: number[];
}
export interface Route {
  id: string;
  name: string;
  rank: number;
  via_detour: boolean;
  geometry: GeoJSON.LineString;
  distance_mi: number;
  duration_s: number;
  eta_arrival_utc: string;
  checkpoints: Checkpoint[];
  summary: {
    no_travel_mi: number;
    severe_mi: number;
    high_mi: number;
    moderate_mi: number;
    low_mi: number;
    no_forecast_mi: number;
    avg_risk: number | null;
    coverage_pct: number;
    blocked: boolean;
    incomplete: boolean;
  };
}
export interface Plan {
  mode: "live" | "demo";
  origin: { label: string; lat: number; lon: number };
  destination: { label: string; lat: number; lon: number };
  departure_utc: string;
  load_lb: number;
  spacing_mi: number;
  routes_found: number;
  recommended_route_id: string | null;
  recommendation_reason: string;
  warnings: string[];
  generated_at_utc: string;
  elapsed_ms?: number;
  routes: Route[];
  corridor: {
    hours: number;
    start_utc: string;
    cells: { lon: number; lat: number; risk: number[] }[];
  };
}
export const RISK_NAMES = [
  "No forecast",
  "Low",
  "Moderate",
  "High",
  "Severe",
  "No Travel",
];
export const COLORS = [
  "#8c99a6",
  "#21856b",
  "#d5a322",
  "#ed863b",
  "#d34a4e",
  "#763c95",
];
export const color = (level: number) => COLORS[level + 1] || COLORS[0];
export function duration(s: number) {
  const m = Math.round(s / 60);
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}
export function localTime(iso: string) {
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZoneName: "short",
  });
}
