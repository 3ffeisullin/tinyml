"""scripts/oura_summary.py on invented values (never data/)."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "oura_summary", Path(__file__).resolve().parents[1] / "scripts" / "oura_summary.py")
osum = importlib.util.module_from_spec(spec)
spec.loader.exec_module(osum)


def _write(d: Path, name: str, recs: list):
    (d / f"{name}.json").write_text(json.dumps({r["id"]: r for r in recs}), encoding="utf-8")


def _night(id_, day, total, typ="long_sleep"):
    return {"id": id_, "day": day, "type": typ, "utc_offset": "-06:00",
            "bedtime_start": f"{day}T03:00:00Z", "bedtime_end": f"{day}T12:00:00Z",
            "time_in_bed": 32400, "total_sleep_duration": total, "deep_sleep_duration": 1215,
            "light_sleep_duration": 15000, "rem_sleep_duration": 6000, "awake_time": 4000, "latency": 600,
            "efficiency": 80, "lowest_heart_rate": 45, "average_heart_rate": 50.5, "average_hrv": 55,
            "average_breath": 13.5, "restless_periods": 200, "readiness": {"temperature_deviation": -0.1},
            "sleep_phase_5_min": "4221", "movement_30_sec": "1121",
            "heart_rate": {"timestamp": f"{day}T03:00:00.000+00:00", "interval": 300, "items": [50.0, None]},
            "hrv": {"timestamp": f"{day}T03:00:00.000+00:00", "interval": 300, "items": [40.0, 41.0]}}


def test_summary_keeps_main_night_rounds_minutes_and_leaves_missing_null(tmp_path):
    _write(tmp_path, "sleep", [_night("a", "2026-01-02", 26000), _night("b", "2026-01-02", 1800, "sleep"),
                               _night("c", "2026-01-01", 25000)])
    _write(tmp_path, "daily_sleep", [{"id": "s", "day": "2026-01-02", "score": 77, "contributors": {"rem_sleep": 90}}])
    _write(tmp_path, "daily_stress", [{"id": "t", "day": "2026-01-02", "stress_high": 1830, "recovery_high": 0}])
    s = osum.build_summary(tmp_path)

    assert [n["morning"] for n in s["nights"]] == ["2026-01-01", "2026-01-02"]   # nap left out, oldest first
    n = s["nights"][1]
    assert n["minutes"]["deep"] == 20.0 and n["minutes"]["asleep"] == 433.5       # 1215 s, 26000 s -> 0.5 min steps
    assert n["bedtime_start_local"] == "21:00" and n["scores"] == {"sleep": 77, "readiness": None, "activity": None}
    assert n["spo2_avg_pct"] is None and n["breathing_disturbance_index"] is None
    assert s["days"] == [{"day": "2026-01-02", "steps": None, "active_kcal": None, "total_kcal": None,
                          "stress_high_min": 30.5, "recovery_high_min": 0.0, "resilience_level": None,
                          "cardiovascular_age": None}]
    d = s["last_night_detail"]
    assert d["morning"] == "2026-01-02" and d["hr_5min"] == [["21:00", 50.0], ["21:05", None]]
    assert s["collections_available"] == ["daily_sleep", "daily_stress", "sleep"]
    assert json.loads(osum.to_json(s)) == s                                       # compact layout is still valid JSON
