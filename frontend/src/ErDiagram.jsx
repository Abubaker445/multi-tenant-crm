import { useEffect, useState } from "react";

const TYPES = new Set(["uuid", "string", "bool", "bigint", "json", "datetime", "decimal"]);

const KEY_STYLES = {
  PK: { fill: "#fbeabf", text: "#5f4300", stroke: "#e5cb80" },
  FK: { fill: "#d8e8f8", text: "#164470", stroke: "#adcceb" },
  UK: { fill: "#cfeeda", text: "#14532d", stroke: "#9ed8b3" },
};

// Fixed grid placement for the five CRM entities to keep all 9 edges readable.
const LAYOUT = {
  TENANT: { x: 40, y: 110, width: 290, badgeX: 232 },
  USER: { x: 430, y: 110, width: 540, badgeX: 244 },
  AUDIT_LOG: { x: 1080, y: 110, width: 470, badgeX: 244 },
  CUSTOMER: { x: 150, y: 495, width: 470, badgeX: 244 },
  LEAD: { x: 840, y: 455, width: 560, badgeX: 244 },
};

const ROW_H = 30;
const HEADER_H = 38;
const PAD_BOTTOM = 10;
const CANVAS_W = 1590;
const CANVAS_H = 925;

function parseRows(cells) {
  const rows = [];
  let current = [];
  for (const cell of cells) {
    const label = cell.label ?? "";
    if (current.length >= 3 && TYPES.has(label)) {
      rows.push(current);
      current = [label];
    } else {
      current.push(label);
    }
  }
  if (current.length) rows.push(current);
  return rows.map((parts) => ({
    type: parts[0] || "",
    name: parts[1] || "",
    key: parts[2] || "",
    note: parts[3] || "",
  }));
}

export function parseErJson(data) {
  const cells = data?.pages?.[0]?.cells || [];
  const childrenByParent = new Map();
  for (const cell of cells) {
    if (!cell.parent || cell.parent === "1") continue;
    if (!childrenByParent.has(cell.parent)) childrenByParent.set(cell.parent, []);
    childrenByParent.get(cell.parent).push(cell);
  }

  const entities = [];
  const edges = [];

  for (let i = 0; i < cells.length; i += 1) {
    const cell = cells[i];
    if (cell.type === "node" && cell.parent === "1" && childrenByParent.has(cell.id)) {
      entities.push({
        id: cell.id,
        name: cell.label || cell.id,
        rows: parseRows(childrenByParent.get(cell.id)),
      });
    } else if (cell.type === "edge") {
      const next = cells[i + 1];
      const label =
        next && next.type === "node" && next.parent === "1" && next.label ? next.label : "";
      edges.push({
        id: cell.id,
        source: cell.source,
        target: cell.target,
        label,
      });
    }
  }

  return { entities, edges };
}

function entityBox(entity) {
  const pos = LAYOUT[entity.id] || { x: 40, y: 110, width: 360 };
  const height = HEADER_H + entity.rows.length * ROW_H + PAD_BOTTOM;
  return { ...pos, height };
}

function routeEdge(edge, boxes) {
  const key = `${edge.source}->${edge.target}:${edge.label}`;
  const t = boxes.TENANT;
  const u = boxes.USER;
  const a = boxes.AUDIT_LOG;
  const c = boxes.CUSTOMER;
  const l = boxes.LEAD;

  if (key === "TENANT->AUDIT_LOG:scopes" && t && a) {
    const sx = t.x + t.width * 0.5;
    const sy = t.y;
    const tx = a.x + a.width * 0.5;
    const ty = a.y;
    const midY = 38;
    return {
      d: `M ${sx} ${sy} L ${sx} ${midY} L ${tx} ${midY} L ${tx} ${ty}`,
      lx: (sx + tx) / 2,
      ly: midY,
    };
  }
  if (key === "TENANT->USER:employs" && t && u) {
    const y = t.y + 82;
    return {
      d: `M ${t.x + t.width} ${y} L ${u.x} ${y}`,
      lx: (t.x + t.width + u.x) / 2,
      ly: y,
    };
  }
  if (key === "USER->AUDIT_LOG:acted" && u && a) {
    const y = u.y + 82;
    return {
      d: `M ${u.x + u.width} ${y} L ${a.x} ${y}`,
      lx: (u.x + u.width + a.x) / 2,
      ly: y,
    };
  }
  if (key === "TENANT->CUSTOMER:owns" && t && c) {
    const sx = t.x + 145;
    const sy = t.y + t.height;
    const tx = c.x + 40;
    const ty = c.y;
    return {
      d: `M ${sx} ${sy} L ${tx} ${ty}`,
      lx: (sx + tx) / 2,
      ly: (sy + ty) / 2,
    };
  }
  if (key === "TENANT->LEAD:owns" && t && l) {
    const sx = t.x + 250;
    const sy = t.y + t.height;
    const midY = 408;
    const tx = l.x + 40;
    const ty = l.y;
    return {
      d: `M ${sx} ${sy} L ${sx} ${midY} L ${tx} ${midY} L ${tx} ${ty}`,
      lx: (sx + tx) / 2,
      ly: midY,
    };
  }
  if (key === "USER->CUSTOMER:created" && u && c) {
    const sx = u.x + 80;
    const sy = u.y + u.height;
    const midY = 440;
    const tx = c.x + c.width - 50;
    const ty = c.y;
    return {
      d: `M ${sx} ${sy} L ${sx} ${midY} L ${tx} ${midY} L ${tx} ${ty}`,
      lx: (sx + tx) / 2,
      ly: midY,
    };
  }
  if (key === "USER->LEAD:is assigned" && u && l) {
    const sx = u.x + u.width - 130;
    const sy = u.y + u.height;
    const tx = l.x + 140;
    const ty = l.y;
    const midY = (sy + ty) / 2 - 12;
    return {
      d: `M ${sx} ${sy} L ${sx} ${midY} L ${tx} ${midY} L ${tx} ${ty}`,
      lx: tx,
      ly: midY,
    };
  }
  if (key === "USER->LEAD:created" && u && l) {
    const sx = u.x + u.width - 30;
    const sy = u.y + u.height;
    const tx = l.x + 280;
    const ty = l.y;
    const midY = (sy + ty) / 2 + 22;
    return {
      d: `M ${sx} ${sy} L ${sx} ${midY} L ${tx} ${midY} L ${tx} ${ty}`,
      lx: tx,
      ly: midY,
    };
  }
  if (key === "CUSTOMER->LEAD:has" && c && l) {
    const y = c.y + 130;
    return {
      d: `M ${c.x + c.width} ${y} L ${l.x} ${y}`,
      lx: (c.x + c.width + l.x) / 2,
      ly: y,
    };
  }

  // Fallback for any future edge added to the JSON.
  const s = boxes[edge.source];
  const d = boxes[edge.target];
  if (!s || !d) return null;
  const sx = s.x + s.width / 2;
  const sy = s.y + s.height / 2;
  const tx = d.x + d.width / 2;
  const ty = d.y + d.height / 2;
  return {
    d: `M ${sx} ${sy} L ${tx} ${ty}`,
    lx: (sx + tx) / 2,
    ly: (sy + ty) / 2,
  };
}

export default function JsonErDiagram({ src }) {
  const [graph, setGraph] = useState(null);
  const [error, setError] = useState("");
  const [zoom, setZoom] = useState(false);
  const [active, setActive] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetch(src)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (!cancelled) setGraph(parseErJson(data));
      })
      .catch(() => {
        if (!cancelled) setError("Could not load the ER diagram JSON.");
      });
    return () => {
      cancelled = true;
    };
  }, [src]);

  if (error) return <p className="alert">{error}</p>;
  if (!graph) return <p>Loading diagram…</p>;

  const boxes = Object.fromEntries(graph.entities.map((e) => [e.id, entityBox(e)]));
  const connected = new Set();
  if (active) {
    connected.add(active);
    for (const edge of graph.edges) {
      if (edge.source === active) connected.add(edge.target);
      if (edge.target === active) connected.add(edge.source);
    }
  }

  return (
    <figure className="diagram">
      <div className="tools">
        <button aria-pressed={zoom} onClick={() => setZoom(!zoom)}>
          {zoom ? "Fit to page" : "Full size"}
        </button>
        <a href={src} target="_blank" rel="noreferrer">
          Open the JSON file
        </a>
      </div>
      <div className="canvas" tabIndex={0} role="group" aria-label="Entity relationship diagram">
        <svg
          className="er-svg"
          viewBox={`0 0 ${CANVAS_W} ${CANVAS_H}`}
          style={zoom ? { width: CANVAS_W, maxWidth: "none" } : undefined}
          role="img"
          aria-label="Entity relationship diagram of tenant, user, customer, lead and audit log"
        >
          <defs>
            <marker
              id="er-arrow"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#55656e" />
            </marker>
            <marker
              id="er-arrow-active"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--tenant)" />
            </marker>
          </defs>

          <g>
            {graph.edges.map((edge) => {
              const route = routeEdge(edge, boxes);
              if (!route) return null;
              const isHighlighted =
                !active || edge.source === active || edge.target === active;
              const stroke = active && isHighlighted ? "var(--tenant)" : "#6e7f88";
              const labelWidth = Math.max(52, edge.label.length * 7.8 + 18);
              return (
                <g
                  key={edge.id}
                  style={{ opacity: isHighlighted ? 1 : 0.2, transition: "opacity 140ms" }}
                >
                  <path
                    d={route.d}
                    fill="none"
                    stroke={stroke}
                    strokeWidth={active && isHighlighted ? 2.4 : 1.7}
                    strokeLinejoin="round"
                    markerEnd={
                      active && isHighlighted ? "url(#er-arrow-active)" : "url(#er-arrow)"
                    }
                  />
                  {edge.label && (
                    <g transform={`translate(${route.lx}, ${route.ly})`}>
                      <rect
                        x={-labelWidth / 2}
                        y={-11}
                        width={labelWidth}
                        height={22}
                        rx={11}
                        fill="#fff"
                        stroke={active && isHighlighted ? "var(--tenant)" : "#ccd6da"}
                        strokeWidth="1.2"
                      />
                      <text
                        textAnchor="middle"
                        dominantBaseline="central"
                        fontSize="12"
                        fontWeight="600"
                        fill={active && isHighlighted ? "var(--tenant)" : "#334750"}
                      >
                        {edge.label}
                      </text>
                    </g>
                  )}
                </g>
              );
            })}
          </g>

          <g>
            {graph.entities.map((entity) => {
              const box = boxes[entity.id];
              const isDimmed = active && !connected.has(entity.id);
              const isFocused = active === entity.id;
              return (
                <g
                  key={entity.id}
                  transform={`translate(${box.x}, ${box.y})`}
                  style={{
                    cursor: "pointer",
                    opacity: isDimmed ? 0.45 : 1,
                    transition: "opacity 140ms",
                  }}
                  onMouseEnter={() => setActive(entity.id)}
                  onMouseLeave={() => setActive(null)}
                >
                  <rect
                    width={box.width}
                    height={box.height}
                    rx={6}
                    fill="#fff"
                    stroke={isFocused ? "var(--tenant)" : "#b5c4ca"}
                    strokeWidth={isFocused ? 2.4 : 1.4}
                  />
                  <path
                    d={`M 0 6 A 6 6 0 0 1 6 0 H ${box.width - 6} A 6 6 0 0 1 ${box.width} 6 V ${HEADER_H} H 0 Z`}
                    fill="var(--tenant)"
                  />
                  <text
                    x={14}
                    y={HEADER_H / 2}
                    dominantBaseline="central"
                    fontSize="14"
                    fontWeight="700"
                    letterSpacing="0.04em"
                    fill="#fff"
                  >
                    {entity.name}
                  </text>

                  {entity.rows.map((row, idx) => {
                    const y = HEADER_H + idx * ROW_H;
                    const keyStyle = KEY_STYLES[row.key];
                    const nameX = 92;
                    const badgeX = box.badgeX ?? 244;
                    const noteX = 290;
                    return (
                      <g key={`${row.name}-${idx}`}>
                        {idx % 2 === 1 && (
                          <rect
                            x={1}
                            y={y}
                            width={box.width - 2}
                            height={ROW_H}
                            fill="#f6f8f9"
                          />
                        )}
                        <line
                          x1={0}
                          y1={y}
                          x2={box.width}
                          y2={y}
                          stroke="#e6edf0"
                          strokeWidth="1"
                        />
                        <text
                          x={14}
                          y={y + ROW_H / 2}
                          dominantBaseline="central"
                          fontSize="12"
                          fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                          fill="#55656e"
                        >
                          {row.type}
                        </text>
                        <text
                          x={nameX}
                          y={y + ROW_H / 2}
                          dominantBaseline="central"
                          fontSize="12.5"
                          fontWeight="600"
                          fontFamily="ui-monospace, SFMono-Regular, Menlo, monospace"
                          fill="#17242b"
                        >
                          {row.name}
                        </text>
                        {keyStyle && (
                          <g transform={`translate(${badgeX}, ${y + 6})`}>
                            <rect
                              width={32}
                              height={18}
                              rx={3}
                              fill={keyStyle.fill}
                              stroke={keyStyle.stroke}
                              strokeWidth="1"
                            />
                            <text
                              x={16}
                              y={9}
                              textAnchor="middle"
                              dominantBaseline="central"
                              fontSize="10.5"
                              fontWeight="700"
                              fill={keyStyle.text}
                            >
                              {row.key}
                            </text>
                          </g>
                        )}
                        {row.note && (
                          <text
                            x={noteX}
                            y={y + ROW_H / 2}
                            dominantBaseline="central"
                            fontSize="11.5"
                            fill="#55656e"
                          >
                            {row.note}
                          </text>
                        )}
                      </g>
                    );
                  })}
                </g>
              );
            })}
          </g>
        </svg>
      </div>
    </figure>
  );
}
