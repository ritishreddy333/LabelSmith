"""Runtime configuration, read from environment variables (see docker-compose.yml)."""
import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", Path(__file__).resolve().parent.parent / "data"))
DB_PATH = DATA_DIR / "labelsmith.sqlite3"
IMAGES_DIR = DATA_DIR / "images"
THUMBS_DIR = DATA_DIR / "thumbs"

# "real" runs the pretrained models in-process; "mock" is a deterministic stand-in used by
# the automated tests (no model download). It is never the default.
AI_BACKEND = os.environ.get("AI_BACKEND", "real").lower()
DETECTOR_MODEL = os.environ.get("DETECTOR_MODEL", "google/owlv2-base-patch16-ensemble")
SAM_MODEL = os.environ.get("SAM_MODEL", "facebook/sam-vit-base")
DEVICE = os.environ.get("DEVICE", "auto")  # auto | cpu | cuda
TORCH_THREADS = int(os.environ.get("TORCH_THREADS", "0"))  # 0 = torch default

# Predictions below this score are not stored at all. A low floor is needed so that
# mAP (which integrates over all score thresholds) can be computed afterwards.
PREDICTION_FLOOR = float(os.environ.get("PREDICTION_FLOOR", "0.02"))
# Nested-duplicate suppression: drop a box that lies >= this share inside a better box of the same label
CONTAIN_THR = float(os.environ.get("CONTAIN_THR", "0.8"))
MAX_DETECTIONS = int(os.environ.get("MAX_DETECTIONS", "100"))
MAX_EXEMPLARS_PER_LABEL = int(os.environ.get("MAX_EXEMPLARS_PER_LABEL", "32"))
# Adaptive few-shot: a label keeps using text only if, on the corrected images, the text prompt
# alone already found at least this share of its objects (measured on >= ADAPTIVE_MIN_OBJECTS).
# v4: 1 (was 2), so a label whose prompt found its first corrected object stays on text instead
# of trusting a classifier trained on a single example.
ADAPTIVE_TEXT_RECALL = float(os.environ.get("ADAPTIVE_TEXT_RECALL", "0.5"))
ADAPTIVE_MIN_OBJECTS = int(os.environ.get("ADAPTIVE_MIN_OBJECTS", "1"))
# v4 few-shot extras (set to 0 to reproduce v3): badly placed boxes as background, box-quality head
FEWSHOT_LOOSE = os.environ.get("FEWSHOT_LOOSE", "1") == "1"
FEWSHOT_QUALITY = os.environ.get("FEWSHOT_QUALITY", "1") == "1"
FEWSHOT_QUALITY_MODE = os.environ.get("FEWSHOT_QUALITY_MODE", "rank")   # rank | score

DEFAULT_SETTINGS = {
    "threshold": 0.25,         # score at which AI suggestions are shown / pre-accepted
    "ai_polygons": False,      # refine AI boxes into SAM polygons
    "use_exemplars": True,     # use corrected annotations as visual examples (few-shot)
    "manual_baseline": False,  # disable all AI in the UI (for timing the manual baseline)
    "smart_order": False,      # active learning: "Done & next" opens the image the AI is least sure about
}

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff", ".gif"}


def ensure_dirs():
    for d in (DATA_DIR, IMAGES_DIR, THUMBS_DIR):
        d.mkdir(parents=True, exist_ok=True)
