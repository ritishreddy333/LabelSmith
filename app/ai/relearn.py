"""Recompute the few-shot training samples of every finished image of a project, e.g. after an
update of the sample format (v4 adds loose-box negatives and box-quality targets):

  docker compose exec app python -m app.ai.relearn --project 2
"""
from __future__ import annotations

import argparse

from .. import db
from . import exemplars


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", type=int, required=True)
    a = ap.parse_args(argv)
    db.init_db()
    with db.tx() as c:
        p = db.get_project(c, a.project)
        if not p:
            raise SystemExit(f"no project {a.project}")
        if p["settings"].get("manual_baseline"):
            raise SystemExit("project is in manual-baseline mode; switch it off first")
        ids = [r["id"] for r in c.execute("SELECT id FROM images WHERE project_id=? AND status='done' ORDER BY id",
                                          (a.project,))]
    from .service import AIService
    svc = AIService()
    svc.start(blocking=True)
    if svc.state != "ready":
        raise SystemExit(f"AI failed to load: {svc.message}")
    total = 0
    for n, iid in enumerate(ids, 1):
        total += exemplars.refresh_image(svc, iid)
        print(f"  {n}/{len(ids)} images, {total} objects")
    print(f"done: few-shot samples of {len(ids)} images recomputed")


if __name__ == "__main__":
    main()
