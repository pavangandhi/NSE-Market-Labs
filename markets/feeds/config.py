"""Optional US feed override: data/us/feed.json or ML_US_FEED / ML_TV_UDF_URL env."""
import json
import os
from pathlib import Path


def load_us_feed_config(data_dir: Path) -> dict:
    cfg = {}
    p = data_dir / "feed.json"
    if p.exists():
        try:
            cfg = json.loads(p.read_text())
        except Exception:
            pass
    if os.environ.get("ML_US_FEED"):
        cfg["us_feed"] = os.environ["ML_US_FEED"].strip().lower()
    if os.environ.get("ML_TV_UDF_URL"):
        cfg["tv_udf_url"] = os.environ["ML_TV_UDF_URL"].strip().rstrip("/")
    return cfg