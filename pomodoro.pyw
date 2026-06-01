"""
Pomodoro Timer - Desktop Application
Double-click to run, or use 启动番茄钟.bat
"""
import tkinter as tk
from tkinter import ttk
import threading
import time
import json
import os
import sys
from datetime import date

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(APP_DIR, "pomodoro_data.json")

# ── Color scheme ──────────────────────────────────────────
C_BG = "#1a1a2e"
C_SURFACE = "#16213e"
C_SURFACE_DARK = "#0f0f23"
C_PRIMARY = "#e94560"
C_PRIMARY_HOVER = "#d63851"
C_BREAK = "#4ecca3"
C_TEXT = "#ffffff"
C_TEXT_MUTED = "#888888"
C_TEXT_DIM = "#555555"

# ── Timer settings ────────────────────────────────────────
MODES = {
    "work":  ("工作",   25 * 60, C_PRIMARY),
    "short": ("短休息",  5 * 60, C_BREAK),
    "long":  ("长休息", 15 * 60, C_BREAK),
}

TICK_MS = 200  # ui refresh interval
FONT_TIME = ("Segoe UI", 54, "bold")
FONT_STATUS = ("Segoe UI", 11)
FONT_BTN = ("Segoe UI", 13, "bold")
FONT_TAB = ("Segoe UI", 11)
FONT_COUNT = ("Segoe UI", 10)


def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"sessions": 0, "date": ""}


def save_data(sessions):
    with open(DATA_FILE, "w") as f:
        json.dump({"sessions": sessions, "date": str(date.today())}, f)


class PomodoroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("番茄钟")
        self.root.configure(bg=C_BG)
        self.root.resizable(False, False)

        # Center on screen
        w, h = 380, 520
        ws = self.root.winfo_screenwidth()
        hs = self.root.winfo_screenheight()
        x = (ws - w) // 2
        y = (hs - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

        # Always-on-top toggle
        self.always_on_top = tk.BooleanVar(value=False)
        self._bind_always_on_top()

        # State
        self.mode = "work"
        self.seconds = MODES["work"][1]
        self.total = MODES["work"][1]
        self.timer_running = False
        self.timer_id = None

        data = load_data()
        self.sessions = data["sessions"] if data["date"] == str(date.today()) else 0
        if data["date"] != str(date.today()):
            save_data(self.sessions)

        self._build_ui()
        self._draw_ring(100)
        self._update_display()
        self.root.mainloop()

    def _bind_always_on_top(self):
        def toggle():
            self.root.attributes("-topmost", self.always_on_top.get())

        self.root.bind("<Control-t>", lambda e: self.always_on_top.set(not self.always_on_top.get()) or toggle())
        self.always_on_top.trace_add("write", lambda *_: toggle())

    # ── UI Construction ────────────────────────────────────
    def _build_ui(self):
        # Tabs
        tab_frame = tk.Frame(self.root, bg=C_SURFACE_DARK)
        tab_frame.place(x=20, y=20, width=340, height=44)
        tab_frame.pack_propagate(False)

        self.tab_btns = {}
        for i, (key, (label, _, _)) in enumerate(MODES.items()):
            btn = tk.Button(
                tab_frame, text=label, font=FONT_TAB, relief="flat",
                bg=C_SURFACE_DARK, fg=C_TEXT_MUTED,
                activebackground=C_PRIMARY, activeforeground="white",
                cursor="hand2", borderwidth=0,
                command=lambda k=key: self._switch_mode(k),
            )
            btn.place(x=4 + i * 112, y=4, width=108, height=36)
            self.tab_btns[key] = btn

        self._set_active_tab("work")

        # Canvas ring
        self.canvas = tk.Canvas(
            self.root, width=240, height=240,
            bg=C_BG, highlightthickness=0,
        )
        self.canvas.place(x=70, y=90)

        # Time label (inside ring)
        self.time_label = tk.Label(
            self.root, text="25:00", font=FONT_TIME,
            bg=C_BG, fg=C_TEXT,
        )
        self.time_label.place(x=70, y=160, width=240, height=60)

        # Status label
        self.status_label = tk.Label(
            self.root, text="专注", font=FONT_STATUS,
            bg=C_BG, fg=C_TEXT_MUTED,
        )
        self.status_label.place(x=70, y=220, width=240, height=20)

        # Buttons
        btn_frame = tk.Frame(self.root, bg=C_BG)
        btn_frame.place(x=40, y=360, width=300, height=44)

        self.start_btn = tk.Button(
            btn_frame, text="开始", font=FONT_BTN, relief="flat",
            bg=C_PRIMARY, fg="white", activebackground=C_PRIMARY_HOVER,
            activeforeground="white", cursor="hand2", borderwidth=0,
            command=self._toggle_timer,
        )
        self.start_btn.place(x=0, y=0, width=180, height=44)

        self.reset_btn = tk.Button(
            btn_frame, text="重置", font=FONT_BTN, relief="flat",
            bg=C_SURFACE_DARK, fg=C_TEXT_MUTED,
            activebackground="#1a1a3e", activeforeground="#ccc",
            cursor="hand2", borderwidth=0,
            command=self._reset,
        )
        self.reset_btn.place(x=190, y=0, width=110, height=44)

        # Session counter
        self.count_label = tk.Label(
            self.root, text=f"今日完成 {self.sessions} 个番茄",
            font=FONT_COUNT, bg=C_BG, fg=C_TEXT_DIM,
        )
        self.count_label.place(x=70, y=430, width=240, height=20)

        # Bottom bar
        bottom = tk.Frame(self.root, bg=C_SURFACE_DARK, height=36)
        bottom.place(x=0, y=484, width=380, height=36)

        tk.Label(
            bottom, text="Ctrl+T 窗口置顶", font=("Segoe UI", 8),
            bg=C_SURFACE_DARK, fg=C_TEXT_DIM,
        ).place(x=12, y=10)

        self.top_indicator = tk.Label(
            bottom, text="", font=("Segoe UI", 8),
            bg=C_SURFACE_DARK, fg=C_PRIMARY,
        )
        self.top_indicator.place(x=340, y=10)

    def _set_active_tab(self, mode_key):
        for key, btn in self.tab_btns.items():
            if key == mode_key:
                btn.configure(bg=C_PRIMARY, fg="white")
            else:
                btn.configure(bg=C_SURFACE_DARK, fg=C_TEXT_MUTED)

    # ── Timer Logic ────────────────────────────────────────
    def _switch_mode(self, mode_key):
        if self.timer_running:
            self._stop_timer()
        self.mode = mode_key
        self.seconds = MODES[mode_key][1]
        self.total = MODES[mode_key][1]
        self._set_active_tab(mode_key)
        self.status_label.configure(text=MODES[mode_key][0])
        self._update_display()
        self._draw_ring(100)

    def _toggle_timer(self):
        if self.timer_running:
            self._stop_timer()
        else:
            self._start_timer()

    def _start_timer(self):
        self.timer_running = True
        self.start_btn.configure(text="暂停", bg=C_PRIMARY_HOVER)
        self._tick()

    def _stop_timer(self):
        self.timer_running = False
        self.start_btn.configure(text="开始", bg=C_PRIMARY)

    def _tick(self):
        if not self.timer_running:
            return

        self.seconds -= 1
        self._update_display()

        pct = (self.seconds / self.total) * 100
        self._draw_ring(pct)

        if self.seconds <= 0:
            self._on_complete()
            return

        self.timer_id = self.root.after(TICK_MS, self._tick)

    def _reset(self):
        self._stop_timer()
        self.seconds = MODES[self.mode][1]
        self.total = MODES[self.mode][1]
        self._update_display()
        self._draw_ring(100)

    def _on_complete(self):
        self._stop_timer()

        if self.mode == "work":
            self.sessions += 1
            save_data(self.sessions)
            self.count_label.configure(text=f"今日完成 {self.sessions} 个番茄")

        # Flash window to grab attention
        try:
            self.root.attributes("-topmost", True)
            self.root.after(200, lambda: self.root.attributes("-topmost", self.always_on_top.get()))
        except Exception:
            pass

        # Show completion in UI
        self.time_label.configure(fg=C_PRIMARY if self.mode == "work" else C_BREAK)

        # Auto-switch after short delay
        next_mode = "short" if self.mode == "work" else "work"
        self.root.after(1500, lambda: self._switch_mode(next_mode))

    # ── Drawing ────────────────────────────────────────────
    def _draw_ring(self, pct):
        self.canvas.delete("ring")
        color = MODES[self.mode][2]
        x0, y0, x1, y1 = 10, 10, 230, 230
        extent = -(pct / 100) * 360  # negative = counter-clockwise from top

        # Background ring
        self.canvas.create_arc(
            x0, y0, x1, y1, start=90, extent=-359.9,
            width=20, outline=C_SURFACE_DARK, style="arc",
            tags="ring",
        )
        # Progress ring
        if pct > 0:
            self.canvas.create_arc(
                x0, y0, x1, y1, start=90, extent=extent,
                width=20, outline=color, style="arc",
                tags="ring",
            )

    def _update_display(self):
        m = self.seconds // 60
        s = self.seconds % 60
        self.time_label.configure(text=f"{m:02d}:{s:02d}")
        if self.seconds > 0:
            self.time_label.configure(fg=C_TEXT)


if __name__ == "__main__":
    PomodoroApp()
