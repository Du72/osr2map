#!/usr/bin/env python3
"""Window for osr_hash.py: list the beatmaps your replays need but you don't have."""
import contextlib
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import osr_hash
from osdb import write_osdb

CONFIG = Path(os.environ.get("APPDATA", Path.home())) / "osr2map.json"
OLD_CONFIG = CONFIG.with_name("osu_missing_maps.json")  # settings from the old name


def lookup(checksum, token):
    """Return (description, link, details for the export)."""
    data = osr_hash.get_json(
        f"{osr_hash.SITE}/api/v2/beatmaps/lookup?checksum={checksum}", token=token)
    info = data.get("beatmapset") or {}
    name = f"{info.get('artist', '?')} - {info.get('title', '?')} [{data.get('version', '?')}]"
    details = {
        "map_id": data["id"], "set_id": data["beatmapset_id"],
        "artist": info.get("artist", ""), "title": info.get("title", ""),
        "diff": data.get("version", ""), "mode": data.get("mode_int", 0),
        "stars": float(data.get("difficulty_rating", 0)),
    }
    return name, f"{osr_hash.SITE}/beatmapsets/{data['beatmapset_id']}", details


class Log:
    """Forwards the script's error messages to the window."""
    def __init__(self, events):
        self.events = events

    def write(self, text):
        if text.strip():
            self.events.put(("row", text.strip(), "", ""))

    def flush(self):
        pass


def scan(songs, replays, events):
    """Runs in a background thread, so it only talks to the window through events."""
    try:
        with contextlib.redirect_stderr(Log(events)):
            events.put(("status", "Reading your Songs folder (this can take a few minutes)"))
            owned = osr_hash.local_hashes(Path(songs))
            if not owned:
                events.put(("done", "No .osu files found. Check the Songs folder."))
                return

            missing, bad = {}, 0
            for file in replays:
                try:
                    checksum = osr_hash.beatmap_hash(file)
                    if checksum not in owned:
                        missing[checksum] = file.name
                except (OSError, ValueError) as e:
                    bad += 1
                    events.put(("row", str(e), file.name, ""))

            token = osr_hash.get_token() if missing else None
            for i, (checksum, replay) in enumerate(missing.items(), 1):
                events.put(("status", f"Looking up map {i} of {len(missing)}"))
                details = {}
                try:
                    name, link, details = lookup(checksum, token)
                except (OSError, ValueError, KeyError) as e:
                    name, link = f"Lookup failed: {e}", ""
                    if getattr(e, "code", None) == 404:
                        name = "Not found (map updated or never uploaded)"
                events.put(("row", name, replay, link))
                events.put(("map", {"md5": checksum, **details}))
                if i < len(missing):
                    time.sleep(1)  # stay within the osu! API rate limit

            note = f", {bad} unreadable" if bad else ""
            events.put(("done", f"{len(replays)} replays checked, {len(missing)} maps missing{note}."))
    except SystemExit as e:  # get_token() reports login problems this way
        events.put(("done", str(e)))
    except Exception as e:
        events.put(("done", f"Stopped: {e}"))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("osr2map")
        folder = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        try:
            self.iconbitmap(default=str(folder / "icon.ico"))
        except tk.TclError:
            pass  # run without a custom icon if the file is missing
        self.geometry("820x520")
        self.minsize(640, 420)
        self.events = queue.Queue()
        self.replays = []
        self.maps = []  # missing maps from the last scan
        try:
            saved = json.loads((CONFIG if CONFIG.exists() else OLD_CONFIG).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        default_songs = Path(os.environ.get("LOCALAPPDATA", "")) / "osu!" / "Songs"
        self.songs = tk.StringVar(value=saved.get(
            "songs", str(default_songs) if default_songs.is_dir() else ""))
        self.client_id = tk.StringVar(value=saved.get("id", os.environ.get("OSU_CLIENT_ID", "")))
        self.secret = tk.StringVar(value=saved.get("secret", os.environ.get("OSU_CLIENT_SECRET", "")))
        self.picked = tk.StringVar(value="No replays chosen")
        self.status = tk.StringVar(value="Choose your replays, then press Find missing maps.")

        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(5, weight=1)

        for row, (label, var, hide) in enumerate([
                ("Songs folder", self.songs, ""),
                ("Client ID", self.client_id, ""),
                ("Client secret", self.secret, "•")]):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(frame, textvariable=var, show=hide).grid(row=row, column=1, sticky="ew", padx=8)
        ttk.Button(frame, text="Browse", command=self.pick_songs).grid(row=0, column=2, sticky="ew")

        ttk.Label(frame, text="Replays").grid(row=3, column=0, sticky="w", pady=3)
        ttk.Label(frame, textvariable=self.picked).grid(row=3, column=1, sticky="w", padx=8)
        ttk.Button(frame, text="Choose files", command=self.pick_files).grid(row=3, column=2, sticky="ew")
        ttk.Button(frame, text="Choose folder", command=self.pick_folder).grid(row=3, column=3, padx=(6, 0))

        self.run = ttk.Button(frame, text="Find missing maps", command=self.start)
        self.run.grid(row=4, column=0, columnspan=4, sticky="ew", pady=8)

        self.table = ttk.Treeview(frame, columns=("map", "replay", "link"), show="headings")
        for col, text, width in [("map", "Missing map", 320), ("replay", "Replay", 220), ("link", "Link", 240)]:
            self.table.heading(col, text=text)
            self.table.column(col, width=width)
        self.table.grid(row=5, column=0, columnspan=4, sticky="nsew")
        self.table.bind("<Double-1>", self.open_link)

        ttk.Label(frame, textvariable=self.status, wraplength=600).grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Button(frame, text="Save list", command=self.save).grid(row=6, column=3, sticky="e", pady=(8, 0))
        ttk.Button(frame, text="Export .osdb", command=self.export).grid(
            row=7, column=3, sticky="e", pady=(6, 0))
        self.after(100, self.poll)

    def pick_songs(self):
        folder = filedialog.askdirectory(title="Songs folder")
        if folder:
            self.songs.set(folder)

    def set_replays(self, files):
        self.replays = files
        self.picked.set(f"{len(files)} replay(s) chosen")

    def pick_files(self):
        files = filedialog.askopenfilenames(filetypes=[("osu! replays", "*.osr")])
        if files:
            self.set_replays([Path(f) for f in files])

    def pick_folder(self):
        folder = filedialog.askdirectory(title="Replay folder")
        if folder:
            self.set_replays(sorted(Path(folder).glob("*.osr")))

    def start(self):
        songs = self.songs.get().strip()
        cid, secret = self.client_id.get().strip(), self.secret.get().strip()
        if not (songs and Path(songs).is_dir() and cid and secret and self.replays):
            messagebox.showwarning(
                "Something is missing",
                "Pick a Songs folder and at least one replay, and enter your client ID and secret.")
            return
        os.environ["OSU_CLIENT_ID"], os.environ["OSU_CLIENT_SECRET"] = cid, secret
        try:
            CONFIG.write_text(json.dumps({"songs": songs, "id": cid, "secret": secret}), encoding="utf-8")
        except OSError:
            pass  # remembering settings is optional
        self.table.delete(*self.table.get_children())
        self.run.state(["disabled"])
        self.maps = []
        threading.Thread(target=scan, args=(songs, list(self.replays), self.events), daemon=True).start()

    def poll(self):
        while not self.events.empty():
            kind, *values = self.events.get()
            if kind == "row":
                self.table.insert("", "end", values=values)
            elif kind == "map":
                self.maps.append(values[0])
            else:
                self.status.set(values[0])
                if kind == "done":
                    self.run.state(["!disabled"])
        self.after(100, self.poll)

    def open_link(self, event):
        item = self.table.identify_row(event.y)
        if item:
            link = str(self.table.set(item, "link"))
            if link.startswith(osr_hash.SITE):
                webbrowser.open(link)

    def export(self):
        if self.run.instate(["disabled"]) or not self.maps:
            self.status.set("Run a scan that finds missing maps, then export when it finishes.")
            return
        path = filedialog.asksaveasfilename(
            initialfile="missing_maps.osdb", defaultextension=".osdb",
            filetypes=[("CollectionManager collection", "*.osdb")])
        if not path:
            return
        try:
            write_osdb(path, "Missing replay maps", self.maps)
            self.status.set(f"Exported {len(self.maps)} maps to {path}")
        except OSError as e:
            self.status.set(f"Could not export: {e}")

    def save(self):
        rows = [self.table.item(i, "values") for i in self.table.get_children()]
        if not rows:
            self.status.set("Nothing to save yet.")
            return
        path = filedialog.asksaveasfilename(initialfile="missing_beatmaps.txt", defaultextension=".txt")
        if not path:
            return
        links = sorted({r[2] for r in rows if r[2]})
        other = [f"# {r[1]}: {r[0]}" for r in rows if not r[2]]
        try:
            Path(path).write_text("".join(x + "\n" for x in links + other), encoding="utf-8")
            self.status.set(f"Saved to {path}")
        except OSError as e:
            self.status.set(f"Could not save: {e}")


if __name__ == "__main__":
    App().mainloop()
