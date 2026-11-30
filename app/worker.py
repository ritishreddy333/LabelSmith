"""One background worker thread for slow jobs (batch pre-annotation, exemplar extraction),
so the web server stays responsive. Model calls are additionally serialised by the AI lock."""
from __future__ import annotations

import logging
import queue
import threading
import traceback
import uuid

log = logging.getLogger("labelsmith.worker")

_q: "queue.Queue" = queue.Queue()
JOBS: dict[str, dict] = {}
_started = False


def _run():
    while True:
        jid, fn, args = _q.get()
        job = JOBS.get(jid)
        try:
            if job:
                job["status"] = "running"
            fn(job, *args)
            if job:
                job["status"] = "done"
        except Exception as e:
            log.error("job %s failed:\n%s", jid, traceback.format_exc())
            if job:
                job["status"], job["error"] = "error", f"{type(e).__name__}: {e}"
        finally:
            _q.task_done()


def start():
    global _started
    if not _started:
        threading.Thread(target=_run, daemon=True).start()
        _started = True


def submit(fn, *args, kind="job", track=True) -> str:
    start()
    jid = uuid.uuid4().hex[:12]
    if track:
        JOBS[jid] = {"id": jid, "kind": kind, "status": "queued", "done": 0, "total": 0, "error": None}
    _q.put((jid, fn, args))
    return jid


def wait_idle():
    _q.join()
