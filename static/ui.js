// Tiny DOM helpers shared by the views.
export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

let toastTimer;
export function toast(msg, isErr = false, ms = 3500) {
  const t = document.getElementById("toast");
  t.textContent = msg;
  t.className = "toast" + (isErr ? " err" : "");
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (t.hidden = true), ms);
}

export function setCrumbs(items) {
  const c = document.getElementById("crumbs");
  c.replaceChildren();
  items.forEach((it, i) => {
    if (i) c.append(h("span", { class: "sep" }, "/"));
    c.append(it.href ? h("a", { href: it.href }, it.text) : h("span", { class: "here" }, it.text));
  });
}

export function fmtSecs(s) {
  if (s == null) return "–";
  if (s < 60) return `${s.toFixed(1)} s`;
  const m = Math.floor(s / 60);
  return `${m} min ${Math.round(s - m * 60)} s`;
}

export const uuid = () =>
  (crypto.randomUUID ? crypto.randomUUID() :
    "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
      const r = (Math.random() * 16) | 0;
      return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
    }));

export const ICONS = {
  select: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M5 3l14 8-6 1.6L9.6 19z"/></svg>',
  box: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="4" y="5" width="16" height="14" rx="1"/><circle cx="4" cy="5" r="1.6" fill="currentColor"/><circle cx="20" cy="19" r="1.6" fill="currentColor"/></svg>',
  polygon: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M5 8l7-5 8 6-3 11H7z"/><circle cx="5" cy="8" r="1.5" fill="currentColor"/><circle cx="12" cy="3" r="1.5" fill="currentColor"/><circle cx="20" cy="9" r="1.5" fill="currentColor"/></svg>',
  magic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 20L15 9"/><path d="M15 3v3M19.5 4.5l-2 2M21 9h-3M12 6l-.5-1.5"/><circle cx="17" cy="7" r="1" fill="currentColor"/></svg>',
  pan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 13V5.5a1.5 1.5 0 013 0V12M11 11V4.5a1.5 1.5 0 013 0V12M14 11.5V6a1.5 1.5 0 013 0v8c0 4-2.5 7-6 7s-5-2-6.5-4.5L3 13a1.5 1.5 0 012.5-1.5L8 14"/></svg>',
  undo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 010 12h-3"/></svg>',
  redo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M15 14l5-5-5-5"/><path d="M20 9H10a6 6 0 000 12h3"/></svg>',
  fit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>',
  ai: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/></svg>',
};

// ------------------------------------------------------------------ tiny SVG charts (no library)
const NS = "http://www.w3.org/2000/svg";
function svgEl(tag, attrs = {}, text) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text !== undefined) e.textContent = text;
  return e;
}

/** Line chart. series: [{name, color, values:[number|null]}], x labels 1..n. */
export function lineChart(series, { width = 640, height = 190, yMax = 1, yFmt = (v) => `${Math.round(v * 100)}%`, shade = [] } = {}) {
  const n = Math.max(...series.map((s) => s.values.length), 1);
  const L = 40, R = 10, T = 12, B = 26, w = width - L - R, hgt = height - T - B;
  const x = (i) => L + (n === 1 ? w / 2 : (i * w) / (n - 1));
  const y = (v) => T + hgt - (v / yMax) * hgt;
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img" });
  const cw = w / Math.max(n - 1, 1);
  shade.forEach((on, i) => {
    if (!on) return;
    const x0 = Math.max(L, x(i) - cw / 2), x1 = Math.min(L + w, x(i) + cw / 2);
    svg.append(svgEl("rect", { x: x0, y: T, width: Math.max(x1 - x0, 1), height: hgt, fill: "rgba(139,146,158,.12)" }));
  });
  for (const f of [0, 0.25, 0.5, 0.75, 1]) {
    svg.append(svgEl("line", { x1: L, x2: L + w, y1: y(f * yMax), y2: y(f * yMax), stroke: "#2a2f38" }));
    svg.append(svgEl("text", { x: L - 6, y: y(f * yMax) + 4, "text-anchor": "end", fill: "#8b929e", "font-size": 10 }, yFmt(f * yMax)));
  }
  const step = Math.max(1, Math.ceil(n / 12));
  for (let i = 0; i < n; i += step) svg.append(svgEl("text", { x: x(i), y: height - 8, "text-anchor": "middle", fill: "#8b929e", "font-size": 10 }, i + 1));
  for (const s of series) {
    let d = "", pen = false;
    s.values.forEach((v, i) => {
      if (v == null) { pen = false; return; }
      d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(Math.min(v, yMax)).toFixed(1)} `; pen = true;
    });
    svg.append(svgEl("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width || 2, "stroke-dasharray": s.dash || "", opacity: s.opacity || 1 }));
    s.values.forEach((v, i) => { if (v != null && !s.noDots) { const c = svgEl("circle", { cx: x(i), cy: y(Math.min(v, yMax)), r: 2.6, fill: s.color }); c.append(svgEl("title", {}, `${s.name}, image ${i + 1}: ${yFmt(v)}`)); svg.append(c); } });
  }
  return svg;
}

/** Bar chart: bars [{value, color, title}] */
export function barChart(bars, { width = 640, height = 150, yFmt = (v) => `${v.toFixed(0)} s` } = {}) {
  const L = 40, R = 10, T = 10, B = 24, w = width - L - R, hgt = height - T - B;
  const max = Math.max(...bars.map((b) => b.value || 0), 1e-9) * 1.1;
  const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", role: "img" });
  for (const f of [0, 0.5, 1]) {
    const yy = T + hgt - f * hgt;
    svg.append(svgEl("line", { x1: L, x2: L + w, y1: yy, y2: yy, stroke: "#2a2f38" }));
    svg.append(svgEl("text", { x: L - 6, y: yy + 4, "text-anchor": "end", fill: "#8b929e", "font-size": 10 }, yFmt(f * max)));
  }
  const bw = w / Math.max(bars.length, 1);
  bars.forEach((b, i) => {
    if (b.value == null) return;
    const bh = (b.value / max) * hgt;
    const r = svgEl("rect", { x: L + i * bw + bw * 0.15, y: T + hgt - bh, width: bw * 0.7, height: bh, fill: b.color, rx: 2 });
    r.append(svgEl("title", {}, b.title || ""));
    svg.append(r);
  });
  const step = Math.max(1, Math.ceil(bars.length / 12));
  for (let i = 0; i < bars.length; i += step) svg.append(svgEl("text", { x: L + i * bw + bw / 2, y: height - 8, "text-anchor": "middle", fill: "#8b929e", "font-size": 10 }, i + 1));
  return svg;
}
