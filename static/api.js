// Thin wrapper around fetch for the JSON API.
async function request(method, url, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(body);
  }
  const r = await fetch(url, opt);
  const text = await r.text();
  let data = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = { error: text }; }
  if (!r.ok) {
    const e = new Error((data && data.error) || `${r.status} ${r.statusText}`);
    e.status = r.status;
    e.data = data;
    throw e;
  }
  return data;
}

export const api = {
  get: (u) => request("GET", u),
  post: (u, b) => request("POST", u, b ?? {}),
  put: (u, b) => request("PUT", u, b),
  patch: (u, b) => request("PATCH", u, b),
  del: (u) => request("DELETE", u),
  async upload(pid, files, onProgress) {
    // send in small batches so large folders don't hit request-size limits
    const batch = 8, created = [], errors = [];
    for (let i = 0; i < files.length; i += batch) {
      const fd = new FormData();
      files.slice(i, i + batch).forEach((f) => fd.append("files", f, f.name));
      const r = await fetch(`/api/projects/${pid}/images`, { method: "POST", body: fd });
      const d = await r.json().catch(() => ({}));
      created.push(...(d.created || []));
      errors.push(...(d.errors || []));
      onProgress && onProgress(Math.min(i + batch, files.length), files.length);
    }
    return { created, errors };
  },
};

// Interaction log (effort analysis). Batched; flushed with keepalive on page exit.
const queue = [];
export function logEvent(type, project_id, image_id, payload = {}) {
  queue.push({ type, project_id, image_id, payload, ts: Date.now() });
  if (queue.length > 50) flushEvents();
}
export function flushEvents(keepalive = false) {
  if (!queue.length) return;
  const events = queue.splice(0, queue.length);
  fetch("/api/events", {
    method: "POST", keepalive, headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ events }),
  }).catch(() => queue.unshift(...events));
}
setInterval(flushEvents, 4000);
addEventListener("pagehide", () => flushEvents(true));
