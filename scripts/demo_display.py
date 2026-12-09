"""Laptop demo display (task 7d): what the XIAO is doing, live, in one window.

Three views:

  replay  The board stages a Sleep-EDF night streamed to it over USB (same path as
          scripts/replay_night.py). The board's hypnogram builds up epoch by epoch next to
          the sleep experts' hypnogram, with relative band power across the night and
          running scores: board = PC reference, agreement with the experts, board time.
          The default subject, 20, is a held-out night (not in the model's training set).
          --port none plays the PC reference instead (no board): a rehearsal and fallback.

  live    The board's own live path (task 7a): log band power and relative alpha over the
          last 2 minutes, from its "W" lines; stages after the 10-epoch warm-up (5 min);
          sample rate and error counters. --source fake needs no sensor; adc / adc-se read
          the ADS1115 once it's wired (docs/bringup.md). A signal-quality banner (eegml/quality.py)
          says when the signal is bad and why (electrode off, mains hum, movement, flat line,
          no data); bad stretches are tinted red, and epochs staged mostly from bad signal
          are hatched in the hypnogram. The alpha plot shows alpha amplitude in µV (5 s smoothing,
          blinks marked and left out) against a dashed eyes-open level from the first ~35 s (keep
          eyes open then); the panel shows it and the ratio. The "Eyes: open / closed" field
          (eegml/eyes.py, the same alpha vs the same eyes-open start; Fp1 electrode) is always shown;
          the "Tone" button plays a soft tone while it shows closed. --no-eyes hides both.

  oura    Everything the Oura ring recorded for one night and day (task 5): Oura's 30 s
          hypnogram, heart rate and HRV through the night, deep sleep per night, and every
          score and value the app has pulled (sleep, readiness, activity, stress, heart
          health). Reads data/oura/live (run `python -m hub.oura_app pull` first);
          --sandbox shows Oura's sample data instead; --demo shows 14 realistic sample nights
          (Sleep-EDF expert stages, simulated heart rate and HRV; scripts/make_oura_demo.py),
          safe to share and the fallback if the ring has few nights.

    .\\venv\\Scripts\\python.exe scripts\\demo_display.py replay --port COM5
    .\\venv\\Scripts\\python.exe scripts\\demo_display.py replay --port none
    .\\venv\\Scripts\\python.exe scripts\\demo_display.py live --source fake --port COM5

--save PATH writes a PNG of the window when the replay ends (or after --seconds in live
mode); --headless runs without a window (for slides and tests).

SAFETY (REQ-SAFE-01..03): live mode with electrodes on a person only with the laptop on
battery (charger unplugged) or through the USB isolator.
"""
import argparse
import textwrap
import queue
import sys
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

BANDS = ["delta", "theta", "alpha", "sigma", "beta", "gamma"]
STAGES = ["W", "N1", "N2", "N3", "REM"]              # model output order (eegml.sleep_edf.STAGE_NAMES)
STAGE_Y = {0: 4, 4: 3, 1: 2, 2: 1, 3: 0}              # hypnogram rows, top to bottom: W, REM, N1, N2, N3
# Hypnogram rows named by what defines each stage in the EEG (AASM scoring), not only N1/N2/N3.
STAGE_TICKS = ([4, 3, 2, 1, 0], ["Awake\nalpha, beta", "REM (dreaming)\nsawtooth waves", "Drowsy (N1)\ntheta",
                                 "Light sleep (N2)\nspindles, K-complexes", "Deep sleep (N3)\nslow waves (delta)"])
EPOCH_S = 30.0
WARMUP = 10

# Reference palette (dataviz skill, light mode): categorical slots 1-6 in fixed order for the bands.
SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#8a8984", "#e6e5e1"
BAND_COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]
BOARD, EXPERTS = "#2a78d6", "#9a9994"
ALPHA_COLOUR = BAND_COLOURS[2]
# Alpha amplitude on the live screen, in uV at the electrode: board amplitude sqrt(10^logp_alpha / 128) (board
# uses the placeholder PILL_GAIN 1000) divided by the alpha-band factor from the 12-08 AD8232 sweep
# (docs/bringup.md: G ~1,140 in the alpha band). Smoothed as the median of the clean windows in the last 5 s.
ALPHA_UV_FACTOR = 1.14
EYES_COLOUR = "#6a3fb5"
ALPHA_SMOOTH_S = 5
# Status palette (dataviz reference; reserved for state, always paired with an icon and a word).
STATUS_STYLE = {"ok": ("✓", "Signal OK", "#0ca30c", "#ffffff"),
                "warn": ("⚠", "Check signal", "#fab219", "#0b0b0b"),
                "bad": ("✕", "Bad signal", "#d03b3b", "#ffffff"),
                "none": ("…", "Waiting for data", "#e6e5e1", "#52514e")}
CRITICAL = STATUS_STYLE["bad"][2]


# ---------------------------------------------------------------- parsing
def parse(line: str):
    """One line from firmware/eeg_node -> an event tuple, or None for lines the display ignores."""
    parts = line.split()
    if not parts:
        return None
    tag = parts[0]
    try:
        if tag == "W" and len(parts) == 12:
            v = [float(x) for x in parts[1:]]
            return ("win", v[0], v[1:7], v[7], v[8], v[9], v[10])  # t_end, logp[6], rel_alpha, ptp, line, clip
        if tag == "OUT" and len(parts) == 8:
            return ("out", int(parts[1]), STAGES.index(parts[2]))
        if tag == "FEAT" and len(parts) == 33:
            return ("feat", int(parts[1]), np.array([float(x) for x in parts[3:]]))
        if tag == "STAT":  # "STAT samples 83751 rate 250.00 Hz missed 0 ...": each key is followed by its value
            keys = ("samples", "rate", "missed", "i2c_errors", "queue_full")
            return ("stat", {k: float(parts[i + 1]) for i, k in enumerate(parts[:-1]) if k in keys})
    except ValueError:
        return None
    if tag == "FAKE" or tag == "ERR" or (tag == "OK" and len(parts) > 1 and parts[1] == "LIVE"):
        return ("msg", line)
    if tag == "ADC":
        return ("msg", line)
    return None


def eyes_label(source: str, level: str, state: str, left_s: float = 0.0) -> str:
    """Text of the live screen's Eyes field: the board's test source has no eyes; bad signal shows '–'."""
    if source == "fake":
        return "n/a (test source)"
    if level in ("bad", "none") or state == "unsure":
        return "–"
    if state == "calibrating":
        return f"calibrating {left_s:.0f} s" if left_s >= 1 else "calibrating…"
    return state


class EyesTone:
    """Soft continuous tone while the Eyes field shows "closed" (Farid 2026-12-09), switched by a button.

    Windows only (winsound): a 1 s, 440 Hz sine WAV (whole cycles, so the loop has no click) looped
    asynchronously. Elsewhere, or with play=None, it only keeps its state (tests)."""

    HZ, SECONDS, LEVEL = 440, 1.0, 0.18

    def __init__(self, play="auto"):
        self.enabled = False
        self.playing = False
        if play == "auto":
            play = self._winsound_player()
        self._play = play

    @classmethod
    def _winsound_player(cls):
        try:
            import tempfile
            import wave
            import winsound
        except ImportError:
            return None
        n = int(44100 * cls.SECONDS)
        x = (cls.LEVEL * 32767 * np.sin(2 * np.pi * cls.HZ * np.arange(n) / 44100)).astype("<i2")
        path = Path(tempfile.gettempdir()) / "xiao_eyes_tone.wav"
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(44100)
            w.writeframes(x.tobytes())

        def play(on):
            if on:
                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
            else:
                winsound.PlaySound(None, 0)
        return play

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            self.update(False)
        return self.enabled

    def update(self, closed: bool):
        """Call on every redraw with whether the Eyes field currently shows "closed"."""
        want = self.enabled and closed
        if want != self.playing:
            self.playing = want
            if self._play:
                self._play(want)


def speak(text, state="open"):
    """Beep (high = close, low = open) and say `text` with Windows speech, without waiting. No-op elsewhere."""
    if sys.platform != "win32":
        return
    import subprocess
    hz = 880 if state == "closed" else 660
    safe = text.replace("'", "")
    subprocess.Popen(["powershell", "-NoProfile", "-Command",
                      f"[console]::beep({hz},250); Add-Type -AssemblyName System.Speech; "
                      f"$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate=1; $s.Speak('{safe}')"],
                     creationflags=0x08000000)


class Guide:
    """Spoken guidance on the live screen (Farid 12-09: 'I never saw any indications to change my eyes state').

    While the eyes-open level is being taken: "keep your eyes open and still" (and, if no calm windows come,
    "waiting for a calm signal"); once it is set: "close your eyes" / "open your eyes" every CLOSE_S / OPEN_S,
    repeating. A level flagged unsure asks for Reset eyes level instead. Each cue is also written to a marks file
    (`<wall time> <open|closed>`, the format scripts/eyes_tune.py scores) when one is given."""

    CLOSE_S, OPEN_S, WAIT_S = 40.0, 40.0, 20.0

    def __init__(self, say=speak, marks_path=None):
        self.say, self.marks_path = say, marks_path
        self.phase, self.since, self.calib_since, self.last_wait = None, None, None, None

    def _cue(self, t, phase, text, state):
        self.phase, self.since = phase, t
        self.say(text, state)
        if self.marks_path and state in ("open", "closed"):
            with open(self.marks_path, "a", encoding="utf-8") as f:
                f.write(f"{time.time():.3f} {state}\n")

    def update(self, t, tracker):
        if tracker.baseline is None:
            if self.phase != "calib":
                self._cue(t, "calib", "Keep your eyes open and still. Setting your eyes-open level.", "open")
                self.calib_since = self.last_wait = t
            elif (t - self.calib_since > tracker.s.settle_s + tracker.s.baseline_s + 5
                  and t - self.last_wait >= self.WAIT_S):
                self.last_wait = t
                self.say("Waiting for a calm signal. Sit still. If this continues, press the electrodes.", "open")
            return
        if self.phase == "calib":
            if tracker.level_unsure:
                self._cue(t, "unsure", "Your eyes-open level is unsure. Sit still with your eyes open, "
                                       "then press Reset eyes level.", "none")
            else:
                self._cue(t, "closed", "Eyes-open level set. Close your eyes.", "closed")
        elif self.phase == "closed" and t - self.since >= self.CLOSE_S:
            self._cue(t, "open", "Open your eyes.", "open")
        elif self.phase == "open" and t - self.since >= self.OPEN_S:
            self._cue(t, "closed", "Close your eyes.", "closed")

    def instruction(self, t):
        if self.phase in ("closed", "open"):
            left = (self.CLOSE_S if self.phase == "closed" else self.OPEN_S) - (t - self.since)
            return f"Guide: {'CLOSE' if self.phase == 'closed' else 'OPEN'} your eyes · {max(0, left):.0f} s"
        if self.phase == "unsure":
            return "Guide: sit still, eyes open, press Reset eyes level"
        return "Guide: eyes open and still" if self.phase == "calib" else ""


# ---------------------------------------------------------------- sources (background threads)
def replay_source(q: queue.Queue, stop: threading.Event, subject: int, max_epochs: int, port: str,
                  epoch_delay: float):
    try:
        import serial
        import replay_night as rn
        q.put(("msg", f"Loading Sleep-EDF subject {subject} and computing the PC reference..."))
        seg32, labels = rn.prepare_night(subject, max_epochs)
        n = len(labels)
        ref_feats, _, _, _, ref_stage = rn.python_reference(seg32, n)  # final stage after rule A2
        board = port.lower() != "none"
        q.put(("night", {"subject": subject, "labels": labels, "ref_stage": ref_stage, "board": board}))
        if not board:
            for e in range(n):
                if stop.is_set():
                    return
                q.put(("feat", e, ref_feats[e]))
                q.put(("out", e, int(ref_stage[e])))
                q.put(("ack", e, None))
                time.sleep(epoch_delay)
            q.put(("done", None))
            return
        with serial.Serial(port, 115200, timeout=1) as p:
            q.put(("msg", f"Resetting the XIAO on {port} (self-tests)..."))
            rn.open_board(p, rn.LINE_FREQ, [])
            q.put(("msg", f"board on {port}"))
            for e in range(n):
                if stop.is_set():
                    return
                t0 = time.time()
                lines, us = rn.send_epoch(p, seg32[e * rn.EPOCH_N:(e + 1) * rn.EPOCH_N])
                for line in lines:
                    ev = parse(line)
                    if ev and ev[0] in ("feat", "out"):
                        q.put(ev)
                q.put(("ack", e, us))
                time.sleep(max(0.0, epoch_delay - (time.time() - t0)))
            for line in rn.end_session(p):
                ev = parse(line)
                if ev and ev[0] == "out":
                    q.put(ev)
        q.put(("done", None))
    except Exception as exc:  # shown in the window rather than lost in a thread
        q.put(("error", f"{type(exc).__name__}: {exc}"))


LIVE_COMMANDS = {"fake": "LIVE FAKE", "adc": "LIVE ADC", "adc-se": "LIVE ADC SE"}


def live_source(q: queue.Queue, stop: threading.Event, port: str, source: str, log=None):
    logf = None
    try:
        import serial
        with serial.Serial(port, 115200, timeout=0.5) as p:
            q.put(("msg", f"Resetting the XIAO on {port} (self-tests)..."))
            p.dtr = False; p.rts = True; time.sleep(0.1); p.rts = False
            p.close(); time.sleep(1.5); p.open()
            end = time.time() + 30
            while True:
                if time.time() > end:
                    raise TimeoutError("the board did not print READY")
                line = p.readline().decode(errors="replace").strip()
                ev = parse(line)
                if ev and ev[0] == "msg":
                    q.put(ev)
                if line == "READY":
                    break
            p.write((LIVE_COMMANDS[source] + "\n").encode())
            q.put(("started", time.time()))
            if log:                                  # every board line with the laptop's time (git-ignored data/)
                log.parent.mkdir(parents=True, exist_ok=True)
                logf = open(log, "w", encoding="utf-8")
            while not stop.is_set():
                line = p.readline().decode(errors="replace").strip()
                if logf and line:
                    logf.write(f"{time.time():.3f} {line}\n")
                    logf.flush()
                ev = parse(line) if line else None
                if ev:
                    q.put(ev)
            p.write(b"STOP\n")
    except Exception as exc:
        q.put(("error", f"{type(exc).__name__}: {exc}"))
    finally:
        if logf:
            logf.close()


# ---------------------------------------------------------------- views
def style_axes(ax, ylabel=""):
    ax.set_facecolor(SURFACE)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9, length=0)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    if ylabel:
        ax.set_ylabel(ylabel, color=INK2, fontsize=9)


def hypnogram_axes(ax, title):
    style_axes(ax)
    ax.set_yticks(*STAGE_TICKS)
    ax.tick_params(axis="y", labelsize=8)
    ax.set_ylim(-0.5, 4.5)
    ax.set_title(title, loc="left", color=INK, fontsize=11)


class TextPanel:
    """Right-hand column: label/value rows, values large."""

    def __init__(self, ax, rows):
        ax.axis("off")
        self.vals = {}
        y = 0.98
        for key, label, big in rows:
            ax.text(0, y, label, color=INK2, fontsize=10, va="top", transform=ax.transAxes)
            self.vals[key] = ax.text(0, y - 0.045, "–", color=INK, fontsize=20 if big else 13,
                                     va="top", transform=ax.transAxes)
            y -= 0.13 if big else 0.105
        self.note = ax.text(0, 0.0, "", color=INK2, fontsize=9.5, va="bottom", transform=ax.transAxes)

    def set_note(self, text, width=44):
        self.note.set_text("\n".join(textwrap.fill(par, width) for par in text.split("\n")) if text else "")

    def set(self, key, text):
        self.vals[key].set_text(text)


class ReplayView:
    def __init__(self, fig):
        gs = fig.add_gridspec(3, 2, width_ratios=[3.3, 1], height_ratios=[1, 1, 1.15],
                              left=0.115, right=0.98, top=0.84, bottom=0.12, hspace=0.5, wspace=0.1)
        self.fig = fig
        self.ax_exp = fig.add_subplot(gs[0, 0])
        self.ax_brd = fig.add_subplot(gs[1, 0], sharex=self.ax_exp)
        self.ax_band = fig.add_subplot(gs[2, 0], sharex=self.ax_exp)
        hypnogram_axes(self.ax_exp, "Sleep experts' hypnogram (scored by hand)")
        hypnogram_axes(self.ax_brd, "XIAO: stages computed on the board")
        style_axes(self.ax_band, "share of band power")
        self.ax_band.set_title("Relative band power, per 30 s epoch (from the board)", loc="left",
                               color=INK, fontsize=11)
        self.ax_band.set_xlabel("hours into the night", color=INK2, fontsize=9)
        self.ax_band.set_ylim(0, 1)
        self.exp_line, = self.ax_exp.plot([], [], color=EXPERTS, lw=2, drawstyle="steps-post")
        self.ghost, = self.ax_brd.plot([], [], color=EXPERTS, lw=1.5, alpha=0.45, drawstyle="steps-post",
                                       label="experts")
        self.brd_line, = self.ax_brd.plot([], [], color=BOARD, lw=2, drawstyle="steps-post", label="XIAO")
        self.brd_legend = self.ax_brd.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), fontsize=9,
                                             frameon=False, ncol=2, labelcolor=INK2)
        self.cursors = [ax.axvline(0, color=MUTED, lw=1, ls=":") for ax in (self.ax_exp, self.ax_brd, self.ax_band)]
        self.panel = TextPanel(fig.add_subplot(gs[:, 1]), [
            ("epoch", "Epoch", True), ("agree_ref", "XIAO = PC reference", True),
            ("agree_exp", "Agreement with the sleep experts", True), ("us", "Board time per 30 s epoch", False),
            ("model", "Model on the board", False)])
        self.panel.set("model", "int8 neural net, 6.3 KB")
        self.title = fig.text(0.07, 0.95, "XIAO sleep staging: replayed night", fontsize=16, color=INK)
        self.oura_button = add_oura_button(fig, [0.82, 0.932, 0.16, 0.046])
        self.sub = fig.text(0.07, 0.915, "", fontsize=10, color=INK2)
        self.band_polys = []
        self.band_legend = False
        self.night = None
        self.base = ""
        self.n = 0
        self.stage = self.feats = None
        self.acked = -1
        self.us = []
        self.finished = False

    def on(self, ev):
        kind = ev[0]
        if kind == "msg":
            self.sub.set_text(self.base + ("   ·   " if self.base else "") + ev[1])
        elif kind == "error":
            self.sub.set_text("Error: " + ev[1])
            self.sub.set_color("#e34948")
        elif kind == "night":
            d = self.night = ev[1]
            self.n = len(d["labels"])
            self.stage = np.full(self.n, -1)
            self.feats = np.full((self.n, 6), np.nan)
            hours = self.n * EPOCH_S / 3600
            for ax in (self.ax_exp,):
                ax.set_xlim(0, hours)
            held = "held-out night, not in the model's training set" if d["subject"] >= 20 else \
                "a training-set night"
            src = "streamed to the XIAO over USB" if d["board"] else "PC reference playback (no board connected)"
            self.title.set_text(f"XIAO sleep staging: Sleep-EDF subject {d['subject']}, {hours:.1f} h")
            self.base = f"{held}; {src}"
            self.sub.set_text(self.base)
            if not d["board"]:
                self.ax_brd.set_title("PC reference: stages from the same int8 model", loc="left",
                                      color=INK, fontsize=11)
                self.ax_band.set_title("Relative band power, per 30 s epoch (PC reference)", loc="left",
                                       color=INK, fontsize=11)
                self.brd_line.set_label("PC reference")
                self.brd_legend.remove()
                self.brd_legend = self.ax_brd.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), fontsize=9,
                                                     frameon=False, ncol=2, labelcolor=INK2)
                self.panel.set("agree_ref", "n/a (no board)")
                self.panel.set("us", "n/a")
        elif kind == "feat" and self.feats is not None:
            rel = ev[2][6:12]
            self.feats[ev[1]] = rel / rel.sum()
        elif kind == "out" and self.stage is not None:
            self.stage[ev[1]] = ev[2]
        elif kind == "ack":
            self.acked = ev[1]
            if ev[2] is not None:
                self.us.append(ev[2])
        elif kind == "done":
            self.finished = True

    def redraw(self):
        if self.night is None or self.acked < 0:
            return
        k = self.acked + 1
        x = np.arange(k + 1) * EPOCH_S / 3600
        lab = self.night["labels"][:k]
        ye = np.array([STAGE_Y[v] if v >= 0 else np.nan for v in lab], float)
        ye = np.append(ye, ye[-1])
        self.exp_line.set_data(x, ye)
        self.ghost.set_data(x, ye)
        done = self.stage[:k] >= 0
        yb = np.array([STAGE_Y[v] if v >= 0 else np.nan for v in self.stage[:k]], float)
        self.brd_line.set_data(x, np.append(yb, yb[-1]))
        for c in self.cursors:
            c.set_xdata([x[-1], x[-1]])
        for p in self.band_polys:
            p.remove()
        f = self.feats[:k]
        ok = ~np.isnan(f[:, 0])
        xs = np.arange(k)[ok] * EPOCH_S / 3600
        self.band_polys = self.ax_band.stackplot(xs, f[ok].T, colors=BAND_COLOURS, labels=BANDS,
                                                 edgecolor=SURFACE, linewidth=0.3) if ok.any() else []
        if self.band_polys and not self.band_legend:
            self.ax_band.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=6, fontsize=9,
                                frameon=False, labelcolor=INK2)
            self.band_legend = True

        self.panel.set("epoch", f"{k:,} / {self.n:,}   ({k * EPOCH_S / 3600:.1f} h)")
        staged = np.flatnonzero(done)
        if len(staged):
            if self.night["board"]:
                agree = (self.stage[staged] == self.night["ref_stage"][staged]).mean()
                self.panel.set("agree_ref", f"{100 * agree:.1f} % of epochs")
            scored = staged[self.night["labels"][staged] >= 0]
            if len(scored):
                acc = (self.stage[scored] == self.night["labels"][scored]).mean()
                self.panel.set("agree_exp", f"{100 * acc:.1f} %")
        if self.us:
            self.panel.set("us", f"{np.median(self.us) / 1000:.0f} ms (median)")
        if not len(staged) and self.night["board"]:
            self.panel.set_note(f"Warm-up: the board stages its first {WARMUP} epochs once it has seen "
                                     f"{WARMUP} ({k}/{WARMUP}), to normalise to this person.")
        else:
            self.panel.set_note("Agreement with experts on this one night: cross-validated over 20 people "
                                     "the model scores 76.8 % (macro F1 0.707). One forehead channel; "
                                     "REM vs wake is its main confusion." if self.finished else "")


class LiveView:
    WINDOW_S = 120

    def __init__(self, fig, source, eyes=True, tone=None, guide=None):
        gs = fig.add_gridspec(3, 3, width_ratios=[3.3, 0.42, 1], height_ratios=[1.2, 1, 0.9],
                              left=0.115, right=0.98, top=0.84, bottom=0.08, hspace=0.55, wspace=0.06)
        self.ax_pow = fig.add_subplot(gs[0, 0])
        self.ax_alpha = fig.add_subplot(gs[1, 0], sharex=self.ax_pow)
        self.ax_hyp = fig.add_subplot(gs[2, 0])
        style_axes(self.ax_pow, "log10 power (µV²)")
        self.ax_pow.set_title("Band power, each 1 s window (last 2 minutes)", loc="left", color=INK, fontsize=11)
        style_axes(self.ax_alpha, "alpha amplitude (µV)")
        self.ax_alpha.set_title("Alpha (8.5–11.5 Hz), 5 s smoothing   ·   dashed = eyes-open level   ·   purple = Eyes field",
                                loc="left", color=INK, fontsize=11)
        self.ax_alpha.set_xlabel("seconds (0 = now)", color=INK2, fontsize=9)
        self.ax_pow.set_xlim(-self.WINDOW_S, 0)
        self.ax_alpha.set_ylim(0, 10)
        hypnogram_axes(self.ax_hyp, f"Stages from the board (first stage after {WARMUP} epochs = 5 min)")
        self.hyp_note = None
        if source != "fake":
            # 12-09: awake on Fp1, eye movements and closed-eye drift gave stray N2/N3 (and REM) epochs.
            self.hyp_note = self.ax_hyp.text(1.0, -0.36, "Awake on a forehead electrode: eye movements look like deep-sleep slow "
                             "waves, so stray light (N2) or deep (N3) sleep epochs can appear.", transform=self.ax_hyp.transAxes,
                             ha="right", va="top", fontsize=9, color=INK2, style="italic")
        self.ax_hyp.set_xlabel("minutes since start", color=INK2, fontsize=9)
        self.ax_hyp.set_xlim(0, 30)
        self.pow_lines = [self.ax_pow.plot([], [], color=c, lw=2, label=b)[0] for b, c in zip(BANDS, BAND_COLOURS)]
        # One checkbox per band, right of the plot, in the band's colour (Farid 12-09): show bands on demand.
        from matplotlib.widgets import CheckButtons
        cax = self.ax_checks = fig.add_subplot(gs[0, 1])
        cax.set_facecolor(SURFACE)
        for side in cax.spines.values():
            side.set_visible(False)
        cax.set_title("Show", loc="left", color=INK2, fontsize=10)
        self.band_checks = CheckButtons(cax, BANDS, [True] * len(BANDS),
                                        label_props={"color": BAND_COLOURS, "fontsize": [10.5] * len(BANDS)},
                                        frame_props={"edgecolor": BAND_COLOURS, "facecolor": SURFACE},
                                        check_props={"facecolor": BAND_COLOURS})
        self.band_checks.on_clicked(self.toggle_band)
        self.alpha_raw, = self.ax_alpha.plot([], [], color=ALPHA_COLOUR, lw=0.8, alpha=0.3)
        self.alpha_line, = self.ax_alpha.plot([], [], color=ALPHA_COLOUR, lw=2.5)
        self.alpha_base = self.ax_alpha.axhline(np.nan, color=INK2, lw=1.3, ls="--")
        # Two-state Eyes trace (no sound): a step line on its own scale, high = closed, low = open,
        # gaps while calibrating or unsure.
        self.ax_eyes = self.ax_alpha.twinx()
        self.ax_eyes.set_ylim(-0.6, 4.2)
        self.ax_eyes.set_yticks([0, 1], ["open", "closed"])
        self.ax_eyes.tick_params(axis="y", colors=EYES_COLOUR, labelsize=12, length=0)
        for lab in self.ax_eyes.get_yticklabels():
            lab.set_fontweight("bold")
        for side in ("top", "right", "left", "bottom"):
            self.ax_eyes.spines[side].set_visible(False)
        self.eyes_line, = self.ax_eyes.plot([], [], color=EYES_COLOUR, lw=2.2, drawstyle="steps-post")
        self.ax_eyes.set_visible(eyes and source != "fake")
        self.blink_marks, = self.ax_alpha.plot([], [], ls="", marker="|", ms=7, color=MUTED,
                                               transform=self.ax_alpha.get_xaxis_transform())
        self.hyp_line, = self.ax_hyp.plot([], [], color=BOARD, lw=2, drawstyle="steps-post")
        src = {"fake": "fake ADC (250 Hz timer replaying a test signal; no sensor)",
               "adc": "ADS1115, differential A0–A1", "adc-se": "ADS1115, single-ended A0"}[source]
        fig.text(0.07, 0.95, "XIAO live EEG", fontsize=16, color=INK)
        self.sub = fig.text(0.07, 0.915, f"Source: {src}", fontsize=10, color=INK2)
        self.show_eyes = eyes
        self.tone = tone if tone is not None else EyesTone()
        self.reset_button = None
        self.reset_times = []                        # board seconds of each Reset eyes level click
        self.guide = guide if (eyes and source != "fake") else None
        if eyes and source != "fake":
            self.reset_button = add_action(fig, [0.195, 0.932, 0.125, 0.046], "Reset eyes level", self.reset_eyes)
        self.oura_button = add_oura_button(fig, [0.33, 0.932, 0.14, 0.046])
        self.stages_on = True
        self.stages_button = add_toggle(fig, [0.48, 0.932, 0.165, 0.046], "Sleep stages", True, self.toggle_stages)
        self.tone_button = None
        if eyes and source != "fake":
            self.tone_button = add_toggle(fig, [0.655, 0.932, 0.15, 0.046], "♪ Tone", False, self.tone.toggle)
        self.panel = TextPanel(fig.add_subplot(gs[:, 2]), [
            *([("eyes", "Eyes (alpha ≥ 1.8× closed, ≤ 1.2× open)", True)] if eyes else []),
            ("alpha", "Alpha now (5 s)", True), ("rate", "Sample rate", False),
            ("errors", "Missed samples / I2C errors / overflows", False), ("ptp", "Peak-to-peak (1 s)", False),
            ("line", "Mains (60 Hz) ratio", False), ("clip", "Clipped samples", False)])
        if eyes:                                     # Farid 12-09: open / closed in bold, larger
            self.panel.vals["eyes"].set_fontweight("bold")
            self.panel.vals["eyes"].set_fontsize(24)
            self.panel.vals["eyes"].set_color(EYES_COLOUR)
        self.parity = ""
        self.source = source
        from eegml.eyes import EyesTracker
        from eegml.quality import QualityTracker
        self.quality = QualityTracker()
        self.eyes = EyesTracker()
        import dataclasses
        from eegml import config as _cfg
        self.alpha_ref = EyesTracker(dataclasses.replace(_cfg.EYES, use_delta=False))   # eyes-open alpha level
        self.banner = fig.text(0.98, 0.955, "", ha="right", va="center", fontsize=15, weight="bold",
                               bbox=dict(boxstyle="round,pad=0.45", lw=0))
        self.reason = fig.text(0.98, 0.905, "", ha="right", va="center", fontsize=10.5, color=INK)
        self._shades = []
        self.win_bad = deque(maxlen=self.WINDOW_S * 2)
        self.win = deque(maxlen=self.WINDOW_S * 2)
        self.eyes_hist = deque(maxlen=self.WINDOW_S * 2)   # reported Eyes value per window (trace)
        self.stages = {}
        self.started = None
        self.last_t = 0.0

    def on(self, ev):
        kind = ev[0]
        if kind == "win":
            self.win.append(ev[1:])
            self.last_t = ev[1]
            now = time.time()
            wq = self.quality.add_window(ev[1], ev[4], ev[5], ev[6], now)
            self.win_bad.append(wq.level == "bad")
            self.alpha_ref.add_window(ev[1], ev[2][2], ev[4], bad=wq.level == "bad")
            if self.guide is not None:
                self.guide.update(ev[1], self.alpha_ref)
            if self.show_eyes and self.source != "fake":
                level = self.quality.status(now)[0]
                self.eyes.add_window(ev[1], ev[2][2], ev[4], bad=level == "bad", logp_delta=ev[2][0])
                self.eyes_hist.append(eyes_label(self.source, level, self.eyes.state))
            else:
                self.eyes_hist.append("–")
        elif kind == "out":
            self.stages[ev[1]] = ev[2]
        elif kind == "stat":
            s = ev[1]
            self.panel.set("rate", f"{s.get('rate', 0):.2f} Hz")
            if "missed" in s:
                self.quality.add_stat(s["missed"], time.time())
            self.panel.set("errors", f"{s.get('missed', 0):.0f} / {s.get('i2c_errors', 0):.0f} / "
                                     f"{s.get('queue_full', 0):.0f}")
        elif kind == "started":
            self.started = ev[1]
        elif kind == "msg":
            if ev[1].startswith("FAKE PARITY"):
                self.parity = ("Fake-source check PASS: live windows match the PC reference"
                               if "PASS" in ev[1] else ev[1])
            elif ev[1].startswith("ERR") or (ev[1].startswith("ADC") and self.source != "fake"):
                self.sub.set_text(self.sub.get_text().split("   |")[0] + "   |   " + ev[1])
        elif kind == "error":
            self.sub.set_text("Error: " + ev[1])
            self.sub.set_color("#e34948")

    def toggle_band(self, label):
        """Checkbox callback: show or hide one band's line; the y range follows the shown bands."""
        ln = self.pow_lines[BANDS.index(label)]
        ln.set_visible(not ln.get_visible())
        self._fit_pow()
        self.ax_pow.figure.canvas.draw_idle()

    def _fit_pow(self):
        shown = [i for i, ln in enumerate(self.pow_lines) if ln.get_visible()]
        if not self.win or not shown:
            return
        v = np.array([[r[1][i] for i in shown] for r in self.win], dtype=float)
        if np.isfinite(v).any():
            lo, hi = np.nanmin(v), np.nanmax(v)
            # a little more room at the top only (Farid 12-09: flat lines looked clamped); about 6 % less
            # height for the data than the old +-0.3, so the lines keep almost all of their spread
            self.ax_pow.set_ylim(lo - 0.3, hi + 0.3 + 0.07 * (hi - lo))

    def reset_eyes(self):
        """Top-row action: take a new eyes-open level (sit still, eyes open, ~35 s)."""
        self.eyes.reset()
        self.alpha_ref.reset()
        self.tone.update(False)
        self.reset_times.append(self.last_t)
        print(f"eyes-open level reset at board t={self.last_t:.0f} s")

    def toggle_tone(self):
        on = self.tone.toggle()
        if self.tone_button is not None:
            style_toggle(self.tone_button, "♪ Tone", on)
        return on

    def toggle_stages(self):
        """Top-row toggle: hide the sleep-stage graph and let band power and alpha use its space (or back)."""
        if not hasattr(self, "_pos"):
            self._pos = {ax: ax.get_position() for ax in (self.ax_pow, self.ax_alpha, self.ax_hyp, self.ax_checks)}
        self.stages_on = not self.stages_on
        self.ax_hyp.set_visible(self.stages_on)
        if self.hyp_note is not None:
            self.hyp_note.set_visible(self.stages_on)
        if self.stages_on:
            for ax, pos in self._pos.items():
                ax.set_position(pos)
            self.ax_eyes.set_position(self._pos[self.ax_alpha])
        else:
            p, al, hy, ck = (self._pos[a] for a in (self.ax_pow, self.ax_alpha, self.ax_hyp, self.ax_checks))
            gap = p.y0 - al.y1
            avail = p.y1 - hy.y0 - gap
            hp = avail * 1.2 / 2.2                          # same 1.2 : 1 share as the normal layout
            self.ax_pow.set_position([p.x0, p.y1 - hp, p.width, hp])
            self.ax_checks.set_position([ck.x0, p.y1 - hp, ck.width, hp])
            for ax in (self.ax_alpha, self.ax_eyes):
                ax.set_position([al.x0, hy.y0, al.width, avail - hp])
        return self.stages_on

    def update_quality(self, now=None):
        level, msg = self.quality.status(time.time() if now is None else now)
        if self.show_eyes:
            label = eyes_label(self.source, level, self.eyes.state, self.eyes.calibration_left(self.last_t))
            self.panel.set("eyes", label)
            self.tone.update(label == "closed")
        icon, word, bg, fg = STATUS_STYLE[level]
        self.banner.set_text(f"{icon}  {word}")
        self.banner.set_color(fg)
        self.banner.get_bbox_patch().set_facecolor(bg)
        if self.source == "fake" and "mains hum" in msg.lower():
            msg += "  (expected: the fake test signal carries 60 Hz hum on purpose)"
        self.reason.set_text("" if level == "ok" else msg)
        for s in self._shades:
            s.remove()
        self._shades = []
        if self.win:
            t = np.array([r[0] for r in self.win]) - self.last_t
            bad = np.array(self.win_bad, dtype=bool)
            if bad.any():
                for ax in (self.ax_pow, self.ax_alpha):
                    self._shades.append(ax.fill_between(t, 0, 1, where=bad, step="mid", color=CRITICAL, alpha=0.13,
                                                        lw=0, transform=ax.get_xaxis_transform()))
        bad_ep = self.quality.bad_epochs()
        for e in bad_ep:
            self._shades.append(self.ax_hyp.axvspan(e * EPOCH_S / 60, (e + 1) * EPOCH_S / 60, color=CRITICAL,
                                                    alpha=0.12, hatch="///", lw=0))
        self.ax_hyp.set_title(f"Stages from the board (first stage after {WARMUP} epochs = 5 min)"
                              + ("   ·   hatched = staged from bad signal, unreliable" if bad_ep else ""),
                              loc="left", color=INK, fontsize=11)
        return level

    def redraw(self):
        self.update_quality()
        if not self.win:
            return
        w = np.array([[r[0], *r[1], r[2], r[3], r[4], r[5]] for r in self.win])
        t = w[:, 0] - self.last_t
        for i, ln in enumerate(self.pow_lines):
            ln.set_data(t, w[:, 1 + i])
        self._fit_pow()
        amp = np.sqrt(10.0 ** w[:, 3] / 128.0) / ALPHA_UV_FACTOR
        clean = (w[:, 8] <= self.alpha_ref.s.blink_ptp_uv) & ~np.array(self.win_bad, dtype=bool)
        smooth = np.full(len(w), np.nan)
        for i in range(len(w)):
            k = clean & (w[:, 0] > w[i, 0] - ALPHA_SMOOTH_S) & (w[:, 0] <= w[i, 0])
            if k.sum() >= 2:
                smooth[i] = np.median(amp[k])
        self.alpha_raw.set_data(t, np.where(clean, amp, np.nan))
        self.alpha_line.set_data(t, smooth)
        self.blink_marks.set_data(t[~clean], np.full((~clean).sum(), 0.97))
        if self.ax_eyes.get_visible() and len(self.eyes_hist) == len(t):
            ey = np.array([{"open": 0.0, "closed": 1.0}.get(x, np.nan) for x in self.eyes_hist])
            self.eyes_line.set_data(t, ey)
        base = None if self.alpha_ref.baseline is None else self.alpha_ref.baseline / ALPHA_UV_FACTOR
        self.alpha_base.set_ydata([np.nan if base is None else base] * 2)
        top = np.nanmax(np.r_[smooth, base or 0, 1.0])
        self.ax_alpha.set_ylim(0, max(6.0, 1.25 * top))
        cur = w[-1]
        now = smooth[-1]
        alpha_note = ""
        if self.source != "fake" and base is None:
            left = self.alpha_ref.calibration_left(self.last_t)
            need = self.alpha_ref.s.baseline_min
            got = len(self.alpha_ref.base_vals)
            alpha_note = (f"Keep eyes open and still: the eyes-open alpha level is set in {left:.0f} s." if left >= 1 else
                          f"Waiting for a calm signal: {got} of {need} clean windows (blinks / movement don't count). "
                          "Sit still; if this doesn't move, press the electrodes or re-gel.")
        elif self.source != "fake" and self.alpha_ref.level_unsure:
            alpha_note = ("Eyes-open level unsure (mostly blinks / movement while it was taken): "
                          "sit still, eyes open, then press Reset eyes level.")
        if self.source == "fake":
            self.panel.set("alpha", f"{now:.1f} µV (test signal)" if np.isfinite(now) else "–")
        elif not np.isfinite(now):
            self.panel.set("alpha", "– (blink)")
        elif base is None:
            self.panel.set("alpha", f"{now:.1f} µV")
        else:
            self.panel.set("alpha", f"{now:.1f} µV  ({now / base:.1f}×)")
        from eegml.quality import classify_window
        mark = {"ok": "", "warn": "  ⚠", "bad": "  ✕"}       # icon beside the value; text stays ink
        self.panel.set("ptp", f"{cur[8]:.0f} µV" + mark[classify_window(cur[8], 0.0, 0.0).level])
        self.panel.set("line", f"{cur[9]:.2f}" + mark[classify_window(50.0, cur[9], 0.0).level])
        self.panel.set("clip", f"{100 * cur[10]:.1f} %" + mark[classify_window(50.0, 0.0, cur[10]).level])
        if self.stages:
            ts = sorted(self.stages)
            x = np.array(ts + [ts[-1] + 1]) * EPOCH_S / 60
            y = [STAGE_Y[self.stages[k]] for k in ts]
            self.hyp_line.set_data(x, y + [y[-1]])
            self.ax_hyp.set_xlim(0, max(30, x[-1] + 2))
            warm = ""
        else:
            left = max(0, WARMUP * EPOCH_S - self.last_t)
            warm = f"Warm-up: first stage in about {int(left // 60)}:{int(left % 60):02d} min"
        guide = self.guide.instruction(self.last_t) if self.guide is not None else ""
        self.panel.set_note("\n".join(s for s in (guide, alpha_note, warm, self.parity) if s))


# ---------------------------------------------------------------- main
# ---------------------------------------------------------------- Oura view
def mdates_num(t):
    import matplotlib.dates as mdates
    return mdates.date2num(t)


DEMO_DIR = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "oura_demo"
DEMO_SOURCE = "Sample nights: Sleep-EDF expert sleep stages, simulated heart rate, HRV and scores"
OURA_ROWS = {"awake": 3, "REM": 2, "light": 1, "deep": 0}
OURA_TICKS = ([3, 2, 1, 0], ["Awake", "REM", "Light", "Deep"])
# "Display OURA data" snapshot (Farid 2026-12-09), marked SAMPLE: Oura deep sleep against EEG-scored deep sleep.
# No overnight headband recording exists yet, so the EEG side is the Sleep-EDF reference (other people, all ages):
# sleep experts' mean N3 (R&K S3 + S4) over the 153 Sleep Cassette nights = 42.6 min (median 39; computed 12-09
# from the PhysioNet hypnograms), and our model + rule A2 on the same nights = experts + bias -1.6 min
# (reports/deep_sleep_experiments.md, A2 as deployed, cross-validated).
SLEEP_EDF_DEEP_MIN = 42.6
SLEEP_EDF_NIGHTS = 153
MODEL_DEEP_BIAS_MIN = -1.6


def best_oura_day(store):
    """The stored night with the highest Oura sleep score (the snapshot's default), or None."""
    scores = {r.get("day"): r.get("score") or 0 for r in store.load("daily_sleep").values()}
    days = {r.get("day") for r in store.sleep() if r.get("type") == "long_sleep" and r.get("sleep_phase_30_sec")}
    days = [d for d in days if d in scores]
    return max(days, key=lambda d: (scores[d], d), default=None)


def open_oura_snapshot(day=None, root=None, show=True):
    """Separate window: the Oura night plus the SAMPLE deep-sleep comparison. Returns the figure."""
    import matplotlib.pyplot as plt
    from hub.oura_app.config import DATA_DIR
    from hub.oura_app.data import LocalStore, day_view
    store = LocalStore(root or DATA_DIR / "live")
    v = day_view(store, day or best_oura_day(store))
    fig = plt.figure(figsize=(14, 7.8), facecolor=SURFACE)
    try:
        fig.canvas.manager.set_window_title("Oura data (SAMPLE comparison)")
    except AttributeError:
        pass
    OuraView(fig, v, "Farid's ring, via the Oura API v2", compare=True)
    if show:
        fig.show()
    return fig


# Top-row on/off toggles (Farid 12-09): green = on, red = off, white bold label "<name>: on|off".
TOGGLE_ON, TOGGLE_OFF = "#0ca30c", "#d03b3b"


def style_toggle(button, name, on):
    bg = TOGGLE_ON if on else TOGGLE_OFF
    button.label.set_text(f"{name}: {'on' if on else 'off'}")
    button.label.set_color("#ffffff")
    button.label.set_fontweight("bold")
    button.color = button.hovercolor = bg
    button.ax.set_facecolor(bg)


def add_toggle(fig, rect, name, on, callback):
    """A top-row on/off toggle; `callback()` flips the state and returns the new one."""
    from matplotlib.widgets import Button
    b = Button(fig.add_axes(rect), "")
    b.label.set_fontsize(11)
    style_toggle(b, name, on)

    def clicked(_e):
        style_toggle(b, name, callback())
        fig.canvas.draw_idle()
    b.on_clicked(clicked)
    return b


def add_action(fig, rect, label, action):
    """A grey top-row action button (not a toggle). Errors are printed, never raised into the screen."""
    from matplotlib.widgets import Button
    b = Button(fig.add_axes(rect), label, color=GRID, hovercolor="#d6d5d0")
    b.label.set_fontsize(11)

    def clicked(_e):
        try:
            action()
        except Exception as exc:                     # never take the live screen down
            print(f"{label} failed: {type(exc).__name__}: {exc}")
        fig.canvas.draw_idle()
    b.on_clicked(clicked)
    return b


def add_oura_button(fig, rect):
    """'Display OURA data' button: opens the snapshot window. Keep the returned button referenced."""
    return add_action(fig, rect, "Display OURA data", open_oura_snapshot)


def _break_gaps(ts, ys):
    """Insert a NaN wherever consecutive samples are more than 1.5 steps apart, so a line stops at a gap."""
    if len(ts) < 3:
        return list(ts), list(ys)
    steps = np.diff([mdates_num(t) for t in ts])
    lim = 1.5 * float(np.median(steps))
    out_t, out_y = [ts[0]], [ys[0]]
    for k in range(1, len(ts)):
        if steps[k - 1] > lim:
            out_t.append(ts[k - 1] + (ts[k] - ts[k - 1]) / 2)
            out_y.append(np.nan)
        out_t.append(ts[k])
        out_y.append(ys[k])
    return out_t, out_y


class OuraView:
    """Static page: one Oura day. Single-series charts share one accent; text wears ink tokens."""

    finished = True

    def __init__(self, fig, v, source, compare=False):
        from datetime import timedelta, timezone
        import matplotlib.dates as mdates
        from hub.oura_app.report import day_lines
        self.fig = fig
        off = (v["night"] or {}).get("utc_offset", "+00:00")
        tz = timezone(timedelta(hours=int(off[:3]), minutes=int(off[0] + off[4:])))
        gs = fig.add_gridspec(4, 3, width_ratios=[3.0, 1.05, 1.05],
                              height_ratios=[1.1, 0.8, 0.8, 1.45] if compare else [1.15, 1, 1, 0.9],
                              left=0.06, right=0.99, top=0.85, bottom=0.07, hspace=0.8, wspace=0.12)
        fig.text(0.06, 0.955, f"Oura ring · night ending {v['day']}", color=INK, fontsize=16, weight="bold")
        if compare:
            fig.text(0.99, 0.955, "SAMPLE", ha="right", va="center", fontsize=18, weight="bold", color="#ffffff",
                     bbox=dict(boxstyle="round,pad=0.4", facecolor="#d03b3b", lw=0))
        fig.text(0.06, 0.92, f"{source}. Context only: Oura stages sleep from heart rate, HRV, movement and "
                 "temperature, not EEG; light = N1 + N2.", color=INK2, fontsize=9.5)
        fmt = mdates.DateFormatter("%H:%M", tz=tz)

        ax = fig.add_subplot(gs[0, 0])
        style_axes(ax)
        ax.set_title("Sleep stages (Oura, 30 s)", loc="left", color=INK, fontsize=11)
        ax.set_yticks(*OURA_TICKS)
        ax.set_ylim(-0.5, 3.5)
        hyp = v["hypnogram"]
        if hyp:
            ts = [h[0] for h in hyp] + [hyp[-1][0] + (hyp[1][0] - hyp[0][0] if len(hyp) > 1 else timedelta(0))]
            ys = [OURA_ROWS.get(s, 3) for _, s in hyp]
            ax.step(ts, ys + ys[-1:], where="post", color=GRID, lw=1.0, zorder=1)
            # one block per run of the same stage: sleep in the accent, awake in grey, so stretches read at a glance
            runs, i = [], 0
            while i < len(hyp):
                j = i
                while j + 1 < len(hyp) and hyp[j + 1][1] == hyp[i][1]:
                    j += 1
                runs.append((ts[i], ts[j + 1], hyp[i][1]))
                i = j + 1
            for t0, t1, s in runs:
                row = OURA_ROWS.get(s, 3)
                ax.fill_between([t0, t1], row - 0.32, row + 0.32, color=EXPERTS if s == "awake" else BOARD,
                                lw=0, zorder=2)
                if s == "deep":
                    ax.axvspan(t0, t1, color=BOARD, alpha=0.10, lw=0, zorder=0)
        ax.xaxis.set_major_formatter(fmt)
        self._series(fig.add_subplot(gs[1, 0], sharex=ax), v["hr"], "Heart rate through the night", "bpm", fmt)
        self._series(fig.add_subplot(gs[2, 0], sharex=ax), v["hrv"], "HRV through the night (RMSSD)", "ms", fmt)

        axd = fig.add_subplot(gs[3, 0])
        style_axes(axd, "min")
        tr = v["trend"][-30:]
        if compare:
            self._compare(axd, v, tr)
        else:
            axd.set_title("Deep sleep per night (Oura)", loc="left", color=INK, fontsize=11)
        if tr and not compare:
            x = np.arange(len(tr))
            vals = [r["deep_min"] for r in tr]
            axd.bar(x, vals, width=0.6, color=[BOARD if r["day"] == v["day"] else "#9ec3ec" for r in tr])
            axd.set_xticks(x, [r["day"][5:] for r in tr], fontsize=8)
            for xi, val in zip(x, vals):
                axd.text(xi, val, f"{val:.0f}", ha="center", va="bottom", color=INK2, fontsize=8)
            axd.set_ylim(0, max(vals) * 1.3 + 1)
            axd.set_xlim(-0.6, max(len(tr), 14) - 0.4)          # keep bars thin when there are few nights
            if len(tr) < 3:
                axd.text(0.99, 0.95, f"{len(tr)} night{'s' if len(tr) > 1 else ''} so far; fills in as the ring "
                         "syncs", color=MUTED, fontsize=9, ha="right", va="top", transform=axd.transAxes)

        rows = day_lines(v)
        cut = next((i for i, (lab, _) in enumerate(rows) if lab == "Readiness score"), len(rows))
        for col, chunk in ((1, rows[:cut]), (2, rows[cut:])):
            axt = fig.add_subplot(gs[:, col])
            axt.axis("off")
            y = 1.0
            for lab, val in chunk:
                sub = lab.startswith("  ")
                axt.text(0.0, y, lab.strip(), color=MUTED if sub else INK2, fontsize=8.5 if sub else 9.5,
                         va="top", transform=axt.transAxes)
                axt.text(1.0, y, val, color=INK, fontsize=8.5 if sub else 10.5, ha="right", va="top",
                         weight="normal" if sub else "bold", transform=axt.transAxes)
                y -= 0.03 if sub else 0.038
            if not chunk:
                axt.text(0, 1, "not pulled yet", color=MUTED, fontsize=9.5, va="top", transform=axt.transAxes)

    @staticmethod
    def _compare(ax, v, trend):
        """SAMPLE: deep sleep per night, Oura (this night, Farid's average) vs EEG scoring (Sleep-EDF averages)."""
        this = (v["summary"] or {}).get("deep_min")
        mean = float(np.mean([r["deep_min"] for r in trend])) if trend else None
        bars = [(f"Oura, this night ({v['day']})", this, BOARD),
                (f"Oura, your average ({len(trend)} nights)", mean, "#9ec3ec"),
                (f"EEG, sleep experts: Sleep-EDF average ({SLEEP_EDF_NIGHTS} nights)", SLEEP_EDF_DEEP_MIN, "#6a3fb5"),
                ("EEG, our model + rule A2: same Sleep-EDF nights", SLEEP_EDF_DEEP_MIN + MODEL_DEEP_BIAS_MIN,
                 "#a98ad8")]
        bars = [b for b in bars if b[1] is not None]
        x = np.arange(len(bars))
        ax.barh(x, [b[1] for b in bars], height=0.6, color=[b[2] for b in bars])
        ax.set_yticks([])
        ax.invert_yaxis()
        top = max(b[1] for b in bars)
        for xi, b in zip(x, bars):
            ax.text(b[1] + top * 0.015, xi, f"{b[1]:.0f} min   ·   {b[0]}", va="center", color=INK, fontsize=10)
        ax.set_xlim(0, top * 2.3)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("deep sleep per night (min)", color=INK2, fontsize=9)
        ax.set_ylabel("")
        ratio = (SLEEP_EDF_DEEP_MIN / mean) if mean else None
        ax.set_title("SAMPLE · deep sleep: Oura vs EEG scoring" + (f"  ·  EEG average {ratio:.1f}× Oura's" if ratio else ""),
                     loc="left", color=INK, fontsize=11)
        ax.figure.text(0.60, 0.09, textwrap.fill("SAMPLE comparison. EEG bars: Sleep-EDF reference (other people, "
                       "all ages; experts' average and our model on the same nights), not yet your headband. An "
                       "overnight headband recording is the next step.", 62),
                       ha="left", va="bottom", fontsize=9.5, color=INK2, style="italic")

    @staticmethod
    def _series(ax, pts, title, unit, fmt):
        style_axes(ax, unit)
        ax.set_title(title, loc="left", color=INK, fontsize=11)
        if pts:
            ts, ys = zip(*pts)
            ax.plot(*_break_gaps(ts, ys), color=BOARD, lw=2)        # no line across missing 5-min values
            i = int(np.argmin(ys)) if unit == "bpm" else int(np.argmax(ys))
            ax.plot([ts[i]], [ys[i]], "o", ms=7, color=BOARD, mec=SURFACE, mew=2)
            ax.set_title(f"{title}  ·  5-min values: {'lowest' if unit == 'bpm' else 'highest'} {ys[i]:.0f} {unit} "
                         f"at {fmt(mdates_num(ts[i]))}, mean {np.mean(ys):.0f}", loc="left", color=INK, fontsize=11)
            pad = (max(ys) - min(ys)) * 0.25 + 1
            ax.set_ylim(min(ys) - pad, max(ys) + pad)
        else:
            ax.text(0.5, 0.5, "no data for this night", color=MUTED, ha="center", va="center", transform=ax.transAxes)
        ax.xaxis.set_major_formatter(fmt)

    def on(self, _msg):
        pass

    def redraw(self):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("replay", help="board stages a replayed Sleep-EDF night")
    r.add_argument("--subject", type=int, default=20, help="Sleep-EDF SC subject (training used 0-19)")
    r.add_argument("--port", default="COM5", help="serial port, or 'none' to play the PC reference")
    r.add_argument("--max-epochs", type=int, default=0, help="0 = whole night")
    r.add_argument("--epoch-delay", type=float, default=0.0,
                   help="minimum seconds per epoch (the board alone takes ~0.4 s; default 0.25 with --port none)")
    l_ = sub.add_parser("live", help="live band powers from the board")
    l_.add_argument("--source", choices=LIVE_COMMANDS, default="fake")
    l_.add_argument("--port", default="COM5")
    l_.add_argument("--seconds", type=float, default=0, help="stop after this long (0 = until the window closes)")
    l_.add_argument("--log", type=Path, help="also write every board line, with the laptop's time, to this file")
    l_.add_argument("--guide", action="store_true",
                    help="spoken guidance: keep still while the eyes-open level is set, then close / open your eyes "
                         "every 40 s (cues also go to LOG.marks with --log)")
    l_.add_argument("--tone", action="store_true", help="start with the eyes-closed tone on (the button still switches it)")
    l_.add_argument("--no-eyes", action="store_true",
                    help="hide the Eyes: open / closed field and its tone button (emergency off)")
    o = sub.add_parser("oura", help="everything the Oura ring recorded for one night and day")
    o.add_argument("--day", help="YYYY-MM-DD (default: latest stored night; with --compare the best-scored night)")
    o.add_argument("--compare", action="store_true",
                   help="the 'Display OURA data' snapshot: SAMPLE deep-sleep comparison with Sleep-EDF EEG averages")
    src = o.add_mutually_exclusive_group()
    src.add_argument("--sandbox", action="store_true", help="Oura's sample data instead of the ring's")
    src.add_argument("--demo", action="store_true",
                     help="14 sample nights: Sleep-EDF expert stages, simulated heart rate and HRV (no personal data)")
    for p in (r, l_, o):
        p.add_argument("--save", type=Path, help="write a PNG at the end")
        p.add_argument("--headless", action="store_true", help="no window (needs --save)")
    a = ap.parse_args()
    if a.headless and not a.save:
        sys.exit("Error: --headless needs --save")

    import matplotlib
    if a.headless:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]

    fig = plt.figure(figsize=(14, 7.8), facecolor=SURFACE)
    try:
        fig.canvas.manager.set_window_title("XIAO EEG demo")
    except AttributeError:
        pass
    if a.mode == "oura":
        from hub.oura_app.config import DATA_DIR
        from hub.oura_app.data import LocalStore, day_view
        root = DEMO_DIR if a.demo else DATA_DIR / ("sandbox" if a.sandbox else "live")
        store = LocalStore(root)
        v = day_view(store, a.day or (best_oura_day(store) if a.compare else None))
        if not v["day"]:
            sys.exit("No Oura nights stored: run `python -m hub.oura_app pull` first"
                     + (" (or scripts/make_oura_demo.py for --demo)." if a.demo else "."))
        OuraView(fig, v, DEMO_SOURCE if a.demo else
                 "Oura sandbox (sample data)" if a.sandbox else "Farid's ring, via the Oura API v2",
                 compare=a.compare)
        if a.save:
            a.save.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(a.save, dpi=110, facecolor=SURFACE)
            print(f"saved {a.save}")
        if not a.headless:
            plt.show()
        return
    q, stop = queue.Queue(), threading.Event()
    if a.mode == "replay":
        view = ReplayView(fig)
        delay = a.epoch_delay if a.epoch_delay > 0 or a.port.lower() != "none" else 0.25
        if a.headless:
            delay = 0.0
        th = threading.Thread(target=replay_source, args=(q, stop, a.subject, a.max_epochs, a.port, delay), daemon=True)
    else:
        marks = Path(str(a.log) + ".marks") if (a.guide and a.log) else None
        if marks and marks.exists():
            marks.unlink()
        view = LiveView(fig, a.source, eyes=not a.no_eyes, guide=Guide(marks_path=marks) if a.guide else None)
        if a.tone and view.tone_button is not None:
            view.toggle_tone()
        th = threading.Thread(target=live_source, args=(q, stop, a.port, a.source, a.log), daemon=True)
    th.start()
    t_start = time.time()
    state = {"saved": False}

    def finished():
        if a.mode == "replay":
            return view.finished or (not th.is_alive() and q.empty())
        return (a.seconds > 0 and time.time() - t_start >= a.seconds) or not th.is_alive()

    def step(_frame=None):
        n = 0
        for _ in range(5000):
            try:
                view.on(q.get_nowait())
                n += 1
            except queue.Empty:
                break
        view.redraw()
        if finished() and not state["saved"]:
            stop.set()
            if a.save:
                a.save.parent.mkdir(parents=True, exist_ok=True)
                fig.savefig(a.save, dpi=110, facecolor=SURFACE)
                print(f"saved {a.save}")
            state["saved"] = True
        return n

    if a.headless:
        while not state["saved"]:
            time.sleep(0.2)
            step()
        th.join(timeout=5)
        return
    # Redraw only when new data arrived (live: one window per second), or every 3 s so "no data" still shows.
    # A full draw takes ~0.3 s; redrawing every 250 ms kept the GUI busy and made the window lag when dragged.
    last = {"draw": 0.0}

    def tick():
        n = step()
        if n or time.time() - last["draw"] >= 3.0:
            fig.canvas.draw_idle()
            last["draw"] = time.time()

    timer = fig.canvas.new_timer(interval=1000 if a.mode == "live" else 500)
    timer.add_callback(tick)
    timer.start()
    def on_close(_e):
        if isinstance(view, LiveView):
            view.tone.update(False)                # never leave the tone looping after the window closes
        if a.save and not state["saved"]:          # live mode without --seconds: save when the window closes
            a.save.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(a.save, dpi=110, facecolor=SURFACE)
            print(f"saved {a.save}")
            state["saved"] = True
        stop.set()

    fig.canvas.mpl_connect("close_event", on_close)
    plt.show()
    stop.set()
    th.join(timeout=3)


if __name__ == "__main__":
    main()
