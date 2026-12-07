"""Boot one runtime per market (India + US)."""
import json
import threading
import time

from markets.clock import Clock
from markets.profiles import PROFILES
from markets.swing_summary import make_swing, start_swing_scan

from sm import feed as F_in
from sx import live as L_in
from sx import market as M_in
from sx import news as N_in
from sx import universe as U_in

from us import feed as F_us
from us import live as L_us
from us import news as N_us
from us import universe as U_us

from lab import live as LV_in
from lab import swing_live as SW_in
from lab import research as RS_in
from lab import research_us as RS_us

MARKETS = {}


def list_markets():
    return [{"id": p["id"], "label": p["label"], "benchmark": p["benchmark"]} for p in PROFILES.values()]


def get_market(mid):
    mid = (mid or "in").lower()
    return MARKETS.get(mid) or MARKETS["in"]


def _boot_in(log):
    prof = PROFILES["in"]
    rt = {"profile": prof, "M": M_in, "U": U_in, "L": L_in, "F": F_in, "N": N_in,
          "RS": RS_in, "LV": LV_in, "SW": SW_in, "cache": {}, "warm": {}}
    U_in.U["list"] = U_in.nifty500()
    if U_in.CLS.exists():
        U_in.U["cls"] = json.loads(U_in.CLS.read_text())
    threading.Thread(target=L_in.run, kwargs={"log": log}, daemon=True, name="live-in").start()
    threading.Thread(target=F_in.run, kwargs={"log": log}, daemon=True, name="feed-in").start()
    threading.Thread(target=LV_in.run, kwargs={"log": log}, daemon=True, name="lab-live-in").start()
    threading.Thread(target=SW_in.run, kwargs={"log": log}, daemon=True, name="swing-in").start()

    def slow():
        while True:
            try:
                U_in.build_classification(log)
                U_in.build_history(log)
            except Exception as e:
                log(f"universe in: {e}")
            time.sleep(3600)
    threading.Thread(target=slow, daemon=True, name="univ-in").start()
    MARKETS["in"] = rt


def _boot_us(log):
    prof = PROFILES["us"]
    clk = Clock(prof["tz"], prof["data_dir"], open_hm=prof["session"][0], close_hm=prof["session"][1],
                extended=prof.get("session_extended"))
    U_us.bind(prof, clk)
    L_us.bind(prof, clk)
    F_us.bind(prof, clk)
    from markets.feeds import us_feed_provider
    feed = us_feed_provider(prof, clk)
    log(f"US quotes: {feed.name}")
    if feed.name == "alpaca":
        st = feed.verify_paper_account()
        if st:
            log(f"Alpaca paper trading API OK ({feed.paper_base})")
        else:
            log("Alpaca market data: set paper keys in APCA_API_KEY_ID / APCA_API_SECRET_KEY")
    N_us.bind(prof, clk)
    rt = {"profile": prof, "M": clk, "U": U_us, "L": L_us, "F": F_us, "N": N_us,
          "RS": RS_us, "LV": None, "SW": make_swing(prof), "cache": {}, "warm": {}}
    try:
        U_us.U["list"] = U_us.sp500()
    except Exception as e:
        log(f"US universe list: {e}")
        U_us.U["list"] = {}
    if U_us.CLS.exists():
        U_us.U["cls"] = json.loads(U_us.CLS.read_text())
    U_us.apply_extras(log)
    threading.Thread(target=L_us.run, kwargs={"log": log}, daemon=True, name="live-us").start()
    threading.Thread(target=F_us.run, kwargs={"log": log}, daemon=True, name="feed-us").start()

    def init_us():
        try:
            if not U_us.U["list"]:
                U_us.U["list"] = U_us.sp500()
                log(f"US: {len(U_us.U['list'])} S&P 500 symbols")
            U_us.build_classification(log)
            U_us.build_history(log)
        except Exception as e:
            log(f"US init: {e}")

    threading.Thread(target=init_us, daemon=True, name="init-us").start()
    start_swing_scan(prof, log)

    def slow():
        while True:
            try:
                if not U_us.U["list"]:
                    U_us.U["list"] = U_us.sp500()
                U_us.build_classification(log)
                U_us.build_history(log)
            except Exception as e:
                log(f"universe us: {e}")
            time.sleep(3600)
    threading.Thread(target=slow, daemon=True, name="univ-us").start()
    MARKETS["us"] = rt


def boot_all(log=print):
    _boot_in(log)
    _boot_us(log)
    from lab.bootstrap import start_warm_all
    start_warm_all(log)
    log(f"Markets ready: {', '.join(MARKETS)}")