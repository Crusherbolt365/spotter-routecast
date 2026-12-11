import { useEffect, useRef, useState } from "react";
import maplibregl, { GeoJSONSource, type Map as MapType } from "maplibre-gl";
import { LocateFixed, Layers, Truck } from "lucide-react";
import type { FeatureCollection, Feature, Geometry } from "geojson";
import { COLORS, localTime, type Plan, type Checkpoint } from "./types";
import "maplibre-gl/dist/maplibre-gl.css";

interface Props {
  plan: Plan | null;
  selected: string;
  hour: number;
  heat: boolean;
  onSelect: (id: string) => void;
}
const fc = (features: Feature[]): FeatureCollection => ({
  type: "FeatureCollection",
  features,
});
const feature = (
  geometry: Geometry,
  properties: Record<string, unknown>,
  id?: string | number,
): Feature => ({ type: "Feature", geometry, properties, id });
const riskColor: maplibregl.ExpressionSpecification = [
  "match",
  ["coalesce", ["feature-state", "risk"], -1],
  -1,
  COLORS[0],
  0,
  COLORS[1],
  1,
  COLORS[2],
  2,
  COLORS[3],
  3,
  COLORS[4],
  COLORS[5],
];

export default function TripMap({
  plan,
  selected,
  hour,
  heat,
  onSelect,
}: Props) {
  const container = useRef<HTMLDivElement>(null),
    map = useRef<MapType | null>(null),
    popup = useRef<maplibregl.Popup | null>(null);
  const latest = useRef({ plan, selected, hour, onSelect });
  latest.current = { plan, selected, hour, onSelect };
  const [ready, setReady] = useState(false),
    [mapError, setMapError] = useState("");
  useEffect(() => {
    if (!container.current) return;
    setReady(false);
    let m: MapType;
    try {
      m = new maplibregl.Map({
        container: container.current,
        style: "https://tiles.openfreemap.org/styles/positron",
        center: [-96.4, 39.6],
        zoom: 3.5,
        attributionControl: { compact: true },
      });
    } catch {
      setMapError(
        "WebGL is unavailable. Route summaries and checkpoint details remain available below.",
      );
      return;
    }
    map.current = m;
    m.addControl(
      new maplibregl.NavigationControl({ showCompass: false }),
      "top-right",
    );
    m.on("error", (e) => {
      if (e.error?.message?.includes("style"))
        setMapError(
          "The base map could not load. Check your connection. Route details remain available.",
        );
    });
    m.on("load", () => {
      for (const name of [
        "corridor",
        "routes",
        "segments",
        "checkpoints",
        "endpoints",
        "truck",
      ])
        m.addSource(name, { type: "geojson", data: fc([]) });
      m.addLayer({
        id: "corridor-glow",
        type: "circle",
        source: "corridor",
        paint: {
          "circle-color": riskColor,
          "circle-radius": [
            "interpolate",
            ["linear"],
            ["zoom"],
            3,
            15,
            7,
            40,
            11,
            75,
          ],
          "circle-blur": 0.85,
          "circle-opacity": 0.28,
        },
      });
      m.addLayer({
        id: "corridor-core",
        type: "circle",
        source: "corridor",
        paint: {
          "circle-color": riskColor,
          "circle-radius": 4,
          "circle-opacity": 0.32,
        },
      });
      m.addLayer({
        id: "route-casing",
        type: "line",
        source: "routes",
        paint: {
          "line-color": "#ffffff",
          "line-width": [
            "case",
            ["boolean", ["feature-state", "selected"], false],
            10,
            7,
          ],
          "line-opacity": 0.95,
        },
        layout: { "line-join": "round", "line-cap": "round" },
      });
      m.addLayer({
        id: "route-lines",
        type: "line",
        source: "routes",
        paint: {
          "line-color": "#7c8d9c",
          "line-width": 4,
          "line-opacity": 0.7,
        },
        layout: { "line-join": "round", "line-cap": "round" },
      });
      m.addLayer({
        id: "risk-segments",
        type: "line",
        source: "segments",
        paint: {
          "line-color": riskColor,
          "line-width": [
            "case",
            ["boolean", ["feature-state", "selected"], false],
            5.5,
            3,
          ],
          "line-opacity": [
            "case",
            ["boolean", ["feature-state", "selected"], false],
            1,
            0.45,
          ],
        },
        layout: { "line-join": "round", "line-cap": "round" },
      });
      m.addLayer({
        id: "route-hit",
        type: "line",
        source: "routes",
        paint: { "line-color": "#000000", "line-opacity": 0, "line-width": 20 },
      });
      m.addLayer({
        id: "checkpoint-dots",
        type: "circle",
        source: "checkpoints",
        paint: {
          "circle-radius": [
            "case",
            ["boolean", ["feature-state", "selected"], false],
            4.5,
            2.5,
          ],
          "circle-color": ["get", "color"],
          "circle-stroke-width": 1.5,
          "circle-stroke-color": "#ffffff",
        },
      });
      m.addLayer({
        id: "checkpoint-hit",
        type: "circle",
        source: "checkpoints",
        paint: { "circle-radius": 11, "circle-opacity": 0 },
      });
      m.addLayer({
        id: "endpoint-dots",
        type: "circle",
        source: "endpoints",
        paint: {
          "circle-radius": 9,
          "circle-color": "#14333e",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 3,
        },
      });
      m.addLayer({
        id: "endpoint-labels",
        type: "symbol",
        source: "endpoints",
        layout: {
          "text-field": ["get", "label"],
          "text-font": ["Noto Sans Regular"],
          "text-size": 14,
          "text-offset": [0, -1.5],
          "text-anchor": "bottom",
        },
        paint: {
          "text-color": "#18333b",
          "text-halo-color": "white",
          "text-halo-width": 2,
        },
      });
      m.addLayer({
        id: "truck-halo",
        type: "circle",
        source: "truck",
        paint: {
          "circle-radius": 13,
          "circle-color": "#102c35",
          "circle-stroke-color": "#c1f274",
          "circle-stroke-width": 4,
        },
      });
      m.addLayer({
        id: "truck-symbol",
        type: "symbol",
        source: "truck",
        layout: {
          "text-field": "T",
          "text-size": 12,
          "text-font": ["Noto Sans Regular"],
          "text-allow-overlap": true,
        },
        paint: { "text-color": "#ffffff" },
      });
      m.on("click", "route-hit", (e) => {
        const id = e.features?.[0]?.properties?.route as string | undefined;
        if (id) latest.current.onSelect(id);
      });
      m.on("click", "checkpoint-hit", (e) => {
        const props = e.features?.[0]?.properties;
        if (!props) return;
        const route = latest.current.plan?.routes.find(
            (r) => r.id === props.route,
          ),
          c = route?.checkpoints.find((c) => c.index === props.index);
        if (!c) return;
        popup.current?.remove();
        const el = document.createElement("div");
        el.className = "checkpoint-popup";
        const heading = document.createElement("strong");
        heading.textContent = `Mile ${Math.round(c.mile)} · ${c.risk.label}`;
        el.append(heading);
        const lines = [
          localTime(c.eta_utc),
          c.weather
            ? `Wind ${c.weather.wind_mph.toFixed(1)} mph · gust ${c.weather.gust_mph.toFixed(1)} mph`
            : "Weather unavailable",
          c.weather
            ? `Rain ${c.weather.rain_in_hr.toFixed(2)} in/hr · Snow ${c.weather.snow_in_hr.toFixed(2)} in/hr`
            : "",
          `Risk at arrival · ${c.risk.driver}`,
        ];
        for (const text of lines) {
          const line = document.createElement("p");
          line.textContent = text;
          el.append(line);
        }
        popup.current = new maplibregl.Popup({ offset: 12, maxWidth: "290px" })
          .setLngLat([c.lon, c.lat])
          .setDOMContent(el)
          .addTo(m);
      });
      for (const layer of ["route-hit", "checkpoint-hit"]) {
        m.on("mouseenter", layer, () => {
          m.getCanvas().style.cursor = "pointer";
        });
        m.on("mouseleave", layer, () => {
          m.getCanvas().style.cursor = "";
        });
      }
      setReady(true);
    });
    const observer = new ResizeObserver(() => {
      m.resize();
      if (m.getSource("routes") && latest.current.plan)
        fitPlan(m, latest.current.plan, 0);
    });
    observer.observe(container.current);
    return () => {
      observer.disconnect();
      popup.current?.remove();
      m.remove();
      map.current = null;
    };
  }, []);
  useEffect(() => {
    const m = map.current;
    if (!m || !ready || !plan || !m.getSource("routes")) return;
    const source = (name: string, data: FeatureCollection) =>
      (m.getSource(name) as GeoJSONSource).setData(data);
    source(
      "routes",
      fc(plan.routes.map((r) => feature(r.geometry, { route: r.id }, r.id))),
    );
    source(
      "segments",
      fc(
        plan.routes.flatMap((r) =>
          r.checkpoints
            .filter((c) => c.owned_miles > 0)
            .map((c) =>
              feature(
                { type: "LineString", coordinates: c.segment },
                { route: r.id },
                `${r.id}-${c.index}`,
              ),
            ),
        ),
      ),
    );
    source(
      "checkpoints",
      fc(
        plan.routes.flatMap((r) =>
          r.checkpoints.map((c) =>
            feature(
              { type: "Point", coordinates: [c.lon, c.lat] },
              { route: r.id, index: c.index, color: COLORS[c.risk.level + 1] },
              `${r.id}-${c.index}`,
            ),
          ),
        ),
      ),
    );
    source(
      "corridor",
      fc(
        plan.corridor.cells.map((c, i) =>
          feature({ type: "Point", coordinates: [c.lon, c.lat] }, {}, i),
        ),
      ),
    );
    source(
      "endpoints",
      fc(
        [plan.origin, plan.destination].map((c) =>
          feature(
            { type: "Point", coordinates: [c.lon, c.lat] },
            { label: c.label.split(",")[0] },
          ),
        ),
      ),
    );
    fitPlan(m, plan, 600);
  }, [plan, ready]);
  useEffect(() => {
    const m = map.current;
    if (!m || !ready || !plan || !m.getSource("segments")) return;
    const frame = requestAnimationFrame(() => {
      for (const r of plan.routes) {
        m.setFeatureState(
          { source: "routes", id: r.id },
          { selected: r.id === selected },
        );
        for (const c of r.checkpoints) {
          const state = {
            risk: c.hourly_risk[hour],
            selected: r.id === selected,
          };
          if (c.owned_miles > 0)
            m.setFeatureState(
              { source: "segments", id: `${r.id}-${c.index}` },
              state,
            );
          m.setFeatureState(
            { source: "checkpoints", id: `${r.id}-${c.index}` },
            { selected: r.id === selected },
          );
        }
      }
      plan.corridor.cells.forEach((c, i) =>
        m.setFeatureState(
          { source: "corridor", id: i },
          { risk: c.risk[hour] },
        ),
      );
      const r = plan.routes.find((r) => r.id === selected);
      if (!r) return;
      const cp = r.checkpoints,
        secs = hour * 3600;
      let a: Checkpoint = cp[0],
        b: Checkpoint = cp[cp.length - 1];
      for (let i = 0; i < cp.length - 1; i++)
        if (secs >= cp[i].elapsed_s && secs < cp[i + 1].elapsed_s) {
          a = cp[i];
          b = cp[i + 1];
          break;
        }
      const fraction = Math.max(
        0,
        Math.min(
          1,
          (secs - a.elapsed_s) / Math.max(1, b.elapsed_s - a.elapsed_s),
        ),
      );
      const p =
        secs >= r.duration_s
          ? [cp[cp.length - 1].lon, cp[cp.length - 1].lat]
          : interpolatePath(a.segment, fraction);
      (m.getSource("truck") as GeoJSONSource).setData(
        fc([feature({ type: "Point", coordinates: p }, {})]),
      );
    });
    return () => cancelAnimationFrame(frame);
  }, [plan, selected, hour, ready]);
  useEffect(() => {
    if (!map.current || !ready) return;
    for (const layer of ["corridor-glow", "corridor-core"])
      map.current.setLayoutProperty(
        layer,
        "visibility",
        heat ? "visible" : "none",
      );
  }, [heat, ready]);
  return (
    <div className="map-area">
      <div
        ref={container}
        className="map-canvas"
        role="region"
        aria-label="Map showing route options, arrival checkpoints and forecast corridor"
      />
      {mapError && (
        <div className="map-error" role="alert">
          {mapError}
        </div>
      )}
      <div className="map-tools">
        <span>
          <Layers size={15} /> Weather corridor
        </span>
        <button
          title="Fit all routes"
          aria-label="Fit all routes"
          onClick={() => {
            if (!plan || !map.current) return;
            fitPlan(map.current, plan, 500);
          }}
        >
          <LocateFixed size={18} />
        </button>
      </div>
      <div className="truck-key">
        <Truck size={14} /> Position at forecast hour
      </div>
    </div>
  );
}

function fitPlan(map: MapType, plan: Plan, animationMs: number) {
  const bounds = new maplibregl.LngLatBounds();
  for (const route of plan.routes)
    for (const p of route.geometry.coordinates)
      bounds.extend(p as [number, number]);
  const width = map.getCanvas().clientWidth;
  const height = map.getCanvas().clientHeight;
  if (width < 100 || height < 120) return;
  const phone = width < 600;
  const padding = phone
    ? { top: 165, bottom: 420, left: 25, right: 40 }
    : { top: 190, bottom: 355, left: 65, right: 65 };
  // Resize can briefly expose an intermediate canvas size. Always leave a
  // positive plotting area. fitBounds accounts for padding in its camera result.
  const verticalScale = Math.min(
    1,
    (height - 100) / (padding.top + padding.bottom),
  );
  const horizontalScale = Math.min(
    1,
    (width - 80) / (padding.left + padding.right),
  );
  map.fitBounds(bounds, {
    padding: {
      top: padding.top * verticalScale,
      bottom: padding.bottom * verticalScale,
      left: padding.left * horizontalScale,
      right: padding.right * horizontalScale,
    },
    duration: animationMs,
    maxZoom: 10,
    essential: false,
  });
}

function interpolatePath(points: number[][], fraction: number): number[] {
  const lengths = points
    .slice(1)
    .map((p, i) =>
      Math.hypot(
        (p[0] - points[i][0]) * Math.cos((p[1] * Math.PI) / 180),
        p[1] - points[i][1],
      ),
    );
  let remaining = lengths.reduce((a, b) => a + b, 0) * fraction;
  for (let i = 0; i < lengths.length; i++) {
    if (remaining <= lengths[i]) {
      const f = remaining / Math.max(1e-12, lengths[i]);
      return [
        points[i][0] + f * (points[i + 1][0] - points[i][0]),
        points[i][1] + f * (points[i + 1][1] - points[i][1]),
      ];
    }
    remaining -= lengths[i];
  }
  return points[points.length - 1];
}
