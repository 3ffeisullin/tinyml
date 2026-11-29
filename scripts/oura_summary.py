"""One JSON summary of the stored Oura data, for slides and graphics.

Reads only the already-pulled files in data/oura/live/ (no API call) and writes the summary under
data/oura/ (git-ignored: it is Farid's own data). Pull first if last night is missing.

    .\\venv\\Scripts\\python.exe -m hub.oura_app pull          # optional: fetch the newest night
    .\\venv\\Scripts\\python.exe scripts\\oura_summary.py        # -> data/oura/oura_summary_<latest morning>.json

Nights: one per morning (the longest long_sleep period; naps and rest periods are left out), oldest first.
Days: one per date found in daily_activity / daily_stress / daily_cardiovascular_age / daily_resilience.
`last_night_detail` covers --morning (default: the latest night). Anything not stored is null; nothing is
estimated. Minutes are rounded to 0.5. Hypnogram codes: 1 deep, 2 light, 3 REM, 4 awake.
"""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE = ROOT / "data" / "oura" / "live"
OUT_DIR = ROOT / "data" / "oura"


def load(live: Path, name: str) -> list:
    p = live / f"{name}.json"
    if not p.exists():
        return []
    j = json.loads(p.read_text(encoding="utf-8"))
    return list(j.values()) if isinstance(j, dict) else j


def by_day(recs: list) -> dict:
    return {r["day"]: r for r in recs}


def mins(sec):
    return None if sec is None else round(sec / 60 * 2) / 2


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def _tz(rec: dict) -> timezone:
    s = rec.get("utc_offset") or "+00:00"
    sign = -1 if s[0] == "-" else 1
    h, m = s[1:].split(":")
    return timezone(sign * timedelta(hours=int(h), minutes=int(m)))


def _local_hm(ts: str, tz: timezone) -> str:
    return _parse(ts).astimezone(tz).strftime("%H:%M")


def series(block, tz: timezone):
    """Oura's {timestamp, interval, items} block as [["HH:MM" local, value], ...]; None if not stored."""
    if not block:
        return None
    t0, step = _parse(block["timestamp"]).astimezone(tz), block["interval"]
    return [[(t0 + timedelta(seconds=i * step)).strftime("%H:%M"), v] for i, v in enumerate(block["items"])]


def main_nights(sleep: list) -> dict:
    """The longest long_sleep period per morning date."""
    main = {}
    for r in sleep:
        if r.get("type") != "long_sleep":
            continue
        if r["day"] not in main or (r.get("total_sleep_duration") or 0) > (main[r["day"]].get("total_sleep_duration") or 0):
            main[r["day"]] = r
    return main


def build_summary(live: Path, morning: str | None = None) -> dict:
    main = main_nights(load(live, "sleep"))
    dsleep, dready, dact = (by_day(load(live, n)) for n in ("daily_sleep", "daily_readiness", "daily_activity"))
    dstress, dcva, dres, dspo2 = (by_day(load(live, n)) for n in
                                  ("daily_stress", "daily_cardiovascular_age", "daily_resilience", "daily_spo2"))

    nights = []
    for day in sorted(main):
        r, tz = main[day], _tz(main[day])
        ds, dr, da, sp = dsleep.get(day, {}), dready.get(day, {}), dact.get(day, {}), dspo2.get(day, {})
        nights.append({
            "morning": day,
            "bedtime_start_local": _local_hm(r["bedtime_start"], tz),
            "bedtime_end_local": _local_hm(r["bedtime_end"], tz),
            "minutes": {
                "in_bed": mins(r.get("time_in_bed")), "asleep": mins(r.get("total_sleep_duration")),
                "deep": mins(r.get("deep_sleep_duration")), "light": mins(r.get("light_sleep_duration")),
                "rem": mins(r.get("rem_sleep_duration")), "awake": mins(r.get("awake_time")),
                "latency": mins(r.get("latency")),
            },
            "efficiency_pct": r.get("efficiency"),
            "hr": {"lowest": r.get("lowest_heart_rate"), "average": r.get("average_heart_rate")},
            "hrv_avg_ms": r.get("average_hrv"),
            "breathing_rate": r.get("average_breath"),
            "restless_periods": r.get("restless_periods"),
            "temperature_deviation_c": (r.get("readiness") or {}).get("temperature_deviation",
                                                                      dr.get("temperature_deviation")),
            "spo2_avg_pct": (sp.get("spo2_percentage") or {}).get("average"),
            "breathing_disturbance_index": sp.get("breathing_disturbance_index"),
            "scores": {"sleep": ds.get("score"), "readiness": dr.get("score"), "activity": da.get("score")},
            "sleep_contributors": ds.get("contributors"),
            "readiness_contributors": dr.get("contributors"),
        })

    days = []
    for day in sorted(set(dact) | set(dstress) | set(dcva) | set(dres)):
        a, s = dact.get(day, {}), dstress.get(day, {})
        days.append({
            "day": day,
            "steps": a.get("steps"), "active_kcal": a.get("active_calories"), "total_kcal": a.get("total_calories"),
            "stress_high_min": mins(s.get("stress_high")), "recovery_high_min": mins(s.get("recovery_high")),
            "resilience_level": dres.get(day, {}).get("level"),
            "cardiovascular_age": dcva.get(day, {}).get("vascular_age"),
        })

    morning = morning or (max(main) if main else None)
    last, detail = main.get(morning), None
    if last:
        tz = _tz(last)
        detail = {
            "morning": morning,
            "hypnogram_5min": last.get("sleep_phase_5_min"),
            "hr_5min": series(last.get("heart_rate"), tz),
            "hrv_5min": series(last.get("hrv"), tz),
            "movement_30s": last.get("movement_30_sec"),
        }

    return {
        "generated": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "nights": nights,
        "days": days,
        "last_night_detail": detail,
        "collections_available": sorted(p.stem for p in live.glob("*.json")),
    }


def to_json(summary: dict) -> str:
    """Indented JSON with each [time, value] pair and each pair list kept compact."""
    s = json.dumps(summary, indent=1)
    s = re.sub(r'\[\s+("\d\d:\d\d"),\s+([^\s\]]+)\s+\]', r'[\1, \2]', s)
    return re.sub(r'(\["\d\d:\d\d", [^\]]+\]),\n\s+(?=\["\d\d:\d\d")', r'\1, ', s)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--morning", help="night for last_night_detail, YYYY-MM-DD (default: the latest)")
    ap.add_argument("--live", type=Path, default=LIVE, help="pulled Oura files (default: data/oura/live)")
    ap.add_argument("--out", type=Path, help="output file (default: data/oura/oura_summary_<morning>.json)")
    a = ap.parse_args()
    summary = build_summary(a.live, a.morning)
    if a.morning and not summary["last_night_detail"]:
        raise SystemExit(f"No night stored for the morning of {a.morning}: pull first (python -m hub.oura_app pull)")
    tag = (summary["last_night_detail"] or {}).get("morning") or "none"
    out = a.out or OUT_DIR / f"oura_summary_{tag}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_json(summary), encoding="utf-8")
    print(f"{out}  {out.stat().st_size:,} bytes; {len(summary['nights'])} nights, {len(summary['days'])} days; "
          f"detail for {tag}")


if __name__ == "__main__":
    main()
