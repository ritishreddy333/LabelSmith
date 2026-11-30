// Canvas annotation editor (written from scratch, no annotation library).
// Tools: select/edit, box, polygon, magic (SAM click-to-segment), pan.
// AI suggestions are ordinary annotations with source "ai" that are drawn dashed until the
// user touches them; marking the image done accepts whatever is visible.
import { api, logEvent, flushEvents } from "./api.js";
import { h, toast, setCrumbs, uuid, ICONS } from "./ui.js";

export async function mountEditor(root, iid, aiState) {
  const ed = new Editor(root, aiState);
  await ed.load(iid);
  return () => ed.destroy();
}

// ------------------------------------------------------------------ geometry helpers
const polyBBox = (pts) => {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  return [x0, y0, x1 - x0, y1 - y0];
};
const iou = (a, b) => {
  const ix = Math.max(0, Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0]));
  const iy = Math.max(0, Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]));
  const inter = ix * iy, u = a[2] * a[3] + b[2] * b[3] - inter;
  return u > 0 ? inter / u : 0;
};
function inPoly(x, y, pts) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
function segDist(px, py, [ax, ay], [bx, by]) {
  const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy;
  let t = L ? ((px - ax) * dx + (py - ay) * dy) / L : 0;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}
const boxPts = ([x, y, w, hh]) => [[x, y], [x + w, y], [x + w, y + hh], [x, y + hh]];
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const area = (a) => a.bbox[2] * a.bbox[3];

const TOOLS = [
  { id: "select", key: "V", name: "Select & edit", hint: "Click to select · drag to move · drag handles to resize · Alt-click a vertex to delete it · drag empty space to pan" },
  { id: "box", key: "B", name: "Box", hint: "Drag to draw a box" },
  { id: "polygon", key: "P", name: "Polygon", hint: "Click to add points · click the first point / Enter / double-click to close · Backspace removes last point · Esc cancels" },
  { id: "magic", key: "M", name: "Magic (SAM)", hint: "Click the object (right/Shift-click = exclude area) or drag a box · Enter accepts · Esc clears" },
  { id: "pan", key: "H", name: "Pan", hint: "Drag to pan · wheel to zoom · Space+drag pans in any tool" },
];

class Editor {
  constructor(root, aiState) {
    this.root = root;
    this.aiState = aiState;
    this.tool = "select";
    this.anns = [];
    this.preds = [];
    this.rejected = new Set();
    this.selectedId = null;
    this.hoverId = null;
    this.view = { s: 1, ox: 0, oy: 0 };
    this.undoStack = [];
    this.redoStack = [];
    this.poly = null;          // polygon being drawn
    this.magic = null;         // SAM prompt state
    this.drag = null;
    this.mouse = null;         // last mouse position in image coords
    this.showTags = true;
    this.spaceDown = false;
    this.saveChain = Promise.resolve(true);
    this.pendingSecs = 0;
    this.lastInput = Date.now();
    this.autoAI = localStorage.getItem("ls.autoAI") !== "0";
    this._listeners = [];
  }

  // ================================================================ lifecycle
  async load(iid) {
    this.im = await api.get(`/api/images/${iid}`);
    this.project = await api.get(`/api/projects/${this.im.project_id}`);
    this.labels = this.project.labels;
    this.settings = this.project.settings;
    this.threshold = this.settings.threshold;
    this.anns = this.im.annotations;
    this.preds = this.im.predictions || [];
    this.rejected = new Set(this.im.meta.rejected_pred_ids || []);
    this.activeLabelId = this.labels[0]?.id ?? null;
    setCrumbs([{ text: "Projects", href: "#/" }, { text: this.project.name, href: `#/p/${this.project.id}` },
      { text: this.im.original_name }]);
    this.buildDOM();
    this.img = new Image();
    this.img.onload = () => { this.fit(); this.draw(); this.maybeAutoAI(); };
    this.img.onerror = () => toast("Could not load image file", true);
    this.img.src = `/api/images/${iid}/file`;
    this.log("open_image", { status: this.im.status, n: this.anns.length });

    this.on(window, "keydown", (e) => this.onKey(e));
    this.on(window, "keyup", (e) => { if (e.code === "Space") { this.spaceDown = false; this.updateCursor(); } });
    this.on(window, "ai-status", () => { this.renderAIPanel(); this.maybeAutoAI(); });
    this.on(window, "pagehide", () => this.flushOnExit());
    this.ro = new ResizeObserver(() => this.draw());
    this.ro.observe(this.stage);
    this.timer = setInterval(() => {
      if (document.visibilityState === "visible" && Date.now() - this.lastInput < 30000) this.pendingSecs++;
      if (this.pendingSecs >= 10) this.flushTime();
    }, 1000);
  }

  on(target, type, fn, opts) { target.addEventListener(type, fn, opts); this._listeners.push([target, type, fn, opts]); }

  async destroy() {
    for (const [t, ty, fn, o] of this._listeners) t.removeEventListener(ty, fn, o);
    clearInterval(this.timer);
    this.ro && this.ro.disconnect();
    this.flushTime();
    flushEvents();
    if (this.dirty) await this.save();
  }

  flushOnExit() {
    this.flushTime();
    flushEvents(true);
    if (this.dirty) fetch(`/api/images/${this.im.id}/annotations`, { method: "PUT", keepalive: true,
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(this.payload()) });
  }

  flushTime() {
    if (this.pendingSecs > 0) this.log("time", { seconds: this.pendingSecs });
    this.pendingSecs = 0;
  }

  log(type, payload = {}) { logEvent(type, this.project.id, this.im.id, payload); }

  // ================================================================ DOM
  buildDOM() {
    const im = this.im;
    this.saveEl = h("span", { class: "savestate" }, "Saved");
    this.statusEl = h("span", { class: `badge ${im.status}` }, im.status.replace("_", " "));
    const nav = (id) => id && (location.hash = `#/a/${id}`);
    const top = h("div", { class: "editor-top" },
      h("a", { class: "btn ghost sm", href: `#/p/${this.project.id}` }, "← Project"),
      h("button", { class: "btn sm", disabled: !im.prev_id, onclick: () => nav(im.prev_id), title: "Previous image (←)" }, "‹"),
      h("span", { class: "small mono" }, `${im.index + 1} / ${im.total}`),
      h("button", { class: "btn sm", disabled: !im.next_id, onclick: () => nav(im.next_id), title: "Next image (→)" }, "›"),
      h("span", { class: "small muted", style: { marginLeft: "8px" } }, `${im.original_name} · ${im.width}×${im.height}`),
      h("div", { class: "spacer" }), this.saveEl, this.statusEl,
      h("button", { class: "btn primary sm", onclick: () => this.markDone(), title: "Accept everything visible and go to the next image (Enter)" }, "✓ Done & next"));

    this.toolBtns = {};
    const toolbar = h("div", { class: "toolbar" },
      TOOLS.map((t) => (this.toolBtns[t.id] = h("button", { class: "tool", title: `${t.name} (${t.key})`, html: ICONS[t.id] + `<span class="k">${t.key}</span>`, onclick: () => this.setTool(t.id) }))),
      h("div", { class: "sep" }),
      h("button", { class: "tool", title: "Undo (Ctrl+Z)", html: ICONS.undo, onclick: () => this.undo() }),
      h("button", { class: "tool", title: "Redo (Ctrl+Shift+Z)", html: ICONS.redo, onclick: () => this.redo() }),
      h("button", { class: "tool", title: "Fit image (F)", html: ICONS.fit, onclick: () => { this.fit(); this.draw(); } }));

    this.canvas = h("canvas");
    this.ctx = this.canvas.getContext("2d");
    this.hud = h("div", { class: "hud" });
    this.hint = h("div", { class: "hint" });
    this.busyEl = h("div", { class: "busy", hidden: true });
    this.stage = h("div", { class: "stage" }, this.canvas, this.hint, this.hud, this.busyEl);
    const c = this.canvas;
    this.on(c, "pointerdown", (e) => this.onDown(e));
    this.on(c, "pointermove", (e) => this.onMove(e));
    this.on(c, "pointerup", (e) => this.onUp(e));
    this.on(c, "dblclick", (e) => { if (this.tool === "polygon") this.closePolygon(); });
    this.on(c, "wheel", (e) => this.onWheel(e), { passive: false });
    this.on(c, "contextmenu", (e) => e.preventDefault());

    this.labelSec = h("section");
    this.aiSec = h("section");
    this.selSec = h("section");
    this.listSec = h("section");
    const keys = [["V B P M H", "tools"], ["A", "run AI with labels"], ["O", "find any objects"], ["1–9", "choose / assign label"],
      ["Tab", "next annotation"], ["Del", "delete selected"], ["Enter", "done & next image"], ["Ctrl+Z", "undo"],
      ["← →", "prev / next image (nudge if selected)"], ["F · wheel", "fit · zoom"], ["L", "toggle tags"]];
    const help = h("section", {}, h("h2", {}, "Shortcuts"),
      h("div", { class: "keys" }, keys.flatMap(([k, d]) => [h("kbd", {}, k), h("span", {}, d)])));
    const side = h("div", { class: "side" }, this.labelSec, this.aiSec, this.selSec, this.listSec, help);

    this.root.append(h("div", { class: "editor-wrap" }, top, h("div", { class: "editor" }, toolbar, this.stage, side)));
    this.setTool(this.tool);
    this.renderSide();
  }

  renderSide() { this.renderLabels(); this.renderAIPanel(); this.renderSelected(); this.renderList(); }

  renderLabels() {
    const counts = {};
    this.anns.forEach((a) => (counts[a.label_id] = (counts[a.label_id] || 0) + 1));
    const input = h("input", { type: "text", placeholder: "+ new label", style: { marginTop: "6px" } });
    const form = h("form", { onsubmit: async (e) => {
      e.preventDefault();
      const name = input.value.trim(); if (!name) return;
      try {
        const l = await api.post(`/api/projects/${this.project.id}/labels`, { name });
        this.labels.push(l); this.activeLabelId = l.id; this.renderSide(); this.draw();
      } catch (err) { toast(err.message, true); }
    } }, input);
    this.labelSec.replaceChildren(h("h2", {}, "Labels"),
      ...this.labels.map((l, i) => h("div", { class: "lab" + (l.id === this.activeLabelId ? " on" : ""), onclick: () => this.chooseLabel(l.id) },
        h("span", { class: "key" }, i < 9 ? i + 1 : ""), h("span", { class: "sw", style: { background: l.color } }),
        h("span", {}, l.name), h("span", { class: "n" }, counts[l.id] || 0))),
      form);
  }

  renderAIPanel() {
    const st = this.aiState.status || {};
    const off = this.settings.manual_baseline;
    const ready = st.state === "ready" && !off;
    const thrVal = h("span", { class: "mono" }, this.threshold.toFixed(2));
    const nSug = this.anns.filter((a) => a.source === "ai" && !a.reviewed).length;
    const body = off ? [h("div", { class: "small muted" }, "AI is disabled — this project is in manual baseline mode (used to time unassisted labelling).")] : [
      h("div", { class: "row" },
        h("button", { class: "btn primary", style: { flex: 1 }, disabled: !ready, onclick: () => this.runAI("text"), title: "Detect all project labels (A)", html: ICONS.ai.replace("<svg", '<svg width="16" height="16"') + " Detect labels" }),
        st.objectness ? h("button", { class: "btn", disabled: !ready, onclick: () => this.runAI("objects"), title: "Class-agnostic proposals, assigned to the active label (O)" }, "Any objects") : null),
      h("div", {}, h("div", { class: "row", style: { justifyContent: "space-between", marginTop: "8px" } }, h("span", { class: "small" }, "Show suggestions ≥"), thrVal),
        h("input", { type: "range", min: 0.02, max: 0.9, step: 0.01, value: this.threshold,
          oninput: (e) => { this.threshold = +e.target.value; thrVal.textContent = this.threshold.toFixed(2); this.applyPreds(); this.renderList(); this.renderLabels(); this.draw(); },
          onchange: () => { this.scheduleSave(); this.log("threshold_change", { value: this.threshold });
            api.patch(`/api/projects/${this.project.id}`, { settings: { threshold: this.threshold } }); } })),
      h("label", { class: "check small" }, h("input", { type: "checkbox", checked: this.settings.ai_polygons, onchange: (e) => {
        this.settings.ai_polygons = e.target.checked; api.patch(`/api/projects/${this.project.id}`, { settings: { ai_polygons: e.target.checked } }); } }), "AI returns polygons (SAM)"),
      h("label", { class: "check small" }, h("input", { type: "checkbox", checked: this.autoAI, onchange: (e) => {
        this.autoAI = e.target.checked; localStorage.setItem("ls.autoAI", e.target.checked ? "1" : "0"); } }), "Auto-run on new images"),
      h("div", { class: "small muted", style: { marginTop: "4px" } },
        st.state !== "ready" ? `Model: ${st.state} — ${st.message || ""}` :
          this.lastRun ? `${this.preds.length} candidates · ${nSug} unreviewed shown · ${Math.round(this.lastRun.duration_ms)} ms · learned from ${this.lastRun.n_exemplars} corrected objects` +
            ((this.lastRun.fewshot_labels || []).length ? ` · few-shot active for: ${this.lastRun.fewshot_labels.map((id) => this.label(id)?.name).join(", ")}` : "") :
            this.preds.length ? `${this.preds.length} stored candidates · ${nSug} unreviewed shown` : "Dashed = AI suggestion not yet reviewed")];
    this.aiSec.replaceChildren(h("h2", {}, "AI assist"), ...body);
    this.toolBtns.magic.disabled = !ready;
  }

  renderSelected() {
    const a = this.sel();
    if (!a) { this.selSec.hidden = true; return; }
    this.selSec.hidden = false;
    const st = this.aiState.status || {};
    const canSam = st.state === "ready" && !this.settings.manual_baseline;
    const [x, y, w, hh] = a.bbox;
    this.selSec.replaceChildren(h("h2", {}, "Selected"),
      h("div", { class: "small mono muted" }, `${a.kind} · x ${x.toFixed(0)} y ${y.toFixed(0)} · ${w.toFixed(0)}×${hh.toFixed(0)}`,
        a.score != null ? ` · score ${a.score.toFixed(2)}` : ""),
      h("div", { class: "row", style: { marginTop: "8px" } },
        a.kind === "box" ? h("button", { class: "btn sm", disabled: !canSam, onclick: () => this.boxToPolygon(a), title: "Refine this box into a polygon with SAM" }, "→ Polygon (SAM)") : null,
        h("button", { class: "btn sm danger", onclick: () => this.deleteSelected() }, "Delete")));
  }

  renderList() {
    const byId = Object.fromEntries(this.labels.map((l) => [l.id, l]));
    const srcName = { ai: "AI", ai_edited: "AI·edit", manual: "manual", sam: "SAM" };
    this.listSec.replaceChildren(h("h2", {}, `Annotations`, h("span", { class: "mono" }, this.anns.length)),
      ...this.anns.map((a) => {
        const sel = h("select", { onclick: (e) => e.stopPropagation(), onchange: (e) => this.relabel(a, +e.target.value) },
          this.labels.map((l) => h("option", { value: l.id, selected: l.id === a.label_id }, l.name)));
        const tag = a.source === "ai" && !a.reviewed ? `AI ${a.score?.toFixed(2) ?? ""}` : srcName[a.source] || a.source;
        return h("div", { class: "ann" + (a.id === this.selectedId ? " on" : ""), onclick: () => this.select(a.id) },
          h("span", { class: "sw", style: { background: byId[a.label_id]?.color || "#888" } }), sel,
          h("span", { class: `src ${a.source}` }, tag),
          h("button", { class: "x", title: "Delete", onclick: (e) => { e.stopPropagation(); this.select(a.id); this.deleteSelected(); } }, "×"));
      }));
    if (!this.anns.length) this.listSec.append(h("div", { class: "small muted" }, "Nothing yet — draw, or let the AI propose."));
  }

  setSaveState(text, cls = "") { this.saveEl.textContent = text; this.saveEl.className = "savestate " + cls; }

  // ================================================================ state helpers
  sel() { return this.anns.find((a) => a.id === this.selectedId) || null; }
  label(id) { return this.labels.find((l) => l.id === id); }
  snapshot() { return JSON.stringify({ a: this.anns, r: [...this.rejected] }); }
  pushUndo(snap = this.snapshot()) {
    this.undoStack.push(snap);
    if (this.undoStack.length > 150) this.undoStack.shift();
    this.redoStack = [];
  }
  restore(snap) {
    const d = JSON.parse(snap);
    this.anns = d.a; this.rejected = new Set(d.r);
    if (!this.sel()) this.selectedId = null;
  }
  undo() {
    if (!this.undoStack.length) return;
    this.redoStack.push(this.snapshot()); this.restore(this.undoStack.pop());
    this.log("undo"); this.changed();
  }
  redo() {
    if (!this.redoStack.length) return;
    this.undoStack.push(this.snapshot()); this.restore(this.redoStack.pop());
    this.log("redo"); this.changed();
  }
  changed() { this.renderSide(); this.draw(); this.scheduleSave(); }
  markEdited(a) { if (a.source === "ai") a.source = "ai_edited"; a.reviewed = true; }
  select(id) { this.selectedId = id; this.renderSelected(); this.renderList(); this.draw(); }

  chooseLabel(id) {
    this.activeLabelId = id;
    const a = this.sel();
    if (a && a.label_id !== id) this.relabel(a, id);
    else { this.renderLabels(); this.draw(); }
  }
  relabel(a, id) {
    if (a.label_id === id) return;
    this.pushUndo();
    const from = a.label_id;
    a.label_id = id; this.markEdited(a);
    this.log("relabel", { from, to: id, source: a.source });
    this.changed();
  }

  addAnn(kind, geom, source) {
    if (this.activeLabelId == null) { toast("Create a label first (right panel)", true); return null; }
    this.pushUndo();
    const a = { id: uuid(), label_id: this.activeLabelId, kind, bbox: geom.bbox, points: geom.points || null,
      source, score: null, pred_id: null, reviewed: true };
    this.anns.push(a);
    this.selectedId = a.id;
    this.log("create", { kind, source, tool: this.tool });
    this.changed();
    return a;
  }

  deleteSelected() {
    const a = this.sel(); if (!a) return;
    this.pushUndo();
    if (a.pred_id != null) this.rejected.add(a.pred_id);
    this.anns = this.anns.filter((x) => x.id !== a.id);
    this.selectedId = null;
    this.log("delete", { source: a.source, reviewed: a.reviewed, score: a.score });
    this.changed();
  }

  // ================================================================ AI
  maybeAutoAI() {
    const st = this.aiState.status || {};
    if (this.autoAI && this.im.status === "new" && !this.anns.length && !this.preds.length &&
        st.state === "ready" && !this.settings.manual_baseline && this.labels.length) this.runAI("text");
  }

  busy(msg) { this.busyEl.hidden = !msg; this.busyEl.textContent = msg || ""; }

  async runAI(mode = "text") {
    if (this.settings.manual_baseline) return toast("AI is off in manual baseline mode", true);
    if (!this.labels.length) return toast("Create a label first", true);
    if (this.aiBusy) return;
    this.aiBusy = true;
    this.busy(mode === "objects" ? "AI: finding objects…" : "AI: detecting…");
    try {
      const res = await api.post(`/api/images/${this.im.id}/predict`, {
        mode, target_label_id: this.activeLabelId, polygons: this.settings.ai_polygons, threshold: this.threshold });
      this.pushUndo();
      this.preds = res.predictions;
      this.lastRun = res;
      this.applyPreds();
      this.changed();
      const n = this.anns.filter((a) => a.source === "ai" && !a.reviewed).length;
      if (!n) toast(`AI found nothing above ${this.threshold.toFixed(2)} — lower the threshold, add an AI prompt to the label, or label a few examples so it can learn.`, false, 6000);
    } catch (e) {
      toast(e.status === 503 ? "Model is still loading — try again in a moment" : e.message, true);
    } finally { this.aiBusy = false; this.busy(null); }
  }

  /** Replace unreviewed AI suggestions with the current prediction set at the current threshold. */
  applyPreds() {
    this.anns = this.anns.filter((a) => !(a.source === "ai" && !a.reviewed));
    const kept = this.anns.slice();
    for (const p of this.preds) {
      if (p.score < this.threshold || this.rejected.has(p.id)) continue;
      if (kept.some((a) => a.pred_id === p.id)) continue;
      // don't duplicate an object the user already has (same label, heavy overlap)
      if (kept.some((a) => a.label_id === p.label_id && iou(a.bbox, p.bbox) > 0.7)) continue;
      const poly = p.points && p.points.length >= 3;
      this.anns.push({ id: uuid(), label_id: p.label_id, kind: poly ? "polygon" : "box",
        bbox: poly ? polyBBox(p.points) : p.bbox, points: poly ? p.points : null,
        source: "ai", score: p.score, pred_id: p.id, reviewed: false });
    }
    if (!this.sel()) this.selectedId = null;
  }

  async boxToPolygon(a) {
    this.busy("SAM: segmenting…");
    try {
      const r = await api.post(`/api/images/${this.im.id}/to-polygon`, { bboxes: [a.bbox] });
      const pts = r.polygons[0];
      if (!pts) return toast("SAM found no mask in this box", true);
      this.pushUndo();
      a.kind = "polygon"; a.points = pts; a.bbox = polyBBox(pts);
      if (a.source === "manual") a.source = "sam"; else this.markEdited(a);
      a.reviewed = true;
      this.log("box_to_polygon", { source: a.source });
      this.changed();
    } catch (e) { toast(e.message, true); } finally { this.busy(null); }
  }

  async runMagic() {
    const m = this.magic; if (!m) return;
    const seq = (m.seq = (m.seq || 0) + 1);
    this.busy("SAM…");
    try {
      const r = await api.post(`/api/images/${this.im.id}/segment`, {
        points: m.points, labels: m.labels,
        box: m.box ? [m.box[0], m.box[1], m.box[0] + m.box[2], m.box[1] + m.box[3]] : null });
      if (this.magic === m && seq === m.seq) m.result = r;
    } catch (e) {
      if (this.magic === m) m.result = null;
      toast(e.status === 422 ? "No object found there" : e.message, e.status !== 422);
    } finally { this.busy(null); this.draw(); this.updateHint(); }
  }

  acceptMagic() {
    const m = this.magic;
    if (!m || !m.result) return;
    this.addAnn("polygon", { points: m.result.points, bbox: m.result.bbox }, "sam");
    this.log("sam_accept", { clicks: m.points.length, box: !!m.box });
    this.magic = null; this.draw(); this.updateHint();
  }

  // ================================================================ save
  payload(status) {
    const p = { annotations: this.anns.map(({ id, label_id, kind, bbox, points, source, score, pred_id, reviewed }) =>
      ({ id, label_id, kind, bbox, points, source, score, pred_id, reviewed })), rejected_pred_ids: [...this.rejected] };
    if (status) p.status = status;
    return p;
  }
  scheduleSave() {
    this.dirty = true; this.setSaveState("Unsaved…", "dirty");
    clearTimeout(this.saveTimer);
    this.saveTimer = setTimeout(() => this.save(), 600);
  }
  save(status) {
    clearTimeout(this.saveTimer);
    this.saveChain = this.saveChain.then(async () => {
      try {
        this.dirty = false;
        this.setSaveState("Saving…", "dirty");
        const r = await api.put(`/api/images/${this.im.id}/annotations`, this.payload(status));
        this.im.status = r.status;
        this.statusEl.className = `badge ${r.status}`; this.statusEl.textContent = r.status.replace("_", " ");
        if (!this.dirty) this.setSaveState("Saved");
        return true;
      } catch (e) {
        this.dirty = true; this.setSaveState("Save failed", "err"); toast("Save failed: " + e.message, true);
        return false;
      }
    });
    return this.saveChain;
  }

  async markDone() {
    if (this.poly) this.closePolygon();
    this.anns.forEach((a) => (a.reviewed = true));
    this.flushTime();
    const ok = await this.save("done");
    if (!ok) return;
    let next = { id: this.im.next_id, reason: "" };
    try { next = await api.get(`/api/projects/${this.project.id}/next?current=${this.im.id}`); } catch {}
    if (next.id) {
      if (this.settings.smart_order) toast(`Smart order: ${next.reason}`);
      location.hash = `#/a/${next.id}`;
    } else {
      location.hash = `#/p/${this.project.id}`;
      toast("All images done 🎉");
    }
  }

  // ================================================================ view
  fit() {
    const r = this.stage.getBoundingClientRect();
    if (!this.img.naturalWidth || !r.width) return;
    const s = Math.min((r.width - 40) / this.img.naturalWidth, (r.height - 40) / this.img.naturalHeight);
    this.view.s = s;
    this.view.ox = (r.width - this.img.naturalWidth * s) / 2;
    this.view.oy = (r.height - this.img.naturalHeight * s) / 2;
  }
  zoomAt(sx, sy, factor) {
    const v = this.view, ns = clamp(v.s * factor, 0.02, 60);
    v.ox = sx - ((sx - v.ox) * ns) / v.s;
    v.oy = sy - ((sy - v.oy) * ns) / v.s;
    v.s = ns; this.draw();
  }
  screen(e) { const r = this.canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  toImg([sx, sy]) { return [(sx - this.view.ox) / this.view.s, (sy - this.view.oy) / this.view.s]; }
  toScr([x, y]) { return [x * this.view.s + this.view.ox, y * this.view.s + this.view.oy]; }
  clampPt([x, y]) { return [clamp(x, 0, this.im.width), clamp(y, 0, this.im.height)]; }

  setTool(id) {
    if (id === "magic" && this.toolBtns.magic.disabled) return toast("SAM is not available (AI off or loading)", true);
    if (this.tool === "polygon" && id !== "polygon") this.poly = null;
    if (id !== "magic") this.magic = null;
    this.tool = id;
    Object.entries(this.toolBtns).forEach(([k, b]) => b.classList.toggle("on", k === id));
    this.updateHint(); this.updateCursor(); this.draw();
  }
  updateHint() {
    let t = TOOLS.find((x) => x.id === this.tool).hint;
    if (this.tool === "magic" && this.magic?.result) t = `Score ${this.magic.result.score.toFixed(2)} · Enter to accept as "${this.label(this.activeLabelId)?.name}" · add clicks to refine · Esc clears`;
    this.hint.textContent = t;
  }
  updateCursor() {
    const c = this.spaceDown || this.tool === "pan" ? (this.drag?.mode === "pan" ? "grabbing" : "grab") :
      this.tool === "select" ? "default" : "crosshair";
    this.canvas.style.cursor = c;
  }

  // ================================================================ hit testing
  hitAnn([x, y]) {
    const tol = 5 / this.view.s;
    let best = null;
    for (const a of this.anns) {
      const pts = a.kind === "polygon" ? a.points : boxPts(a.bbox);
      let hit = inPoly(x, y, pts);
      if (!hit) for (let i = 0; i < pts.length && !hit; i++) hit = segDist(x, y, pts[i], pts[(i + 1) % pts.length]) < tol;
      if (hit && (!best || area(a) < area(best))) best = a;
    }
    return best;
  }
  handles(a) {
    if (a.kind === "box") {
      const [x, y, w, hh] = a.bbox;
      return [[x, y], [x + w / 2, y], [x + w, y], [x + w, y + hh / 2], [x + w, y + hh], [x + w / 2, y + hh], [x, y + hh], [x, y + hh / 2]]
        .map((p, i) => ({ type: "box", idx: i, p }));
    }
    const pts = a.points, out = pts.map((p, i) => ({ type: "vertex", idx: i, p }));
    pts.forEach((p, i) => { const q = pts[(i + 1) % pts.length]; out.push({ type: "mid", idx: i, p: [(p[0] + q[0]) / 2, (p[1] + q[1]) / 2] }); });
    return out;
  }
  hitHandle(a, [sx, sy]) {
    let best = null, bd = 8;
    for (const hd of this.handles(a)) {
      const [hx, hy] = this.toScr(hd.p), d = Math.hypot(hx - sx, hy - sy);
      const r = hd.type === "mid" ? bd - 2 : bd;
      if (d < r && (!best || d < best.d || (best.type === "mid" && hd.type !== "mid"))) best = { ...hd, d };
    }
    return best;
  }

  // ================================================================ input
  onWheel(e) {
    e.preventDefault();
    this.lastInput = Date.now();
    const [sx, sy] = this.screen(e);
    this.zoomAt(sx, sy, Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)));
  }

  onDown(e) {
    this.lastInput = Date.now();
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur(); // shortcuts work again
    const scr = this.screen(e), pt = this.toImg(scr);
    this.canvas.setPointerCapture(e.pointerId);
    if (e.button === 1 || this.spaceDown || this.tool === "pan") return this.startPan(scr);
    if (this.tool === "select") {
      const sel = this.sel();
      const hd = sel && this.hitHandle(sel, scr);
      if (hd && e.button === 0) {
        if (hd.type === "vertex" && e.altKey) {
          if (sel.points.length > 3) {
            this.pushUndo(); sel.points.splice(hd.idx, 1); sel.bbox = polyBBox(sel.points); this.markEdited(sel);
            this.log("edit_geometry", { op: "delete_vertex", source: sel.source }); this.changed();
          }
          return;
        }
        const snap = this.snapshot();
        const inserted = hd.type === "mid";
        if (inserted) { sel.points.splice(hd.idx + 1, 0, [...hd.p]); hd.type = "vertex"; hd.idx += 1; }
        this.drag = { mode: "handle", handle: hd, snap, inserted, orig: JSON.parse(JSON.stringify(sel)), start: pt, moved: false };
        return;
      }
      const a = this.hitAnn(pt);
      if (a) {
        if (a.id !== this.selectedId) this.select(a.id);
        this.drag = { mode: "move", snap: this.snapshot(), orig: JSON.parse(JSON.stringify(a)), start: pt, moved: false };
        return;
      }
      if (this.selectedId) this.select(null);
      return this.startPan(scr);
    }
    if (this.tool === "box" && e.button === 0) {
      const p = this.clampPt(pt);
      this.drag = { mode: "draw-box", start: p, cur: p };
      return;
    }
    if (this.tool === "polygon" && e.button === 0) {
      const p = this.clampPt(pt);
      if (!this.poly) { this.poly = [p]; this.select(null); }
      else {
        const [fx, fy] = this.toScr(this.poly[0]);
        if (this.poly.length >= 3 && Math.hypot(fx - scr[0], fy - scr[1]) < 9) return this.closePolygon();
        const [lx, ly] = this.toScr(this.poly[this.poly.length - 1]);
        if (Math.hypot(lx - scr[0], ly - scr[1]) > 3) this.poly.push(p); // ignore the 2nd click of a double-click
      }
      this.draw();
      return;
    }
    if (this.tool === "magic") {
      this.drag = { mode: "magic", start: this.clampPt(pt), startScr: scr, cur: this.clampPt(pt), negative: e.button === 2 || e.shiftKey };
    }
  }

  startPan(scr) { this.drag = { mode: "pan", last: scr }; this.updateCursor(); }

  onMove(e) {
    const scr = this.screen(e), pt = this.toImg(scr);
    this.mouse = pt;
    if (e.buttons) this.lastInput = Date.now();
    this.hud.textContent = `${Math.round(this.view.s * 100)}%  ·  ${Math.round(pt[0])}, ${Math.round(pt[1])}`;
    const d = this.drag;
    if (!d) {
      if (this.tool === "select") {
        const a = this.hitAnn(pt), id = a ? a.id : null;
        const sel = this.sel(), hd = sel && this.hitHandle(sel, scr);
        this.canvas.style.cursor = hd ? (hd.type === "box" ? ["nwse-resize", "ns-resize", "nesw-resize", "ew-resize"][hd.idx % 4] : "pointer") : a ? "move" : "default";
        if (id !== this.hoverId) { this.hoverId = id; this.draw(); }
      } else if (this.tool === "polygon" && this.poly) this.draw();
      return;
    }
    if (d.mode === "pan") {
      this.view.ox += scr[0] - d.last[0]; this.view.oy += scr[1] - d.last[1]; d.last = scr; this.draw(); return;
    }
    const a = this.sel();
    if (d.mode === "move" && a) {
      let dx = pt[0] - d.start[0], dy = pt[1] - d.start[1];
      const [ox, oy, ow, oh] = d.orig.bbox;
      dx = clamp(dx, -ox, this.im.width - ox - ow); dy = clamp(dy, -oy, this.im.height - oy - oh);
      a.bbox = [ox + dx, oy + dy, ow, oh];
      if (a.kind === "polygon") a.points = d.orig.points.map(([x, y]) => [x + dx, y + dy]);
      d.moved = d.moved || Math.abs(dx) + Math.abs(dy) > 0.5 / this.view.s;
      this.draw(); return;
    }
    if (d.mode === "handle" && a) {
      const p = this.clampPt(pt);
      if (d.handle.type === "box") {
        let [x0, y0, w, hh] = d.orig.bbox, x1 = x0 + w, y1 = y0 + hh;
        const i = d.handle.idx;
        if ([0, 6, 7].includes(i)) x0 = p[0];
        if ([2, 3, 4].includes(i)) x1 = p[0];
        if ([0, 1, 2].includes(i)) y0 = p[1];
        if ([4, 5, 6].includes(i)) y1 = p[1];
        a.bbox = [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)];
      } else {
        a.points[d.handle.idx] = p; a.bbox = polyBBox(a.points);
      }
      d.moved = true; this.draw(); return;
    }
    if (d.mode === "draw-box" || d.mode === "magic") { d.cur = this.clampPt(pt); this.draw(); }
  }

  onUp(e) {
    const d = this.drag; this.drag = null;
    try { this.canvas.releasePointerCapture(e.pointerId); } catch {}
    this.updateCursor();
    if (!d) return;
    const a = this.sel();
    if ((d.mode === "move" || d.mode === "handle") && a) {
      if (d.moved) {
        if (a.bbox[2] < 1 || a.bbox[3] < 1) { this.restore(d.snap); this.draw(); return; }
        this.pushUndo(d.snap); this.markEdited(a);
        this.log("edit_geometry", { op: d.mode === "move" ? "move" : d.inserted ? "insert_vertex" : d.handle.type, source: a.source, kind: a.kind });
        this.changed();
      } else if (d.inserted) {
        this.restore(d.snap); this.draw(); // clicked a midpoint without dragging
      }
      return;
    }
    if (d.mode === "draw-box") {
      const [x0, y0] = d.start, [x1, y1] = d.cur;
      const bbox = [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)];
      if (bbox[2] * this.view.s > 3 && bbox[3] * this.view.s > 3) this.addAnn("box", { bbox }, "manual");
      this.draw(); return;
    }
    if (d.mode === "magic") {
      const moved = Math.hypot(d.cur[0] - d.start[0], d.cur[1] - d.start[1]) * this.view.s > 5;
      if (!this.magic) this.magic = { points: [], labels: [], box: null, result: null };
      if (moved) {
        const [x0, y0] = d.start, [x1, y1] = d.cur;
        this.magic.box = [Math.min(x0, x1), Math.min(y0, y1), Math.abs(x1 - x0), Math.abs(y1 - y0)];
      } else {
        this.magic.points.push(d.start); this.magic.labels.push(d.negative ? 0 : 1);
      }
      this.log("sam_click", { negative: !moved && d.negative, box: moved });
      this.runMagic(); this.draw();
    }
  }

  closePolygon() {
    if (!this.poly || this.poly.length < 3) { this.poly = null; this.draw(); return; }
    const pts = this.poly; this.poly = null;
    this.addAnn("polygon", { points: pts, bbox: polyBBox(pts) }, "manual");
  }

  onKey(e) {
    const tag = (e.target.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") return;
    if (tag === "button" && (e.key === "Enter" || e.key === " ")) e.preventDefault(); // no double activation
    this.lastInput = Date.now();
    const k = e.key, mod = e.ctrlKey || e.metaKey;
    if (mod && k.toLowerCase() === "z") { e.preventDefault(); return e.shiftKey ? this.redo() : this.undo(); }
    if (mod && k.toLowerCase() === "y") { e.preventDefault(); return this.redo(); }
    if (mod) return;
    if (e.code === "Space") { e.preventDefault(); if (!this.spaceDown) { this.spaceDown = true; this.updateCursor(); } return; }
    const a = this.sel();
    if (k.startsWith("Arrow")) {
      e.preventDefault();
      if (a) {
        const step = (e.shiftKey ? 10 : 1);
        const dx = k === "ArrowLeft" ? -step : k === "ArrowRight" ? step : 0, dy = k === "ArrowUp" ? -step : k === "ArrowDown" ? step : 0;
        this.pushUndo();
        a.bbox = [a.bbox[0] + dx, a.bbox[1] + dy, a.bbox[2], a.bbox[3]];
        if (a.points) a.points = a.points.map(([x, y]) => [x + dx, y + dy]);
        this.markEdited(a); this.log("edit_geometry", { op: "nudge", source: a.source }); this.changed();
      } else if (k === "ArrowLeft" && this.im.prev_id) location.hash = `#/a/${this.im.prev_id}`;
      else if (k === "ArrowRight" && this.im.next_id) location.hash = `#/a/${this.im.next_id}`;
      return;
    }
    switch (k) {
      case "Escape":
        if (this.poly) this.poly = null; else if (this.magic) this.magic = null; else this.select(null);
        this.updateHint(); this.draw(); return;
      case "Enter":
        e.preventDefault();
        if (this.poly) return this.closePolygon();
        if (this.magic?.result) return this.acceptMagic();
        return this.markDone();
      case "Backspace": case "Delete":
        e.preventDefault();
        if (this.poly && k === "Backspace") { this.poly.pop(); if (!this.poly.length) this.poly = null; this.draw(); return; }
        return this.deleteSelected();
      case "Tab": {
        e.preventDefault();
        if (!this.anns.length) return;
        const order = [...this.anns].sort((x, y) => (x.source === "ai" && !x.reviewed ? 0 : 1) - (y.source === "ai" && !y.reviewed ? 0 : 1) || x.bbox[1] - y.bbox[1] || x.bbox[0] - y.bbox[0]);
        const i = order.findIndex((x) => x.id === this.selectedId);
        return this.select(order[(i + (e.shiftKey ? -1 : 1) + order.length) % order.length].id);
      }
    }
    const lower = k.toLowerCase();
    const toolKey = TOOLS.find((t) => t.key.toLowerCase() === lower);
    if (toolKey) return this.setTool(toolKey.id);
    if (lower === "a") return this.runAI("text");
    if (lower === "o" && this.aiState.status?.objectness) return this.runAI("objects");
    if (lower === "f") { this.fit(); return this.draw(); }
    if (lower === "l") { this.showTags = !this.showTags; return this.draw(); }
    if (k === "+" || k === "=") { const r = this.stage.getBoundingClientRect(); return this.zoomAt(r.width / 2, r.height / 2, 1.25); }
    if (k === "-") { const r = this.stage.getBoundingClientRect(); return this.zoomAt(r.width / 2, r.height / 2, 0.8); }
    if (/^[1-9]$/.test(k)) { const l = this.labels[+k - 1]; if (l) this.chooseLabel(l.id); }
  }

  // ================================================================ rendering
  draw() {
    if (this.raf) return;
    this.raf = requestAnimationFrame(() => { this.raf = 0; this.render(); });
  }

  render() {
    const c = this.canvas, ctx = this.ctx, dpr = window.devicePixelRatio || 1;
    const r = this.stage.getBoundingClientRect();
    if (c.width !== Math.round(r.width * dpr) || c.height !== Math.round(r.height * dpr)) {
      c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr);
    }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, r.width, r.height);
    if (!this.img || !this.img.complete || !this.img.naturalWidth) return;
    const { s, ox, oy } = this.view;
    ctx.save();
    ctx.translate(ox, oy); ctx.scale(s, s);
    ctx.imageSmoothingEnabled = s < 3;
    ctx.drawImage(this.img, 0, 0);
    ctx.restore();

    const path = (pts) => {
      ctx.beginPath();
      pts.forEach((p, i) => { const [x, y] = this.toScr(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      ctx.closePath();
    };
    // annotations: unreviewed AI first (underneath), selected last
    const order = [...this.anns].sort((a, b) => (a.id === this.selectedId) - (b.id === this.selectedId) ||
      (b.source === "ai" && !b.reviewed) - (a.source === "ai" && !a.reviewed));
    for (const a of order) {
      const col = this.label(a.label_id)?.color || "#888";
      const sel = a.id === this.selectedId, hov = a.id === this.hoverId;
      const pending = a.source === "ai" && !a.reviewed;
      path(a.kind === "polygon" ? a.points : boxPts(a.bbox));
      ctx.fillStyle = col + (sel ? "55" : hov ? "40" : pending ? "18" : "2a");
      ctx.fill();
      ctx.setLineDash(pending ? [6, 4] : []);
      ctx.lineWidth = sel ? 2.5 : 1.8;
      ctx.strokeStyle = col;
      ctx.stroke();
      ctx.setLineDash([]);
    }
    // tags
    if (this.showTags) {
      ctx.font = "600 11px Inter, system-ui, sans-serif";
      ctx.textBaseline = "middle";
      for (const a of this.anns) {
        const l = this.label(a.label_id); if (!l) continue;
        const pending = a.source === "ai" && !a.reviewed;
        const text = l.name + (pending && a.score != null ? ` ${a.score.toFixed(2)}` : "");
        const [x, y] = this.toScr([a.bbox[0], a.bbox[1]]);
        const w = ctx.measureText(text).width + 8;
        const ty = y > 16 ? y - 16 : y;
        ctx.fillStyle = l.color; ctx.globalAlpha = pending ? 0.75 : 0.95;
        ctx.fillRect(x, ty, w, 16); ctx.globalAlpha = 1;
        ctx.fillStyle = "#0b0c0e"; ctx.fillText(text, x + 4, ty + 8);
      }
    }
    // handles of selected
    const sel = this.sel();
    if (sel && this.tool === "select") {
      for (const hd of this.handles(sel)) {
        const [x, y] = this.toScr(hd.p);
        ctx.beginPath();
        if (hd.type === "mid") ctx.arc(x, y, 3, 0, Math.PI * 2); else ctx.rect(x - 4, y - 4, 8, 8);
        ctx.fillStyle = hd.type === "mid" ? "rgba(255,255,255,.55)" : "#fff"; ctx.fill();
        ctx.lineWidth = 1; ctx.strokeStyle = "#000"; ctx.stroke();
      }
    }
    const col = this.label(this.activeLabelId)?.color || "#fff";
    // box being drawn / magic box
    const d = this.drag;
    if (d && (d.mode === "draw-box" || (d.mode === "magic" && Math.hypot(d.cur[0] - d.start[0], d.cur[1] - d.start[1]) * s > 5))) {
      const [x0, y0] = this.toScr(d.start), [x1, y1] = this.toScr(d.cur);
      ctx.setLineDash(d.mode === "magic" ? [5, 4] : []);
      ctx.strokeStyle = d.mode === "magic" ? "#fff" : col; ctx.lineWidth = 2;
      ctx.strokeRect(x0, y0, x1 - x0, y1 - y0); ctx.setLineDash([]);
    }
    // polygon in progress
    if (this.poly) {
      ctx.beginPath();
      this.poly.forEach((p, i) => { const [x, y] = this.toScr(p); i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); });
      if (this.mouse) { const [x, y] = this.toScr(this.mouse); ctx.lineTo(x, y); }
      ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke();
      this.poly.forEach((p, i) => {
        const [x, y] = this.toScr(p);
        ctx.beginPath(); ctx.arc(x, y, i === 0 ? 5 : 3.5, 0, Math.PI * 2);
        ctx.fillStyle = i === 0 ? col : "#fff"; ctx.fill(); ctx.strokeStyle = "#000"; ctx.lineWidth = 1; ctx.stroke();
      });
    }
    // magic preview
    if (this.magic) {
      const m = this.magic;
      if (m.result) {
        path(m.result.points);
        ctx.fillStyle = col + "50"; ctx.fill();
        ctx.setLineDash([5, 3]); ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; ctx.stroke(); ctx.setLineDash([]);
      }
      if (m.box) {
        const [x0, y0] = this.toScr([m.box[0], m.box[1]]);
        ctx.setLineDash([4, 4]); ctx.strokeStyle = "rgba(255,255,255,.7)"; ctx.lineWidth = 1;
        ctx.strokeRect(x0, y0, m.box[2] * s, m.box[3] * s); ctx.setLineDash([]);
      }
      m.points.forEach((p, i) => {
        const [x, y] = this.toScr(p);
        ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2);
        ctx.fillStyle = m.labels[i] ? "#3ccf8e" : "#ef5a5a"; ctx.fill();
        ctx.strokeStyle = "#fff"; ctx.lineWidth = 1.5; ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.font = "bold 11px system-ui"; ctx.textAlign = "center";
        ctx.fillText(m.labels[i] ? "+" : "−", x, y + 0.5); ctx.textAlign = "start";
      });
    }
  }
}
