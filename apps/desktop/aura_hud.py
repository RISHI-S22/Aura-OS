import ctypes
import ctypes.wintypes
import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request

API_BASE = "http://127.0.0.1:8000"
HOTKEY_ID = 1
MOD_ALT = 0x0001
VK_SPACE = 0x20
WM_HOTKEY = 0x0312


def api_request(path: str, payload: dict | None = None, method: str | None = None, timeout: int = 60) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req_method = method or ("POST" if payload is not None else "GET")
    req = urllib.request.Request(f"{API_BASE}{path}", data=data, headers=headers, method=req_method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


class AuraDesktopHUD:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("AURA-OS HUD")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", 0.94)
        self.root.configure(bg="#090d16")

        self.width = 680
        self.collapsed_h = 62
        self.expanded_h = 240
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self.pos_x = (screen_w - self.width) // 2
        self.pos_y = screen_h - 300
        self.root.geometry(f"{self.width}x{self.collapsed_h}+{self.pos_x}+{self.pos_y}")

        self.visible = True
        self.pending_session_id = None
        self.live_var = tk.BooleanVar(value=True)

        self._build_ui()
        self._bind_drag()
        self._ensure_backend()
        threading.Thread(target=self._hotkey_listener, daemon=True).start()

    def _build_ui(self):
        outer = tk.Frame(self.root, bg="#0f172a", highlightbackground="#06b6d4", highlightthickness=1)
        outer.pack(fill="both", expand=True)

        top = tk.Frame(outer, bg="#0f172a", height=58)
        top.pack(fill="x", padx=10, pady=6)

        self.badge = tk.Label(
            top, text="AURA", fg="#22d3ee", bg="#082f49",
            font=("Segoe UI", 9, "bold"), padx=8, pady=4
        )
        self.badge.pack(side="left", padx=(0, 8))

        self.entry = tk.Entry(
            top, bg="#070b14", fg="#f8fafc", insertbackground="#22d3ee",
            relief="flat", font=("Segoe UI", 11)
        )
        self.entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        self.entry.insert(0, "Ask AURA to control apps, web, or code... (Alt+Space to hide)")
        self.entry.bind("<FocusIn>", self._clear_placeholder)
        self.entry.bind("<Return>", lambda _e: self.dispatch_command())
        self.entry.bind("<Escape>", lambda _e: self.emergency_stop())

        self.live_chk = tk.Checkbutton(
            top, text="LIVE", variable=self.live_var,
            fg="#34d399", bg="#0f172a", selectcolor="#070b14",
            activebackground="#0f172a", activeforeground="#34d399",
            font=("Segoe UI", 8, "bold")
        )
        self.live_chk.pack(side="left", padx=(0, 6))

        self.run_btn = tk.Button(
            top, text="Run", command=self.dispatch_command,
            bg="#06b6d4", fg="#041019", activebackground="#22d3ee",
            relief="flat", font=("Segoe UI", 9, "bold"), padx=12, pady=4, cursor="hand2"
        )
        self.run_btn.pack(side="left", padx=(0, 4))

        self.stop_btn = tk.Button(
            top, text="STOP", command=self.emergency_stop,
            bg="#4c0519", fg="#fecdd3", activebackground="#e11d48",
            relief="flat", font=("Segoe UI", 8, "bold"), padx=8, pady=4, cursor="hand2"
        )
        self.stop_btn.pack(side="left")

        self.status_bar = tk.Frame(outer, bg="#070b14")
        self.status_lbl = tk.Label(
            self.status_bar, text="Ready.", fg="#94a3b8", bg="#070b14",
            font=("Consolas", 9), anchor="w", justify="left"
        )
        self.status_lbl.pack(side="left", fill="x", expand=True, padx=10, pady=4)

        self.approve_btn = tk.Button(
            self.status_bar, text="Approve & Resume", command=self.approve_session,
            bg="#f59e0b", fg="#000000", relief="flat",
            font=("Segoe UI", 8, "bold"), padx=10, pady=2, cursor="hand2"
        )

        self.log_box = tk.Text(
            outer, bg="#030712", fg="#67e8f9", relief="flat",
            font=("Consolas", 9), height=8, wrap="word"
        )

    def _clear_placeholder(self, _event):
        if self.entry.get().startswith("Ask AURA to control"):
            self.entry.delete(0, tk.END)

    def _bind_drag(self):
        def start_drag(event):
            self._drag_x = event.x
            self._drag_y = event.y

        def on_drag(event):
            x = self.root.winfo_x() + event.x - self._drag_x
            y = self.root.winfo_y() + event.y - self._drag_y
            self.root.geometry(f"+{x}+{y}")

        self.badge.bind("<Button-1>", start_drag)
        self.badge.bind("<B1-Motion>", on_drag)

    def _expand(self, show_approve: bool = False):
        self.root.geometry(f"{self.width}x{self.expanded_h}")
        self.status_bar.pack(fill="x", padx=1, pady=(0, 2))
        if show_approve:
            self.approve_btn.pack(side="right", padx=8, pady=2)
        else:
            self.approve_btn.pack_forget()
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(2, 8))

    def _set_log(self, status: str, body: str, approve: bool = False):
        self._expand(show_approve=approve)
        self.status_lbl.config(text=status)
        self.log_box.delete("1.0", tk.END)
        self.log_box.insert(tk.END, body)

    def _ensure_backend(self):
        def _boot():
            try:
                api_request("/api/v1/health", timeout=2)
                self.root.after(0, lambda: self.badge.config(text="AURA ?", fg="#34d399"))
            except Exception:
                self.root.after(0, lambda: self.badge.config(text="BOOTING", fg="#fbbf24"))
                subprocess.Popen(
                    [sys.executable, "-m", "uvicorn", "aura.api.main:app", "--host", "127.0.0.1", "--port", "8000"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                for _ in range(20):
                    time.sleep(0.5)
                    try:
                        api_request("/api/v1/health", timeout=2)
                        self.root.after(0, lambda: self.badge.config(text="AURA ?", fg="#34d399"))
                        return
                    except Exception:
                        continue
                self.root.after(0, lambda: self.badge.config(text="OFFLINE", fg="#fb7185"))

        threading.Thread(target=_boot, daemon=True).start()

    def _hotkey_listener(self):
        user32 = ctypes.windll.user32
        if not user32.RegisterHotKey(None, HOTKEY_ID, MOD_ALT, VK_SPACE):
            return
        msg = ctypes.wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    self.root.after(0, self.toggle_visibility)
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)

    def toggle_visibility(self):
        if self.visible:
            self.root.withdraw()
            self.visible = False
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", True)
            self.entry.focus_force()
            self.visible = True

    def dispatch_command(self):
        cmd = self.entry.get().strip()
        if not cmd or cmd.startswith("Ask AURA to control"):
            return
        live_mode = bool(self.live_var.get())
        self.run_btn.config(state="disabled", text="...")
        self._set_log(f"Executing ({'LIVE' if live_mode else 'DRY-RUN'})...", f"Command: {cmd}")

        def _worker():
            try:
                res = api_request("/api/v1/commands", {"command": cmd, "live_mode": live_mode}, timeout=90)
                status = res.get("status", "unknown")
                if status == "pending_approval":
                    self.pending_session_id = res.get("session_id")
                    summary = json.dumps(res.get("plan", []), indent=2)
                    self.root.after(
                        0,
                        lambda: self._set_log(
                            f"Paused at approval gate (session {self.pending_session_id})", summary, approve=True
                        ),
                    )
                else:
                    artifacts = res.get("artifacts", {})
                    pretty = json.dumps(artifacts, indent=2) if artifacts else json.dumps(res, indent=2)
                    self.root.after(0, lambda: self._set_log(f"Status: {status.upper()}", pretty, approve=False))
            except Exception as exc:
                self.root.after(0, lambda: self._set_log("Execution Error", str(exc), approve=False))
            finally:
                self.root.after(0, lambda: self.run_btn.config(state="normal", text="Run"))

        threading.Thread(target=_worker, daemon=True).start()

    def approve_session(self):
        if not self.pending_session_id:
            return
        sid = self.pending_session_id
        self.pending_session_id = None
        self._set_log(f"Resuming approved session {sid}...", "Executing gated action...")

        def _worker():
            try:
                res = api_request(f"/api/v1/sessions/{sid}/resume", method="POST", timeout=90)
                pretty = json.dumps(res.get("artifacts", res), indent=2)
                self.root.after(0, lambda: self._set_log("Approved & Completed", pretty, approve=False))
            except Exception as exc:
                self.root.after(0, lambda: self._set_log("Resume Error", str(exc), approve=False))

        threading.Thread(target=_worker, daemon=True).start()

    def emergency_stop(self):
        def _worker():
            try:
                res = api_request("/api/v1/emergency-stop", method="POST", timeout=5)
                self.root.after(0, lambda: self._set_log("EMERGENCY STOP TRIGGERED", json.dumps(res, indent=2)))
            except Exception as exc:
                self.root.after(0, lambda: self._set_log("Emergency Stop Error", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def run(self):
        self.entry.focus_force()
        self.root.mainloop()


if __name__ == "__main__":
    AuraDesktopHUD().run()
