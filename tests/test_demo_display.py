"""The demo display's parser understands every line format firmware/eeg_node prints (task 7d)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from demo_display import STAGE_Y, STAGES, parse  # noqa: E402


def test_window_line():
    ev = parse("W 12 3.912 2.130 4.450 2.540 2.730 2.610 0.740 54.3 1.341 0.000")
    assert ev[0] == "win" and ev[1] == 12 and len(ev[2]) == 6
    assert ev[2][2] == 4.45 and ev[3] == 0.74 and ev[4] == 54.3 and ev[5] == 1.341 and ev[6] == 0


def test_out_feat_stat_lines():
    assert parse("OUT 3 N2 -86 -97 4 -108 -97") == ("out", 3, STAGES.index("N2"))
    ev = parse("FEAT 7 29 " + " ".join(["0.5"] * 30))
    assert ev[0] == "feat" and ev[1] == 7 and np.allclose(ev[2], 0.5) and len(ev[2]) == 30
    ev = parse("STAT samples 83751 rate 250.00 Hz missed 0 i2c_errors 0 queue_full 0 timeouts 0 epochs 11")
    assert ev == ("stat", {"samples": 83751, "rate": 250.0, "missed": 0, "i2c_errors": 0, "queue_full": 0})


def test_messages_and_noise():
    assert parse("FAKE PARITY PASS: 11 live windows vs Python")[0] == "msg"
    assert parse("ERR ADC not found at 0x48 (try LIVE FAKE)")[0] == "msg"
    assert parse("EPOCH 5 29") is None and parse("") is None and parse("W 1 2") is None
    assert parse("OUT 1 XX 1 2 3 4 5") is None


def test_hypnogram_rows_cover_every_stage():
    assert sorted(STAGE_Y) == list(range(len(STAGES))) and sorted(STAGE_Y.values()) == [0, 1, 2, 3, 4]


def test_replay_without_board_uses_final_stage(monkeypatch):
    """--port none plays the PC reference; it must unpack python_reference and show the stage after rule A2."""
    import queue
    import threading

    import numpy as np
    import replay_night as rn

    n = 3
    monkeypatch.setattr(rn, "prepare_night", lambda subject, max_epochs: (np.zeros(n * 7500, np.float32),
                                                                          np.array([2, 3, 3])))
    model, final = np.array([2, 2, 3]), np.array([2, 3, 3])
    monkeypatch.setattr(rn, "python_reference", lambda seg, m: (np.zeros((m, 30)), np.zeros((m, 5), int),
                                                                model, np.zeros(m, int), final))
    q = queue.Queue()
    import demo_display as dd
    dd.replay_source(q, threading.Event(), 20, n, "none", 0.0)
    events = [q.get() for _ in range(q.qsize())]
    assert [e[2] for e in events if e[0] == "out"] == final.tolist()
    assert events[-1][0] == "done"


def test_eyes_label():
    from demo_display import eyes_label
    assert eyes_label("fake", "ok", "closed") == "n/a (test source)"
    assert eyes_label("adc", "bad", "closed") == "–"
    assert eyes_label("adc", "none", "calibrating", 30) == "–"
    assert eyes_label("adc", "warn", "calibrating", 12.4) == "calibrating 12 s"
    assert eyes_label("adc", "ok", "open") == "open"
    assert eyes_label("adc", "warn", "closed") == "closed"
    assert eyes_label("adc", "ok", "unsure") == "–"
    assert eyes_label("adc", "ok", "calibrating", 0.0) == "calibrating…"


def test_live_view_eyes_field_and_switch():
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    def win(t, amp, ptp=80.0):         # alpha amplitude amp; delta scales with it (eyes closed raises both)
        lp = math.log10(amp * amp * 128.0)
        return ("win", float(t), [lp + 1.0, 3.5, lp, 3.2, 3.6, 2.9], 0.1, ptp, 0.001, 0.0)

    fig = plt.figure()
    v = dd.LiveView(fig, "adc", eyes=True)
    for t in range(1, 41):
        v.on(win(t, 3.0))
    for t in range(41, 56):
        v.on(win(t, 7.0))                                   # alpha and delta x2.3: eyes closed
    v.redraw()
    assert v.panel.vals["eyes"].get_text() == "closed"
    plt.close(fig)

    fig = plt.figure()
    v = dd.LiveView(fig, "fake", eyes=True)
    v.on(win(1, 3.0))
    v.redraw()
    assert v.panel.vals["eyes"].get_text() == "n/a (test source)"
    plt.close(fig)

    fig = plt.figure()
    v = dd.LiveView(fig, "adc", eyes=False)                 # --no-eyes: no field, no button; alpha in uV
    for t in range(1, 41):
        v.on(win(t, 3.0 * 1.14))
    v.redraw()
    assert "eyes" not in v.panel.vals and v.tone_button is None
    assert v.panel.vals["alpha"].get_text() == "3.0 µV  (1.0×)"
    plt.close(fig)


def test_eyes_tone_follows_closed_only_when_enabled():
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    calls = []
    tone = dd.EyesTone(play=calls.append)
    tone.update(True)
    assert calls == []                                      # off by default: no sound
    assert tone.toggle() is True
    tone.update(True)
    tone.update(True)
    tone.update(False)
    assert calls == [True, False]                           # starts once, stops once
    tone.update(True)
    tone.toggle()                                           # switching off stops a playing tone
    assert calls == [True, False, True, False]

    def win(t, amp):
        lp = math.log10(amp * amp * 128.0)
        return ("win", float(t), [lp + 1.0, 3.5, lp, 3.2, 3.6, 2.9], 0.1, 80.0, 0.001, 0.0)

    calls.clear()
    fig = plt.figure()
    v = dd.LiveView(fig, "adc", tone=dd.EyesTone(play=calls.append))   # default: eyes field on
    assert v.tone_button is not None and "eyes" in v.panel.vals
    v.toggle_tone()
    assert "on" in v.tone_button.label.get_text()
    for t in range(1, 41):
        v.on(win(t, 3.0))
    v.redraw()
    assert calls == []                                      # eyes open: silent
    for t in range(41, 60):
        v.on(win(t, 7.0))
    v.redraw()
    assert v.panel.vals["eyes"].get_text() == "closed" and calls == [True]
    plt.close(fig)

    fig = plt.figure()
    v = dd.LiveView(fig, "fake", tone=dd.EyesTone(play=None))
    assert v.tone_button is None                            # test source: no eyes, no tone
    plt.close(fig)


def test_band_checkboxes_hide_lines_and_refit():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    fig = plt.figure()
    v = dd.LiveView(fig, "adc")
    for t in range(1, 30):
        v.on(("win", float(t), [6.0, 4.0, 3.5, 3.0, 3.2, 2.5], 0.1, 80.0, 0.001, 0.0))
    v.redraw()
    assert all(ln.get_visible() for ln in v.pow_lines)        # all bands shown at start
    assert v.ax_pow.get_ylim() == (2.5 - 0.3, 6.0 + 0.3 + 0.07 * 3.5)
    v.band_checks.set_active(dd.BANDS.index("delta"))         # untick delta (as a click does)
    assert not v.pow_lines[0].get_visible()
    assert v.ax_pow.get_ylim() == (2.5 - 0.3, 4.0 + 0.3 + 0.07 * 1.5)   # range follows the shown bands
    v.redraw()
    assert v.ax_pow.get_ylim() == (2.5 - 0.3, 4.0 + 0.3 + 0.07 * 1.5)
    plt.close(fig)


def test_oura_snapshot_compare_on_fixture_nights():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd
    from hub.oura_app.data import LocalStore

    store = LocalStore(dd.DEMO_DIR)                           # sample nights, never data/
    day = dd.best_oura_day(store)
    assert day is not None
    fig = dd.open_oura_snapshot(root=dd.DEMO_DIR, show=False)
    texts = [t.get_text() for t in fig.texts] + [t.get_text() for ax in fig.axes for t in ax.texts]
    assert "SAMPLE" in texts
    assert any("EEG, sleep experts" in t and "43 min" in t for t in texts)          # 42.6 rounds to 43
    assert any(t.startswith("41 min") and "our model" in t for t in texts)           # 42.6 - 1.6
    assert any("not yet your headband" in t for t in texts)
    plt.close(fig)


def test_oura_buttons_on_live_and_replay():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    for make in (lambda f: dd.LiveView(f, "adc"), lambda f: dd.ReplayView(f)):
        fig = plt.figure()
        v = make(fig)
        assert v.oura_button.label.get_text() == "Display OURA data"
        plt.close(fig)


def test_top_toggles_red_off_green_on_and_stages_toggle():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.colors as mc
    import matplotlib.pyplot as plt
    import demo_display as dd

    fig = plt.figure()
    v = dd.LiveView(fig, "adc", tone=dd.EyesTone(play=None))
    red, green = mc.to_rgba(dd.TOGGLE_OFF), mc.to_rgba(dd.TOGGLE_ON)
    assert v.stages_button.label.get_text() == "Sleep stages: on" and v.stages_button.ax.get_facecolor() == green
    assert v.tone_button.label.get_text() == "♪ Tone: off" and v.tone_button.ax.get_facecolor() == red
    h0 = v.ax_pow.get_position().height
    v.stages_button._observers.process("clicked", None)       # what a mouse click does
    assert not v.ax_hyp.get_visible() and v.stages_button.ax.get_facecolor() == red
    assert v.stages_button.label.get_text() == "Sleep stages: off"
    assert v.ax_pow.get_position().height > h0                 # the other graphs take the space
    assert v.ax_eyes.get_position().bounds == v.ax_alpha.get_position().bounds
    v.stages_button._observers.process("clicked", None)
    assert v.ax_hyp.get_visible() and abs(v.ax_pow.get_position().height - h0) < 1e-9
    v.tone_button._observers.process("clicked", None)
    assert v.tone.enabled and v.tone_button.ax.get_facecolor() == green
    plt.close(fig)


def test_reset_eyes_level_button():
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    def win(t, amp, ptp=80.0):
        lp = math.log10(amp * amp * 128.0)
        return ("win", float(t), [lp + 1.0, 3.5, lp, 3.2, 3.6, 2.9], 0.1, ptp, 0.001, 0.0)

    fig = plt.figure()
    v = dd.LiveView(fig, "adc", tone=dd.EyesTone(play=None))
    assert v.reset_button.label.get_text() == "Reset eyes level"
    for t in range(1, 41):
        v.on(win(t, 6.0 * 1.14))                              # a level taken too high
    v.redraw()
    assert v.panel.vals["alpha"].get_text() == "6.0 µV  (1.0×)"
    v.reset_button._observers.process("clicked", None)
    assert v.eyes.baseline is None and v.alpha_ref.baseline is None and v.reset_times == [40.0]
    v.redraw()
    assert "Keep eyes open and still" in v.panel.note.get_text()
    for t in range(41, 81):
        v.on(win(t, 3.0 * 1.14))
    v.redraw()
    assert v.panel.vals["alpha"].get_text() == "3.0 µV  (1.0×)"   # new level from the calm stretch
    plt.close(fig)

    fig = plt.figure()
    assert dd.LiveView(fig, "fake").reset_button is None        # test source: no eyes, no reset
    plt.close(fig)


def test_calibration_waits_for_calm_windows_message():
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import demo_display as dd

    fig = plt.figure()
    v = dd.LiveView(fig, "adc", tone=dd.EyesTone(play=None))
    for t in range(1, 60):                                   # every window blink-sized: no level yet
        lp = math.log10(3.0 ** 2 * 128.0)
        v.on(("win", float(t), [lp, 3.5, lp, 3.2, 3.6, 2.9], 0.1, 450.0, 0.001, 0.0))
    v.redraw()
    assert "Waiting for a calm signal: 0 of 15 clean windows" in v.panel.note.get_text().replace("\n", " ")
    assert v.panel.vals["eyes"].get_text() == "calibrating…"
    plt.close(fig)


def test_guide_cues_calibration_then_close_open_and_writes_marks(tmp_path):
    import demo_display as dd
    from eegml.eyes import EyesTracker

    said, marks = [], tmp_path / "run.log.marks"
    g = dd.Guide(say=lambda text, state: said.append((text, state)), marks_path=marks)
    tr = EyesTracker()
    import math
    lp = math.log10(3.0 ** 2 * 128.0)
    t = 1
    for _ in range(40):                                       # calm, eyes open: the level gets set
        tr.add_window(t, lp, 80.0)
        g.update(t, tr)
        t += 1
    assert said[0][0].startswith("Keep your eyes open and still")
    assert said[-1] == ("Eyes-open level set. Close your eyes.", "closed")
    assert "CLOSE your eyes" in g.instruction(t)
    for _ in range(int(g.CLOSE_S)):
        tr.add_window(t, lp, 80.0)
        g.update(t, tr)
        t += 1
    assert said[-1] == ("Open your eyes.", "open")
    assert [ln.split()[1] for ln in marks.read_text().splitlines()] == ["open", "closed", "open"]
