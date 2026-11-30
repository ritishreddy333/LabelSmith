// Router + project list + project page. The annotation editor lives in editor.js.
import { api } from "./api.js";
import { h, toast, setCrumbs, fmtSecs, lineChart, barChart } from "./ui.js";
import { mountEditor } from "./editor.js";

const root = document.getElementById("app");
let cleanup = null;
export const aiState = { status: { state: "loading" } };

// ------------------------------------------------------------------ AI status pill
async function pollAI() {
  try {
    aiState.status = await api.get("/api/ai/status");
  } catch { aiState.status = { state: "error", message: "server unreachable" }; }
  const s = aiState.status, el = document.getElementById("ai-status");
  el.className = "pill " + s.state;
  const short = (s.detector || "").split("/").pop();
  el.textContent = s.state === "ready" ? `AI ready · ${short} · ${s.device}` :
    s.state === "loading" ? "AI loading…" : s.state === "error" ? "AI unavailable" : "AI " + s.state;
  el.title = s.message || "";
  dispatchEvent(new CustomEvent("ai-status", { detail: s }));
  setTimeout(pollAI, s.state === "ready" || s.state === "error" ? 30000 : 2500);
}
pollAI();

// ------------------------------------------------------------------ router
async function route() {
  if (cleanup) { try { await cleanup(); } catch {} cleanup = null; }
  root.replaceChildren();
  const hash = location.hash || "#/";
  let m;
  try {
    if ((m = hash.match(/^#\/p\/(\d+)/))) await projectView(+m[1]);
    else if ((m = hash.match(/^#\/a\/(\d+)/))) cleanup = await mountEditor(root, +m[1], aiState);
    else await projectsView();
  } catch (e) {
    root.append(h("div", { class: "page" }, h("div", { class: "empty" }, "Error: " + e.message)));
  }
}
addEventListener("hashchange", route);
route();

// ------------------------------------------------------------------ projects list
async function projectsView() {
  setCrumbs([{ text: "Projects" }]);
  const projects = await api.get("/api/projects");
  const name = h("input", { type: "text", placeholder: "Project name, e.g. Retail shelf products" });
  const desc = h("input", { type: "text", placeholder: "Description (optional)" });
  const labels = h("input", { type: "text", placeholder: "Initial labels, comma separated (you can change them later)" });
  const create = async (e) => {
    e.preventDefault();
    if (!name.value.trim()) return name.focus();
    const ls = labels.value.split(",").map((s) => s.trim()).filter(Boolean).map((n) => ({ name: n }));
    try {
      const p = await api.post("/api/projects", { name: name.value.trim(), description: desc.value, labels: ls });
      location.hash = `#/p/${p.id}`;
    } catch (err) { toast(err.message, true); }
  };
  const list = projects.length ? h("div", { class: "projects" }, projects.map((p) => {
    const done = p.image_counts.done || 0;
    return h("a", { class: "pcard", href: `#/p/${p.id}` },
      h("div", { class: "cover", style: p.cover_image_id ? { backgroundImage: `url(/api/images/${p.cover_image_id}/thumb)` } : {} },
        p.cover_image_id ? "" : "no images yet"),
      h("div", { class: "body" },
        h("div", { class: "name" }, p.name),
        h("div", { class: "muted small" }, `${p.n_images} images · ${done} done`),
        h("div", { class: "progress" }, h("div", { style: { width: p.n_images ? `${(100 * done) / p.n_images}%` : "0" } }))));
  })) : h("div", { class: "empty" }, "No projects yet — create one above. Any image domain works: photos, medical scans, documents, products, aerial images…");

  root.append(h("div", { class: "page stack", style: { gap: "20px" } },
    h("div", {}, h("h1", {}, "Projects"), h("div", { class: "muted" }, "Each project has its own images and its own label set.")),
    h("form", { class: "card stack", onsubmit: create },
      h("h2", {}, "New project"), name, desc, labels,
      h("div", {}, h("button", { class: "btn primary", type: "submit" }, "Create project"))),
    list));
}

// ------------------------------------------------------------------ project page
async function projectView(pid) {
  let p = await api.get(`/api/projects/${pid}`);
  setCrumbs([{ text: "Projects", href: "#/" }, { text: p.name }]);
  let filter = "all";

  const labelsBox = h("div");
  const thumbs = h("div", { class: "thumbs" });
  const tabs = h("div", { class: "tabs" });
  const statsBox = h("div", { class: "kv" });
  const learnBox = h("div", { class: "card", hidden: true });
  const jobBox = h("div", { class: "small muted" });

  async function reloadProject() { p = await api.get(`/api/projects/${pid}`); renderLabels(); }

  // ---- labels (user-defined; nothing is hard-coded)
  function renderLabels() {
    labelsBox.replaceChildren(...p.labels.map((l) => {
      const color = h("input", { type: "color", value: l.color, title: "Colour",
        onchange: (e) => api.patch(`/api/labels/${l.id}`, { color: e.target.value }) });
      const name = h("input", { type: "text", value: l.name,
        onchange: async (e) => { try { await api.patch(`/api/labels/${l.id}`, { name: e.target.value }); } catch (err) { toast(err.message, true); e.target.value = l.name; } } });
      const prompt = h("input", { type: "text", class: "prompt", value: l.prompt || "",
        placeholder: "AI prompt (optional): e.g. red blood cell, erythrocyte",
        title: "What the AI searches for. Comma-separated synonyms. Empty = use the label name.",
        onchange: (e) => api.patch(`/api/labels/${l.id}`, { prompt: e.target.value }) });
      const del = h("button", { class: "x", title: "Delete label and its annotations", onclick: async () => {
        if (!confirm(`Delete label "${l.name}" and its ${l.n_annotations} annotations?`)) return;
        await api.del(`/api/labels/${l.id}`); reloadProject();
      } }, "×");
      return h("div", { class: "label-row" }, color, name, del, prompt,
        h("div", { class: "meta", style: { gridColumn: "2/4" } },
          `${l.n_annotations} annotations · AI learned from ${l.n_exemplars} corrected objects`,
          l.ai_mode ? h("div", {}, l.ai_mode === "text"
            ? `AI mode: text prompt (it found ${Math.round(l.text_recall * 100)}% of your objects)`
            : `AI mode: few-shot (text prompt found only ${Math.round(l.text_recall * 100)}%)`) : null));
    }));
    if (!p.labels.length) labelsBox.append(h("div", { class: "muted small" }, "No labels yet. Add the classes you want to annotate."));
  }
  const newLabel = h("input", { type: "text", placeholder: "New label name" });
  const addLabel = async (e) => {
    e.preventDefault();
    const names = newLabel.value.split(",").map((s) => s.trim()).filter(Boolean);
    for (const n of names) { try { await api.post(`/api/projects/${pid}/labels`, { name: n }); } catch (err) { toast(err.message, true); } }
    newLabel.value = ""; reloadProject();
  };

  // ---- settings
  const s = p.settings;
  const thrVal = h("span", { class: "mono" }, s.threshold.toFixed(2));
  const setting = (k, v) => api.patch(`/api/projects/${pid}`, { settings: { [k]: v } }).then((r) => (p.settings = r.settings));
  const settingsBox = h("div", { class: "stack" },
    h("div", {}, h("div", { class: "row", style: { justifyContent: "space-between" } }, h("span", {}, "Confidence threshold"), thrVal),
      h("input", { type: "range", min: 0.02, max: 0.9, step: 0.01, value: s.threshold,
        oninput: (e) => (thrVal.textContent = (+e.target.value).toFixed(2)), onchange: (e) => setting("threshold", +e.target.value) })),
    check("AI outputs polygons (box → SAM mask)", s.ai_polygons, (v) => setting("ai_polygons", v)),
    check("Learn from my corrections (few-shot)", s.use_exemplars, (v) => setting("use_exemplars", v)),
    check("Manual baseline mode (AI off, for timing)", s.manual_baseline, (v) => setting("manual_baseline", v)),
    check("Smart order: next = image the AI is least sure about", s.smart_order, (v) => setting("smart_order", v)));

  // ---- upload
  const fileInput = h("input", { type: "file", multiple: true, accept: "image/*,.tif,.tiff", hidden: true,
    onchange: (e) => doUpload([...e.target.files]) });
  const drop = h("div", { class: "dropzone", onclick: () => fileInput.click() },
    h("div", {}, h("b", {}, "Drop images here"), " or click to choose"),
    h("div", { class: "small" }, "JPG · PNG · WEBP · BMP · TIFF (incl. 16-bit) — any domain"));
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (e) => { e.preventDefault(); drop.classList.remove("over"); doUpload([...e.dataTransfer.files]); });
  async function doUpload(files) {
    if (!files.length) return;
    const info = drop.querySelector(".small");
    const r = await api.upload(pid, files, (d, n) => (info.textContent = `Uploading ${d}/${n}…`));
    info.textContent = `${r.created.length} uploaded` + (r.errors.length ? `, ${r.errors.length} skipped` : "");
    if (r.errors.length) toast(r.errors.map((e) => `${e.file}: ${e.error}`).join("; "), true, 6000);
    loadImages();
  }

  // ---- batch AI
  const batchBtn = h("button", { class: "btn", onclick: async () => {
    try {
      const job = await api.post(`/api/projects/${pid}/predict-all`, { only_new: true });
      batchBtn.disabled = true;
      const poll = async () => {
        const j = await api.get(`/api/jobs/${job.id}`);
        jobBox.textContent = `AI pre-annotation: ${j.done}/${j.total} ${j.status}${j.failed ? ` (${j.failed} failed)` : ""}`;
        if (j.status === "done" || j.status === "error") { batchBtn.disabled = false; loadImages(); if (j.error) toast(j.error, true); }
        else { if (j.done % 3 === 0) loadImages(); setTimeout(poll, 1200); }
      };
      poll();
    } catch (e) { toast(e.message, true); }
  } }, "✦ Pre-annotate all new images");

  // ---- export
  const fmt = h("select", {},
    h("option", { value: "coco" }, "COCO (JSON, boxes + polygons)"),
    h("option", { value: "yolo" }, "YOLO detection (txt)"),
    h("option", { value: "yolo-seg" }, "YOLO segmentation (txt)"),
    h("option", { value: "voc" }, "Pascal VOC (XML)"));
  const onlyDone = h("input", { type: "checkbox", checked: true });
  const exportBox = h("div", { class: "stack" }, fmt,
    h("label", { class: "check" }, onlyDone, "Only images marked done"),
    h("button", { class: "btn primary", onclick: () => {
      location.href = `/api/projects/${pid}/export?format=${fmt.value}&only_done=${onlyDone.checked ? 1 : 0}`;
    } }, "Download dataset (.zip incl. images)"));

  // ---- images
  let images = [];
  async function loadImages() {
    images = await api.get(`/api/projects/${pid}/images`);
    renderTabs(); renderThumbs(); loadStats(); loadLearning();
  }
  async function loadLearning() {
    const lc = await api.get(`/api/projects/${pid}/learning`);
    const pts = lc.points;
    if (!pts.length) { learnBox.hidden = true; return; }
    learnBox.hidden = false;
    const roll = (vals, k = 3) => vals.map((v, i) => {
      if (v == null) return null;
      const win = vals.slice(Math.max(0, i - k + 1), i + 1).filter((v) => v != null);
      return win.length ? win.reduce((a, b) => a + b, 0) / win.length : null;
    });
    const rec = pts.map((p) => p.recall), prec = pts.map((p) => p.precision);
    const aiPts = pts.filter((p) => p.ai_used && p.sec_per_object), manPts = pts.filter((p) => !p.ai_used && p.sec_per_object);
    const avg = (a) => (a.length ? a.reduce((s, p) => s + p.sec_per_object, 0) / a.length : null);
    const first = pts.filter((p) => p.f1 != null).slice(0, 5), last = pts.filter((p) => p.f1 != null).slice(-5);
    const mean = (a, k) => (a.length ? a.reduce((s, p) => s + (p[k] || 0), 0) / a.length : null);
    const legend = (items) => h("div", { class: "row wrap small muted", style: { gap: "14px" } },
      items.map(([c, t]) => h("span", { class: "row", style: { gap: "6px" } }, h("span", { style: { width: "12px", height: "3px", background: c, display: "inline-block" } }), t)));
    learnBox.replaceChildren(
      h("h2", {}, "AI learning curve"),
      h("div", { class: "small muted", style: { marginBottom: "6px" } },
        `Quality of the AI's suggestions (score ≥ ${lc.threshold.toFixed(2)}) on each finished image, in the order you finished them. ` +
        "It improves as the AI learns from your corrections. Grey columns = manual baseline (AI off)."),
      legend([["#3ccf8e", "found (recall)"], ["#5aa9ef", "correct (precision)"], ["#f5a524", "F1, 3-image average"]]),
      lineChart([
        { name: "recall", color: "#3ccf8e", values: rec, width: 1.5, opacity: 0.8 },
        { name: "precision", color: "#5aa9ef", values: prec, width: 1.5, opacity: 0.8 },
        { name: "F1 (avg of 3)", color: "#f5a524", values: roll(pts.map((p) => p.f1)), width: 3, noDots: true },
      ], { shade: pts.map((p) => !p.ai_used) }),
      first.length && last.length && pts.length >= 6 ? h("div", { class: "small", style: { margin: "4px 0 12px" } },
        `First 5 AI images: F1 ${mean(first, "f1").toFixed(2)} → last 5: F1 ${mean(last, "f1").toFixed(2)}`) : h("div", { style: { height: "10px" } }),
      h("h2", {}, "Seconds per object"),
      legend([["#f5a524", `AI-assisted (avg ${avg(aiPts) == null ? "–" : avg(aiPts).toFixed(1) + " s"})`],
        ["#8b929e", `manual (avg ${avg(manPts) == null ? "–" : avg(manPts).toFixed(1) + " s"})`]]),
      barChart(pts.map((p) => ({ value: p.sec_per_object, color: p.ai_used ? "#f5a524" : "#8b929e",
        title: `${p.name}: ${p.objects} objects, ${p.seconds} s (${p.ai_used ? "AI" : "manual"})` }))));
  }
  function renderTabs() {
    const c = { all: images.length };
    images.forEach((i) => (c[i.status] = (c[i.status] || 0) + 1));
    tabs.replaceChildren(...["all", "new", "predicted", "in_progress", "done"].map((k) =>
      h("button", { class: filter === k ? "on" : "", onclick: () => { filter = k; renderTabs(); renderThumbs(); } },
        `${k.replace("_", " ")} ${c[k] || 0}`)));
  }
  function renderThumbs() {
    const list = images.filter((i) => filter === "all" || i.status === filter);
    if (!list.length) { thumbs.replaceChildren(h("div", { class: "empty", style: { gridColumn: "1/-1" } }, images.length ? "Nothing here." : "Upload images to start.")); return; }
    thumbs.replaceChildren(...list.map((im) => h("div", { class: "thumb", title: im.original_name, onclick: () => (location.hash = `#/a/${im.id}`) },
      h("img", { src: `/api/images/${im.id}/thumb`, loading: "lazy", alt: im.original_name }),
      h("span", { class: `badge ${im.status}` }, im.status.replace("_", " ")),
      h("span", { class: "count" }, `${im.n_annotations}`),
      h("button", { class: "btn sm danger del", title: "Delete image", onclick: async (e) => {
        e.stopPropagation(); if (!confirm("Delete this image and its annotations?")) return;
        await api.del(`/api/images/${im.id}`); loadImages();
      } }, "×"))));
  }
  async function loadStats() {
    const st = await api.get(`/api/projects/${pid}/stats`);
    const t = st.timing, a = st.annotations_in_done_images;
    const rows = [
      ["AI suggestions kept unchanged", a.ai_unchanged], ["AI suggestions corrected", a.ai_edited],
      ["Drawn by hand / SAM", `${a.manual} / ${a.sam || 0}`],
      ["Acceptance rate (unchanged)", st.ai_acceptance_unchanged == null ? "–" : `${Math.round(st.ai_acceptance_unchanged * 100)}%`],
      ["Time / object, AI-assisted", t.ai ? fmtSecs(t.ai.sec_per_object) : "–"],
      ["Time / object, manual", t.manual ? fmtSecs(t.manual.sec_per_object) : "–"],
      ["Speed-up", st.speedup_per_object ? `${st.speedup_per_object}×` : "–"],
    ];
    statsBox.replaceChildren(...rows.flatMap(([k, v]) => [h("span", { class: "muted" }, k), h("span", { class: "v" }, String(v))]));
  }

  const firstOpen = () => {
    const next = images.find((i) => i.status !== "done") || images[0];
    if (next) location.hash = `#/a/${next.id}`;
  };

  const title = h("input", { type: "text", value: p.name, style: { fontSize: "20px", fontWeight: 700, background: "transparent", border: "1px solid transparent", padding: "2px 4px" },
    onchange: async (e) => { await api.patch(`/api/projects/${pid}`, { name: e.target.value }); setCrumbs([{ text: "Projects", href: "#/" }, { text: e.target.value }]); } });

  root.append(h("div", { class: "page stack", style: { gap: "18px" } },
    h("div", { class: "row" }, h("div", { style: { flex: 1 } }, title, h("div", { class: "muted small", style: { paddingLeft: "6px" } }, p.description || "")),
      h("button", { class: "btn primary", onclick: firstOpen }, "Start annotating →"),
      h("button", { class: "btn danger", onclick: async () => {
        if (!confirm(`Delete project "${p.name}" with all images and annotations?`)) return;
        await api.del(`/api/projects/${pid}`); location.hash = "#/";
      } }, "Delete")),
    h("div", { class: "grid2" },
      h("div", { class: "stack", style: { gap: "16px" } },
        h("div", { class: "card" }, h("h2", {}, "Labels"), labelsBox,
          h("form", { class: "row", style: { marginTop: "10px" }, onsubmit: addLabel }, newLabel, h("button", { class: "btn", type: "submit" }, "Add"))),
        h("div", { class: "card" }, h("h2", {}, "AI settings"), settingsBox),
        h("div", { class: "card" }, h("h2", {}, "Effort so far"), statsBox),
        h("div", { class: "card" }, h("h2", {}, "Export"), exportBox)),
      h("div", { class: "stack", style: { gap: "12px" } },
        learnBox, drop, fileInput,
        h("div", { class: "row wrap", style: { justifyContent: "space-between" } }, tabs, h("div", { class: "row" }, jobBox, batchBtn)),
        thumbs))));
  renderLabels();
  loadImages();
}

function check(text, value, onchange) {
  return h("label", { class: "check" }, h("input", { type: "checkbox", checked: value, onchange: (e) => onchange(e.target.checked) }), text);
}
