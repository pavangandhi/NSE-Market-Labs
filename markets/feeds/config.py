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
    if os.environ.get("ML_ALPACA_DATA_URL"):
        cfg["alpaca_data_url"] = os.environ["ML_ALPACA_DATA_URL"].strip().rstrip("/")
    if os.environ.get("ML_ALPACA_PAPER_URL"):
        cfg["alpaca_paper_url"] = os.environ["ML_ALPACA_PAPER_URL"].strip().rstrip("/")
    if os.environ.get("ML_ALPACA_FEED"):
        cfg["alpaca_feed"] = os.environ["ML_ALPACA_FEED"].strip().lower()
    kid = os.environ.get("APCA_API_KEY_ID") or os.environ.get("ALPACA_API_KEY_ID")
    sec = os.environ.get("APCA_API_SECRET_KEY") or os.environ.get("ALPACA_API_SECRET_KEY")
    if kid:
        cfg["alpaca_key_id"] = kid.strip()
    if sec:
        cfg["alpaca_secret_key"] = sec.strip()
    return cfg