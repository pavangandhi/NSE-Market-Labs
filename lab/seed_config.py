"""Create data/us config files on first install (repo ships templates under config/)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config" / "us"
DATA = ROOT / "data"
DATA_US = DATA / "us"


def _copy_if_missing(name: str, log=print):
    src = CFG / name
    if not src.exists():
        alt = CFG / f"{name}.example"
        src = alt if alt.exists() else src
    if not src.exists():
        return
    dst = DATA_US / name
    if dst.exists():
        return
    DATA_US.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    log(f"  created {dst.relative_to(ROOT)}")


def seed_us(log=print):
    if not CFG.is_dir():
        log("  (no config/us templates)")
        return
    for name in ("feed.json", "extras.json", "watchlist.json"):
        _copy_if_missing(name, log=log)


def main():
    seed_us()
    print("Config OK.")


if __name__ == "__main__":
    main()