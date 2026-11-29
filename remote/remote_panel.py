"""NetherGate Remote Panel - a local operator panel for an existing Radmin session.

This does NOT open ports or listen for connections.  The two PCs are already
connected with Radmin; this window runs on the remote PC and is driven through
that existing desktop session.  A large STOP CONTROL button is always visible.
"""
from __future__ import annotations

import os
import platform
import queue
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

try:
    from PIL import ImageGrab
except Exception:  # screenshot tool is optional if Pillow is unavailable
    ImageGrab = None


def resource_path(name: str) -> Path:
    base = getattr(sys, "_MEIPASS", None) or str(Path(__file__).resolve().parent)
    return Path(base) / name


def local_ips() -> list[str]:
    found = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip not in found and not ip.startswith("127."):
                found.append(ip)
    except Exception:
        pass
    if not found:
        found.append("127.0.0.1")
    return found


def system_info() -> str:
    return "\n".join([
        f"Hostname:       {socket.gethostname()}",
        f"User:           {os.environ.get('USERNAME', 'unknown')}",
        f"OS:             {platform.platform()}",
        f"Python:         {platform.python_version()}",
        f"Local IPs:      {', '.join(local_ips())}",
        f"Working folder: {Path.cwd()}",
        f"Session:        Radmin connection already active (no listener in this app)",
    ])


def list_folder(folder: Path) -> str:
    if not folder.is_dir():
        return f"Not a folder: {folder}"
    rows = []
    for item in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        kind = "DIR " if item.is_dir() else "FILE"
        size = "" if item.is_dir() else f"{item.stat().st_size:,} B"
        rows.append(f"{kind}  {size:>12}  {item.name}")
    return f"Folder: {folder}\nItems: {len(rows)}\n\n" + "\n".join(rows)


def read_text(path: Path, limit: int = 40_000) -> str:
    if not path.is_file():
        return f"Not a file: {path}"
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("cp1251", errors="replace")
    truncated = len(text) > limit
    return text[:limit] + ("\n\n[truncated]" if truncated else "")


def write_text(path: Path, text: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return f"Saved: {path} ({len(text):,} chars)"


def search_text(folder: Path, query: str, max_hits: int = 200) -> str:
    if not folder.is_dir():
        return f"Not a folder: {folder}"
    needle = query.lower()
    hits = []
    for path in folder.rglob("*"):
        if len(hits) >= max_hits:
            break
        if not path.is_file() or path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if needle in text.lower():
            hits.append(str(path))
    return f"Matches for '{query}' in {folder}: {len(hits)}\n\n" + "\n".join(hits)


def execute_command(command: str, cwd: Path | None, stop_event: threading.Event,
                    timeout: float = 120.0) -> str:
    """Run one operator command, stoppable from the panel."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.Popen(
        command,
        shell=True,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        creationflags=flags,
    )
    started = time.time()
    while proc.poll() is None:
        if stop_event.is_set():
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
            return "[command stopped]\n"
        if time.time() - started > timeout:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
            return f"[command timed out after {int(timeout)}s]\n"
        time.sleep(0.1)
    out = proc.stdout.read() if proc.stdout else ""
    return out + f"\n[exit={proc.returncode}]"


def take_screenshot(destination: Path) -> str:
    if ImageGrab is None:
        return "Screenshot unavailable: Pillow is not installed."
    destination.parent.mkdir(parents=True, exist_ok=True)
    ImageGrab.grab().save(destination)
    return f"Screenshot saved: {destination}"


class RemotePanel(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("NetherGate Remote Panel")
        self.geometry("1000x680")
        self.minsize(860, 560)
        self.configure(bg="#11151f")

        self.stop_event = threading.Event()
        self.results: queue.Queue = queue.Queue()
        self.busy = False
        self.folder_var = tk.StringVar(value=str(Path.home()))
        self.command_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready. Radmin session is already active.")

        icon = resource_path("app.ico")
        if icon.is_file():
            try:
                self.iconbitmap(default=str(icon))
            except Exception:
                pass
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "NetherGate.RemotePanel"
            )
        except Exception:
            pass

        self._build_menu()
        self._build_ui()
        self.bind("<Escape>", lambda _event: self._emergency_stop())
        self.after(100, self._poll)

    def _build_menu(self) -> None:
        menubar = tk.Menu(self)
        session = tk.Menu(menubar, tearoff=False)
        session.add_command(label="Radmin: already connected", command=self._show_session)
        session.add_command(label="Copy local IP", command=self._copy_ip)
        session.add_separator()
        session.add_command(label="STOP CONTROL / EXIT", command=self._emergency_stop)
        menubar.add_cascade(label="Session", menu=session)

        tools = tk.Menu(menubar, tearoff=False)
        for label, command in (
            ("System info", self._system_info),
            ("Refresh files", self._refresh_files),
            ("Search text", self._search),
            ("Screenshot", self._screenshot),
            ("Process list", self._processes),
        ):
            tools.add_command(label=label, command=command)
        menubar.add_cascade(label="Tools", menu=tools)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="About", command=self._show_session)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menubar)

    def _build_ui(self) -> None:
        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        left = ttk.Frame(main, width=250)
        left.pack(side="left", fill="y", padx=(0, 10))
        right = ttk.Frame(main)
        right.pack(side="right", fill="both", expand=True)

        ttk.Label(left, text="Workspace", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=6)
        self.folder_entry = ttk.Entry(row, textvariable=self.folder_var, width=22)
        self.folder_entry.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="…", width=3, command=self._browse).pack(side="left", padx=(4, 0))

        self.file_list = tk.Listbox(left, height=18, bg="#171c28", fg="#dce6fa",
                                    selectbackground="#3559a8", relief="flat")
        self.file_list.pack(fill="both", expand=True, pady=6)

        buttons = [
            ("System info", self._system_info),
            ("Refresh files", self._refresh_files),
            ("Preview file", self._preview),
            ("Save output…", self._save_output),
            ("Search text…", self._search),
            ("Screenshot…", self._screenshot),
            ("Process list", self._processes),
            ("Open selected", self._open_selected),
        ]
        for label, command in buttons:
            ttk.Button(left, text=label, command=command).pack(fill="x", pady=2)

        stop = tk.Button(left, text="STOP CONTROL / EXIT", bg="#b3261e", fg="white",
                         font=("Segoe UI", 10, "bold"), command=self._emergency_stop)
        stop.pack(fill="x", pady=(12, 0))

        ttk.Label(right, text="Output", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.output = scrolledtext.ScrolledText(
            right, bg="#0d1017", fg="#dce6fa", insertbackground="#dce6fa",
            font=("Consolas", 10), relief="flat", wrap="word",
        )
        self.output.pack(fill="both", expand=True, pady=6)

        cmd_row = ttk.Frame(right)
        cmd_row.pack(fill="x")
        ttk.Label(cmd_row, text="Command:").pack(side="left")
        self.command_entry = ttk.Entry(cmd_row, textvariable=self.command_var)
        self.command_entry.pack(side="left", fill="x", expand=True, padx=6)
        self.run_button = ttk.Button(cmd_row, text="Run", command=self._run_command)
        self.run_button.pack(side="left")
        ttk.Button(cmd_row, text="Stop cmd", command=self._stop_command).pack(side="left", padx=4)

        ttk.Label(right, textvariable=self.status_var, font=("Segoe UI", 9),
                  foreground="#93a0bb").pack(anchor="w", pady=(6, 0))

    def _log(self, text: str) -> None:
        self.output.insert("end", text.rstrip() + "\n")
        self.output.see("end")

    def _workspace(self) -> Path:
        return Path(self.folder_var.get().strip() or Path.home()).expanduser()

    def _selected_path(self) -> Path | None:
        selection = self.file_list.curselection()
        if not selection:
            return None
        return self._workspace() / str(self.file_list.get(selection[0])).split("  ")[-1]

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=str(self._workspace()))
        if chosen:
            self.folder_var.set(chosen)
            self._refresh_files()

    def _show_session(self) -> None:
        messagebox.showinfo(
            "NetherGate Remote",
            "The two PCs are already connected through Radmin.\n\n"
            "This panel runs locally on the remote PC and is operated through "
            "that existing Radmin desktop. It does not open a port or accept "
            "network connections.\n\n"
            "Use STOP CONTROL / EXIT at any time to close the panel and cancel "
            "a running command.",
            parent=self,
        )

    def _copy_ip(self) -> None:
        self.clipboard_clear()
        self.clipboard_append(", ".join(local_ips()))
        self.status_var.set("Local IP copied to clipboard.")

    def _system_info(self) -> None:
        self._log(system_info())
        self.status_var.set("System info ready.")

    def _refresh_files(self) -> None:
        folder = self._workspace()
        self._log(list_folder(folder))
        self.file_list.delete(0, "end")
        if folder.is_dir():
            for item in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                self.file_list.insert("end", item.name)
        self.status_var.set(f"Folder: {folder}")

    def _preview(self) -> None:
        path = self._selected_path()
        if path is None:
            messagebox.showinfo("NetherGate Remote", "Select a file first.", parent=self)
            return
        self._log(f"--- {path} ---\n{read_text(path)}")
        self.status_var.set(f"Previewed: {path.name}")

    def _save_output(self) -> None:
        target = filedialog.asksaveasfilename(
            title="Save output", defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if target:
            self._log(write_text(Path(target), self.output.get("1.0", "end")))

    def _search(self) -> None:
        query = simpledialog.askstring("Search text", "Text to find:", parent=self)
        if query:
            self._log(search_text(self._workspace(), query))
            self.status_var.set("Search complete.")

    def _screenshot(self) -> None:
        target = filedialog.asksaveasfilename(
            title="Save screenshot", defaultextension=".png",
            filetypes=[("PNG images", "*.png")],
        )
        if target:
            self._log(take_screenshot(Path(target)))

    def _processes(self) -> None:
        self._dispatch_command("tasklist")

    def _open_selected(self) -> None:
        path = self._selected_path()
        if path is None:
            messagebox.showinfo("NetherGate Remote", "Select a file first.", parent=self)
            return
        try:
            os.startfile(str(path))  # type: ignore[attr-defined]
            self.status_var.set(f"Opened: {path.name}")
        except Exception as exc:
            self._log(f"Could not open: {exc}")

    def _dispatch_command(self, command: str) -> None:
        if self.busy:
            self.status_var.set("A command is already running.")
            return
        self.busy = True
        self.stop_event.clear()
        self.run_button.configure(state="disabled")
        self._log(f"> {command}")
        worker = threading.Thread(
            target=self._command_worker, args=(command,), daemon=True
        )
        worker.start()

    def _command_worker(self, command: str) -> None:
        try:
            result = execute_command(command, self._workspace(), self.stop_event)
        except Exception as exc:
            result = f"Command error: {exc}\n"
        self.results.put(("output", result))

    def _run_command(self) -> None:
        command = self.command_var.get().strip()
        if not command:
            return
        self._dispatch_command(command)

    def _stop_command(self) -> None:
        self.stop_event.set()
        self.status_var.set("Stopping command…")

    def _emergency_stop(self) -> None:
        self.stop_event.set()
        self.status_var.set("STOP CONTROL - closing panel")
        self.after(250, self.destroy)

    def _poll(self) -> None:
        while not self.results.empty():
            kind, value = self.results.get()
            if kind == "output":
                self._log(value)
                self.busy = False
                self.run_button.configure(state="normal")
                self.status_var.set("Command finished.")
        self.after(100, self._poll)


def selftest() -> int:
    info = system_info()
    assert "Hostname:" in info and "Radmin" in info
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        target = root / "note.txt"
        write_text(target, "remote panel selftest")
        assert read_text(target).strip() == "remote panel selftest"
        assert str(target) in search_text(root, "selftest")
        result = execute_command("echo remote-ok", root, threading.Event(), timeout=10)
        assert "remote-ok" in result and "[exit=0]" in result
        shot = root / "shot.png"
        screen = take_screenshot(shot)
        if "saved" in screen:
            assert shot.is_file() and shot.stat().st_size > 0
        assert list_folder(root).startswith("Folder:")
    return 0


def main() -> None:
    if "--selftest" in sys.argv:
        raise SystemExit(selftest())
    RemotePanel().mainloop()


if __name__ == "__main__":
    main()
