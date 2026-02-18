#!/usr/bin/env python3
"""
Universal Media Downloader
==========================
A professional Python desktop application for downloading media from any
website supported by yt-dlp.  Supports video (MP4) and audio (MP3) downloads,
playlists, metadata/thumbnail embedding, a download queue, and a modern dark GUI.

Requirements:
    pip install yt-dlp
    FFmpeg must be installed and on your system PATH.
"""

import os
import re
import sys
import queue
import threading
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime
from typing import Optional

try:
    import yt_dlp
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Missing Dependency",
        "yt-dlp is not installed.\n\nRun:\n  pip install yt-dlp\n\nthen restart the application.",
    )
    sys.exit(1)


# ═══════════════════════════════════════════════════════════════════════════════
# Design Tokens
# ═══════════════════════════════════════════════════════════════════════════════

BG_BASE        = "#0f0f1a"
BG_SURFACE     = "#181828"
BG_ELEVATED    = "#1e1e36"
BG_INPUT       = "#252545"
BG_HOVER       = "#2d2d55"

FG_PRIMARY     = "#e2e8f8"
FG_SECONDARY   = "#a0a8c8"
FG_DIM         = "#5c6080"
FG_MUTED       = "#3e4260"

ACCENT_BLUE    = "#6c8cff"
ACCENT_CYAN    = "#56d4e8"
ACCENT_PURPLE  = "#a78bfa"
ACCENT_GREEN   = "#6ee7b7"
ACCENT_RED     = "#f87171"
ACCENT_ORANGE  = "#fb923c"

SUCCESS        = ACCENT_GREEN
ERROR          = ACCENT_RED
WARNING        = ACCENT_ORANGE

BORDER         = "#2a2a48"
CARD_BORDER    = "#333358"
PROGRESS_BG    = "#252548"

FONT_FAMILY      = "Segoe UI"
FONT_TITLE       = (FONT_FAMILY, 22, "bold")
FONT_SUBTITLE    = (FONT_FAMILY, 10)
FONT_HEADING     = (FONT_FAMILY, 11, "bold")
FONT_NORMAL      = (FONT_FAMILY, 10)
FONT_SMALL       = (FONT_FAMILY, 9)
FONT_MONO        = ("Cascadia Code", 9)
FONT_BUTTON      = (FONT_FAMILY, 10, "bold")
FONT_BIG_BUTTON  = (FONT_FAMILY, 12, "bold")

PAD      = 16
PAD_S    = 8
CARD_PAD = 14


# ═══════════════════════════════════════════════════════════════════════════════
# Queue Item Dataclass
# ═══════════════════════════════════════════════════════════════════════════════

# Status constants
STATUS_PENDING     = "pending"
STATUS_ANALYZING   = "analyzing"
STATUS_DOWNLOADING = "downloading"
STATUS_DONE        = "done"
STATUS_ERROR       = "error"

STATUS_ICONS = {
    STATUS_PENDING:     "⏳",
    STATUS_ANALYZING:   "🔍",
    STATUS_DOWNLOADING: "🔄",
    STATUS_DONE:        "✅",
    STATUS_ERROR:       "❌",
}

STATUS_COLORS = {
    STATUS_PENDING:     FG_DIM,
    STATUS_ANALYZING:   ACCENT_CYAN,
    STATUS_DOWNLOADING: ACCENT_BLUE,
    STATUS_DONE:        ACCENT_GREEN,
    STATUS_ERROR:       ACCENT_RED,
}


@dataclass
class QueueItem:
    """Represents one download job in the queue."""
    url: str
    fmt: str                     # "mp3" or "mp4"
    audio_bitrate: Optional[str] # e.g. "320" or None
    video_height: Optional[int]  # e.g. 1080 or None
    meta_opts: dict
    folder: str
    status: str = STATUS_PENDING
    title: str = ""
    error: str = ""
    # Internal: set by worker
    is_playlist: bool = False
    playlist_title: str = ""
    playlist_total: int = 1
    playlist_done: int = 0


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _sanitize(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip()


def _rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    points = [
        x1 + radius, y1, x2 - radius, y1,
        x2, y1, x2, y1 + radius,
        x2, y2 - radius, x2, y2,
        x2 - radius, y2, x1 + radius, y2,
        x1, y2, x1, y2 - radius,
        x1, y1 + radius, x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ═══════════════════════════════════════════════════════════════════════════════
# Custom Widgets
# ═══════════════════════════════════════════════════════════════════════════════

class GradientHeader(tk.Canvas):
    """Gradient header with title text."""

    def __init__(self, master, **kw):
        super().__init__(master, height=80, highlightthickness=0, **kw)
        self.bind("<Configure>", self._draw)

    def _draw(self, event=None):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        r1, g1, b1 = 0x6c, 0x8c, 0xff
        r2, g2, b2 = 0xa7, 0x8b, 0xfa
        for i in range(max(w, 1)):
            t = i / max(w, 1)
            r = int(r1 + (r2 - r1) * t)
            g = int(g1 + (g2 - g1) * t)
            b = int(b1 + (b2 - b1) * t)
            self.create_line(i, 0, i, h, fill=f"#{r:02x}{g:02x}{b:02x}")
        # Dark fade at bottom
        for j in range(h // 2, h):
            alpha = (j - h // 2) / (h // 2)
            rr = min(int(0x8a * (1 - alpha) + 0x0f * alpha), 255)
            gg = min(int(0x8c * (1 - alpha) + 0x0f * alpha), 255)
            bb = min(int(0xfc * (1 - alpha) + 0x1a * alpha), 255)
            self.create_line(0, j, w, j, fill=f"#{rr:02x}{gg:02x}{bb:02x}")
        self.create_text(PAD + 4, h // 2 - 8, text="⬇  Universal Media Downloader",
                         anchor="w", fill="white", font=FONT_TITLE)
        self.create_text(PAD + 6, h // 2 + 18,
                         text="Download video & audio from any website • Powered by yt-dlp",
                         anchor="w", fill="#d0d0ff", font=FONT_SUBTITLE)


class HoverButton(tk.Canvas):
    """Flat button with hover animation."""

    def __init__(self, master, text="", command=None, accent=False,
                 width=160, height=38, font=None, **kw):
        super().__init__(master, width=width, height=height,
                         highlightthickness=0, bg=BG_SURFACE, cursor="hand2", **kw)
        self._text = text
        self._command = command
        self._accent = accent
        self._width = width
        self._height = height
        self._font = font or (FONT_BIG_BUTTON if accent else FONT_BUTTON)
        self._disabled = False
        self._hover = False
        self._bg_normal = ACCENT_BLUE if accent else BG_ELEVATED
        self._bg_hover  = ACCENT_PURPLE if accent else BG_HOVER
        self._fg_normal = "#ffffff" if accent else FG_PRIMARY

        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or self._width
        h = self.winfo_height() or self._height
        if self._disabled:
            bg, fg = BG_INPUT, FG_DIM
        elif self._hover:
            bg, fg = self._bg_hover, self._fg_normal
        else:
            bg, fg = self._bg_normal, self._fg_normal
        self.configure(bg=BG_SURFACE)
        _rounded_rect(self, 2, 2, w - 2, h - 2, 8, fill=bg, outline="")
        if self._accent and not self._disabled:
            _rounded_rect(self, 2, 2, w - 2, h - 2, 8, fill="", outline=ACCENT_BLUE, width=1)
        self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font)

    def _set_hover(self, val):
        if not self._disabled:
            self._hover = val
            self._draw()

    def _on_click(self, e):
        if not self._disabled and self._command:
            self._command()

    def set_disabled(self, disabled: bool):
        self._disabled = disabled
        self.configure(cursor="" if disabled else "hand2")
        self._hover = False
        self._draw()

    def set_text(self, text: str):
        self._text = text
        self._draw()


class CardFrame(tk.Frame):
    """Card container with border and accent header."""

    def __init__(self, master, title="", icon="", **kw):
        super().__init__(master, bg=BG_SURFACE, highlightbackground=CARD_BORDER,
                         highlightthickness=1, **kw)
        if title:
            header = tk.Frame(self, bg=BG_SURFACE)
            header.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD, 4))
            tk.Label(header, text=f"{icon}  {title}" if icon else title,
                     bg=BG_SURFACE, fg=ACCENT_BLUE, font=FONT_HEADING).pack(side="left")
            tk.Frame(self, bg=ACCENT_BLUE, height=1).pack(fill="x", padx=CARD_PAD, pady=(0, PAD_S))
        self.content = tk.Frame(self, bg=BG_SURFACE)
        self.content.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))


class InfoRow(tk.Frame):
    """Label + value row with status dot."""

    def __init__(self, master, label_text: str, **kw):
        super().__init__(master, bg=BG_SURFACE, **kw)
        self._dot = tk.Label(self, text="●", bg=BG_SURFACE, fg=FG_MUTED, font=(FONT_FAMILY, 6))
        self._dot.pack(side="left", padx=(0, 6))
        tk.Label(self, text=label_text, bg=BG_SURFACE, fg=FG_DIM,
                 font=FONT_SMALL, width=10, anchor="w").pack(side="left")
        self._value = tk.Label(self, text="—", bg=BG_SURFACE, fg=FG_SECONDARY, font=FONT_NORMAL)
        self._value.pack(side="left", padx=(4, 0), fill="x", expand=True)

    def set_value(self, text: str, active: bool = False):
        self._value.config(text=text)
        self._dot.config(fg=ACCENT_GREEN if active else FG_MUTED)

    def clear(self):
        self._value.config(text="—")
        self._dot.config(fg=FG_MUTED)


class GlowProgress(tk.Canvas):
    """Gradient progress bar with percentage overlay."""

    def __init__(self, master, height=22, **kw):
        super().__init__(master, height=height, highlightthickness=0, bg=BG_SURFACE, **kw)
        self._pct = 0
        self._height = height
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, pct: float):
        self._pct = max(0, min(100, pct))
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or 200
        h = self._height
        _rounded_rect(self, 0, 4, w, h - 4, 6, fill=PROGRESS_BG, outline="")
        if self._pct > 0:
            fill_w = max(12, int(w * self._pct / 100))
            r1, g1, b1 = 0x6c, 0x8c, 0xff
            r2, g2, b2 = 0xa7, 0x8b, 0xfa
            for i in range(fill_w):
                t = i / max(fill_w, 1)
                c = f"#{int(r1+(r2-r1)*t):02x}{int(g1+(g2-g1)*t):02x}{int(b1+(b2-b1)*t):02x}"
                self.create_line(i, 6, i, h - 6, fill=c)
        self.create_text(w // 2, h // 2, text=f"{self._pct:.0f}%",
                         fill="white" if self._pct > 15 else FG_SECONDARY,
                         font=(FONT_FAMILY, 8, "bold"))


# ═══════════════════════════════════════════════════════════════════════════════
# Section: URL Input
# ═══════════════════════════════════════════════════════════════════════════════

class URLSection(CardFrame):
    """URL entry, Analyze button, and detected media info."""

    def __init__(self, master, on_analyze, **kw):
        super().__init__(master, title="URL Input", icon="🔗", **kw)
        self._on_analyze = on_analyze

        entry_row = tk.Frame(self.content, bg=BG_SURFACE)
        entry_row.pack(fill="x", pady=(0, PAD_S))
        entry_row.columnconfigure(0, weight=1)

        self.url_var = tk.StringVar()
        self.entry = tk.Entry(
            entry_row, textvariable=self.url_var,
            bg=BG_INPUT, fg=FG_PRIMARY, insertbackground=ACCENT_CYAN,
            font=FONT_NORMAL, relief="flat", bd=0,
            highlightthickness=2, highlightbackground=BORDER, highlightcolor=ACCENT_BLUE,
        )
        self.entry.grid(row=0, column=0, sticky="ew", ipady=8, padx=(0, PAD_S))
        self.entry.bind("<Return>", lambda e: self._do_analyze())

        self.analyze_btn = HoverButton(entry_row, text="🔍  Analyze", accent=True,
                                       command=self._do_analyze, width=130, height=38)
        self.analyze_btn.grid(row=0, column=1, sticky="e")

        self._info_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self._info_frame.pack(fill="x", pady=(PAD_S, 0))

        self._rows: dict[str, InfoRow] = {}
        for key in ("Platform", "Title", "Playlist", "Items"):
            r = InfoRow(self._info_frame, key)
            r.pack(fill="x", pady=1)
            self._rows[key] = r

    def set_info(self, platform, title, playlist, items):
        self._rows["Platform"].set_value(platform, active=True)
        self._rows["Title"].set_value(title, active=True)
        self._rows["Playlist"].set_value(playlist, active=(playlist != "N/A"))
        self._rows["Items"].set_value(str(items), active=True)

    def clear_info(self):
        for r in self._rows.values():
            r.clear()

    def get_url(self) -> str:
        return self.url_var.get().strip()

    def clear_url(self):
        self.url_var.set("")

    def set_busy(self, busy: bool):
        self.analyze_btn.set_disabled(busy)
        self.entry.config(state="disabled" if busy else "normal")

    def _do_analyze(self):
        url = self.get_url()
        if not url:
            messagebox.showwarning("No URL", "Please paste a media URL first.")
            return
        self._on_analyze(url)


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Format & Quality
# ═══════════════════════════════════════════════════════════════════════════════

class FormatSection(CardFrame):
    """Format radio buttons, quality dropdowns, and metadata options."""

    def __init__(self, master, **kw):
        super().__init__(master, title="Format & Quality", icon="🎬", **kw)

        toggle_row = tk.Frame(self.content, bg=BG_SURFACE)
        toggle_row.pack(fill="x", pady=(0, PAD_S))

        self.format_var = tk.StringVar(value="mp4")
        self._mp3_btn = self._make_toggle(toggle_row, "🎵  MP3 (Audio)", "mp3")
        self._mp3_btn.pack(side="left", padx=(0, 8))
        self._mp4_btn = self._make_toggle(toggle_row, "🎥  MP4 (Video)", "mp4")
        self._mp4_btn.pack(side="left")

        self._opts_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self._opts_frame.pack(fill="x", pady=(PAD_S, 0))

        # Audio quality
        self.audio_quality_var = tk.StringVar(value="Best available")
        self._audio_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)
        tk.Label(self._audio_frame, text="Audio Quality", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w")
        ttk.Combobox(self._audio_frame, textvariable=self.audio_quality_var, state="readonly",
                     values=["Best available", "320 kbps", "192 kbps", "128 kbps"],
                     width=18).pack(anchor="w", pady=(2, 0))

        # Video quality
        self.video_quality_var = tk.StringVar(value="Best available")
        self._video_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)
        tk.Label(self._video_frame, text="Resolution", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w")
        ttk.Combobox(self._video_frame, textvariable=self.video_quality_var, state="readonly",
                     values=["Best available", "1080p", "720p", "480p", "360p"],
                     width=18).pack(anchor="w", pady=(2, 0))

        # Metadata options
        self._meta_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)
        self.embed_meta_var  = tk.BooleanVar(value=True)
        self.embed_thumb_var = tk.BooleanVar(value=True)
        self.save_thumb_var  = tk.BooleanVar(value=False)
        tk.Label(self._meta_frame, text="MP3 Options", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w", pady=(0, 4))
        for text, var in [("Embed metadata", self.embed_meta_var),
                          ("Embed thumbnail as cover", self.embed_thumb_var),
                          ("Save thumbnail separately", self.save_thumb_var)]:
            tk.Checkbutton(self._meta_frame, text=text, variable=var,
                           bg=BG_SURFACE, fg=FG_PRIMARY, selectcolor=BG_INPUT,
                           activebackground=BG_SURFACE, activeforeground=FG_PRIMARY,
                           font=FONT_NORMAL, bd=0, highlightthickness=0).pack(anchor="w", pady=1)

        self._update_panels()

    def _make_toggle(self, parent, text, value):
        btn = tk.Radiobutton(parent, text=text, variable=self.format_var, value=value,
                             indicatoron=False, bg=BG_ELEVATED, fg=FG_PRIMARY,
                             selectcolor=ACCENT_BLUE, activebackground=ACCENT_PURPLE,
                             activeforeground="white", font=FONT_BUTTON, bd=0,
                             highlightthickness=0, padx=18, pady=8, cursor="hand2")
        btn.config(command=self._update_panels)
        return btn

    def _update_panels(self):
        self._audio_frame.pack_forget()
        self._video_frame.pack_forget()
        self._meta_frame.pack_forget()
        if self.format_var.get() == "mp3":
            self._audio_frame.pack(side="left", anchor="nw", padx=(0, PAD))
            self._meta_frame.pack(side="left", anchor="nw")
        else:
            self._video_frame.pack(side="left", anchor="nw")

    def get_format(self) -> str:
        return self.format_var.get()

    def get_audio_bitrate(self) -> Optional[str]:
        val = self.audio_quality_var.get()
        return None if val == "Best available" else val.split()[0]

    def get_video_height(self) -> Optional[int]:
        val = self.video_quality_var.get()
        return None if val == "Best available" else int(val.replace("p", ""))

    def get_metadata_options(self) -> dict:
        return {
            "embed_metadata": self.embed_meta_var.get(),
            "embed_thumbnail": self.embed_thumb_var.get(),
            "write_thumbnail": self.save_thumb_var.get(),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Download Queue
# ═══════════════════════════════════════════════════════════════════════════════

class QueueSection(CardFrame):
    """Visual queue panel showing all pending/active/done download jobs."""

    def __init__(self, master, on_remove, on_clear, **kw):
        super().__init__(master, title="Download Queue", icon="📋", **kw)
        self._on_remove = on_remove
        self._on_clear = on_clear
        self._items: list[QueueItem] = []   # parallel list to listbox

        # --- Toolbar ---
        toolbar = tk.Frame(self.content, bg=BG_SURFACE)
        toolbar.pack(fill="x", pady=(0, PAD_S))

        self._count_label = tk.Label(toolbar, text="0 items in queue",
                                     bg=BG_SURFACE, fg=FG_DIM, font=FONT_SMALL)
        self._count_label.pack(side="left")

        self._clear_btn = HoverButton(toolbar, text="🗑  Clear Done", width=120, height=28,
                                      command=self._on_clear)
        self._clear_btn.pack(side="right", padx=(PAD_S, 0))

        self._remove_btn = HoverButton(toolbar, text="✖  Remove", width=100, height=28,
                                       command=self._remove_selected)
        self._remove_btn.pack(side="right")

        # --- Listbox with scrollbar ---
        list_frame = tk.Frame(self.content, bg=BG_BASE, highlightbackground=BORDER,
                              highlightthickness=1)
        list_frame.pack(fill="both", expand=True)

        self.listbox = tk.Listbox(
            list_frame, bg=BG_BASE, fg=FG_SECONDARY, font=FONT_MONO,
            selectbackground=BG_ELEVATED, selectforeground=FG_PRIMARY,
            borderwidth=0, highlightthickness=0, activestyle="none",
            height=8,
        )
        sb = ttk.Scrollbar(list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True, padx=4, pady=4)

        # Colour tags via itemconfig (applied per-item on refresh)
        self._empty_label = tk.Label(list_frame, text="Queue is empty — add URLs below",
                                     bg=BG_BASE, fg=FG_DIM, font=FONT_SMALL)

    # ── Public API ──────────────────────────────────────────────────────

    def add_item(self, item: QueueItem):
        self._items.append(item)
        self._refresh()

    def update_item(self, item: QueueItem):
        """Called from worker thread via after(); refreshes display."""
        self._refresh()

    def get_items(self) -> list[QueueItem]:
        return self._items

    def remove_done(self):
        """Remove all completed/errored items."""
        self._items = [i for i in self._items if i.status not in (STATUS_DONE, STATUS_ERROR)]
        self._refresh()

    # ── Internal ────────────────────────────────────────────────────────

    def _refresh(self):
        self.listbox.delete(0, "end")
        for item in self._items:
            icon = STATUS_ICONS.get(item.status, "?")
            title = item.title or item.url
            if len(title) > 60:
                title = title[:57] + "…"
            fmt_tag = f"[{item.fmt.upper()}]"
            line = f" {icon}  {fmt_tag:<6}  {title}"
            self.listbox.insert("end", line)
            # Colour the row
            colour = STATUS_COLORS.get(item.status, FG_SECONDARY)
            self.listbox.itemconfig("end", fg=colour)

        count = len(self._items)
        pending = sum(1 for i in self._items if i.status == STATUS_PENDING)
        done = sum(1 for i in self._items if i.status == STATUS_DONE)
        self._count_label.config(
            text=f"{count} item{'s' if count != 1 else ''}  •  {pending} pending  •  {done} done"
        )

        if count == 0:
            self._empty_label.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self._empty_label.place_forget()

    def _remove_selected(self):
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        item = self._items[idx]
        if item.status == STATUS_DOWNLOADING:
            messagebox.showwarning("In Progress", "Cannot remove an item that is currently downloading.")
            return
        self._items.pop(idx)
        self._on_remove(item)
        self._refresh()


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Download Controls & Progress
# ═══════════════════════════════════════════════════════════════════════════════

class DownloadSection(CardFrame):
    """Folder picker, Add-to-Queue button, and progress display."""

    def __init__(self, master, on_add_queue, on_download_now, **kw):
        super().__init__(master, title="Download", icon="📥", **kw)
        self._on_add_queue = on_add_queue
        self._on_download_now = on_download_now

        # -- Folder picker --
        folder_row = tk.Frame(self.content, bg=BG_SURFACE)
        folder_row.pack(fill="x", pady=(0, PAD_S))
        folder_row.columnconfigure(0, weight=1)

        default_dl = str(Path.home() / "Downloads")
        self.folder_var = tk.StringVar(value=default_dl)
        self.folder_entry = tk.Entry(
            folder_row, textvariable=self.folder_var, state="readonly",
            bg=BG_ELEVATED, fg=FG_SECONDARY, font=FONT_SMALL,
            relief="flat", bd=0, readonlybackground=BG_ELEVATED,
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.folder_entry.grid(row=0, column=0, sticky="ew", ipady=6, padx=(0, PAD_S))
        self.browse_btn = HoverButton(folder_row, text="📁  Browse", width=110, height=34,
                                      command=self._pick_folder)
        self.browse_btn.grid(row=0, column=1)

        # -- Action buttons row --
        btn_row = tk.Frame(self.content, bg=BG_SURFACE)
        btn_row.pack(fill="x", pady=(PAD_S, PAD))

        self.add_queue_btn = HoverButton(btn_row, text="➕  Add to Queue", accent=True,
                                         width=200, height=44, command=self._on_add_queue)
        self.add_queue_btn.pack(side="left", padx=(0, PAD_S))

        self.dl_now_btn = HoverButton(btn_row, text="⬇  Download Now", width=180, height=44,
                                      command=self._on_download_now)
        self.dl_now_btn.pack(side="left")

        # -- Current item label --
        self.current_label = tk.Label(self.content, text="", bg=BG_SURFACE,
                                      fg=ACCENT_CYAN, font=FONT_SMALL)
        self.current_label.pack(fill="x", pady=(0, 4))

        # -- Progress --
        self.progress = GlowProgress(self.content)
        self.progress.pack(fill="x", pady=(0, 6))

        # -- Stats row --
        stats_row = tk.Frame(self.content, bg=BG_SURFACE)
        stats_row.pack(fill="x")
        stats_row.columnconfigure(0, weight=1)
        stats_row.columnconfigure(1, weight=1)
        stats_row.columnconfigure(2, weight=1)

        self.speed_label = tk.Label(stats_row, text="", bg=BG_SURFACE,
                                    fg=ACCENT_CYAN, font=FONT_SMALL, anchor="w")
        self.speed_label.grid(row=0, column=0, sticky="w")
        self.eta_label = tk.Label(stats_row, text="", bg=BG_SURFACE,
                                  fg=ACCENT_PURPLE, font=FONT_SMALL, anchor="center")
        self.eta_label.grid(row=0, column=1)
        self.file_label = tk.Label(stats_row, text="", bg=BG_SURFACE,
                                   fg=FG_DIM, font=FONT_SMALL, anchor="e")
        self.file_label.grid(row=0, column=2, sticky="e")

        # -- Overall queue progress --
        self.overall_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self.overall_progress = GlowProgress(self.overall_frame, height=16)
        self.overall_label = tk.Label(self.overall_frame, text="Queue: 0/0",
                                      bg=BG_SURFACE, fg=ACCENT_PURPLE, font=FONT_SMALL)
        self.overall_label.pack(anchor="w")
        self.overall_progress.pack(fill="x", pady=(2, 0))
        self.overall_frame.pack(fill="x", pady=(PAD_S, 0))

        # -- File count --
        count_frame = tk.Frame(self.content, bg=BG_SURFACE)
        count_frame.pack(fill="x", pady=(PAD_S, 0))
        tk.Label(count_frame, text="●", bg=BG_SURFACE, fg=ACCENT_GREEN,
                 font=(FONT_FAMILY, 8)).pack(side="left")
        self.count_label = tk.Label(count_frame, text="  Downloaded: 0 files",
                                    bg=BG_SURFACE, fg=SUCCESS, font=FONT_NORMAL)
        self.count_label.pack(side="left")

    # -- Public API --
    def get_folder(self) -> str:
        return self.folder_var.get()

    def set_busy(self, busy: bool):
        self.dl_now_btn.set_disabled(busy)

    def reset_progress(self):
        self.progress.set(0)
        self.speed_label.config(text="")
        self.eta_label.config(text="")
        self.file_label.config(text="")
        self.current_label.config(text="")

    def update_progress(self, pct, speed, eta, filename):
        self.progress.set(pct)
        self.speed_label.config(text=speed)
        self.eta_label.config(text=eta)
        if len(filename) > 50:
            filename = "…" + filename[-47:]
        self.file_label.config(text=filename)

    def update_overall(self, current, total):
        pct = (current / total * 100) if total else 0
        self.overall_progress.set(pct)
        self.overall_label.config(text=f"Queue: {current}/{total}")

    def set_current_item(self, title: str):
        short = title if len(title) <= 70 else title[:67] + "…"
        self.current_label.config(text=f"Now: {short}")

    def set_count(self, n):
        self.count_label.config(text=f"  Downloaded: {n} file{'s' if n != 1 else ''}")

    def _pick_folder(self):
        folder = filedialog.askdirectory(title="Choose Download Folder")
        if folder:
            self.folder_var.set(folder)


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Log Panel
# ═══════════════════════════════════════════════════════════════════════════════

class LogSection(CardFrame):
    """Scrollable colour-coded log."""

    def __init__(self, master, **kw):
        super().__init__(master, title="Log", icon="📝", **kw)

        text_frame = tk.Frame(self.content, bg=BG_BASE)
        text_frame.pack(fill="both", expand=True)

        self.text = tk.Text(
            text_frame, wrap="word", height=8, state="disabled",
            bg=BG_BASE, fg=FG_SECONDARY, insertbackground=FG_PRIMARY,
            font=FONT_MONO, borderwidth=0, highlightthickness=0,
            selectbackground=ACCENT_BLUE, selectforeground="white",
            padx=8, pady=8,
        )
        sb = ttk.Scrollbar(text_frame, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        self.text.tag_configure("info",    foreground=FG_SECONDARY)
        self.text.tag_configure("success", foreground=SUCCESS)
        self.text.tag_configure("warning", foreground=WARNING)
        self.text.tag_configure("error",   foreground=ERROR)
        self.text.tag_configure("accent",  foreground=ACCENT_BLUE)
        self.text.tag_configure("time",    foreground=FG_DIM)

        btn_row = tk.Frame(self.content, bg=BG_SURFACE)
        btn_row.pack(fill="x", pady=(PAD_S, 0))
        HoverButton(btn_row, text="🗑  Clear Log", width=110, height=30,
                    command=self.clear).pack(side="right")

    def log(self, message: str, tag: str = "info"):
        ts = datetime.now().strftime("%H:%M:%S")
        self.text.configure(state="normal")
        self.text.insert("end", f"[{ts}] ", "time")
        self.text.insert("end", f"{message}\n", tag)
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════════════════════
# Downloader Engine
# ═══════════════════════════════════════════════════════════════════════════════

class Downloader:
    """Wraps all yt-dlp interactions."""

    @staticmethod
    def analyze(url: str) -> dict:
        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "ignoreerrors": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if info is None:
            raise ValueError(
                "Could not extract info from this URL.\n"
                "The link may be invalid, private, or unsupported."
            )
        return info

    @staticmethod
    def build_options(item: QueueItem, progress_hook) -> dict:
        if item.is_playlist and item.playlist_title:
            outtmpl = os.path.join(item.folder, _sanitize(item.playlist_title), "%(title)s.%(ext)s")
        else:
            outtmpl = os.path.join(item.folder, "%(title)s.%(ext)s")

        opts = {
            "outtmpl": outtmpl,
            "noplaylist": not item.is_playlist,
            "ignoreerrors": True,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [progress_hook],
            "retries": 5,
            "fragment_retries": 5,
        }
        postprocessors = []

        if item.fmt == "mp3":
            opts["format"] = "bestaudio/best"
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}
            if item.audio_bitrate:
                pp["preferredquality"] = item.audio_bitrate
            postprocessors.append(pp)
            if item.meta_opts.get("embed_metadata"):
                postprocessors.append({"key": "FFmpegMetadata"})
            if item.meta_opts.get("embed_thumbnail"):
                postprocessors.append({"key": "EmbedThumbnail"})
                opts["writethumbnail"] = True
            if item.meta_opts.get("write_thumbnail"):
                opts["writethumbnail"] = True
        else:
            if item.video_height:
                opts["format"] = (
                    f"bestvideo[height<={item.video_height}]+bestaudio/"
                    f"best[height<={item.video_height}]/best"
                )
            else:
                opts["format"] = "bestvideo+bestaudio/best"
            opts["merge_output_format"] = "mp4"

        opts["postprocessors"] = postprocessors
        return opts

    @staticmethod
    def download(url: str, opts: dict):
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])


# ═══════════════════════════════════════════════════════════════════════════════
# Main Application
# ═══════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    """Root window and controller with download queue."""

    def __init__(self):
        super().__init__()

        self.title("Universal Media Downloader")
        self.geometry("900x960")
        self.minsize(680, 700)
        self.configure(bg=BG_BASE)

        # Dark title bar (Windows 10/11)
        try:
            from ctypes import windll, byref, sizeof, c_int
            HWND = windll.user32.GetParent(self.winfo_id())
            value = c_int(1)
            windll.dwmapi.DwmSetWindowAttribute(HWND, 20, byref(value), sizeof(value))
        except Exception:
            pass

        # State
        self._media_info: Optional[dict] = None
        self._is_playlist: bool = False
        self._playlist_total: int = 0
        self._download_count: int = 0

        # Queue infrastructure
        self._job_queue: queue.Queue[Optional[QueueItem]] = queue.Queue()
        self._queue_total: int = 0
        self._queue_done: int = 0

        self._apply_theme()
        self._build_ui()

        # Start the persistent queue worker thread
        self._worker_thread = threading.Thread(target=self._queue_worker, daemon=True)
        self._worker_thread.start()

    # ─── Theme ────────────────────────────────────────────────────────

    def _apply_theme(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG_BASE)
        style.configure("TLabel", background=BG_BASE, foreground=FG_PRIMARY, font=FONT_NORMAL)
        style.configure("TEntry", fieldbackground=BG_INPUT, foreground=FG_PRIMARY,
                        insertcolor=FG_PRIMARY)
        style.map("TEntry", fieldbackground=[("readonly", BG_ELEVATED)])
        style.configure("TCombobox", fieldbackground=BG_INPUT, foreground=FG_PRIMARY,
                        selectbackground=ACCENT_BLUE, selectforeground="white",
                        background=BG_INPUT, arrowcolor=FG_SECONDARY)
        style.map("TCombobox", fieldbackground=[("readonly", BG_INPUT)])
        style.configure("Vertical.TScrollbar", background=BG_SURFACE, troughcolor=BG_BASE,
                        borderwidth=0, arrowsize=14)
        style.map("Vertical.TScrollbar", background=[("active", BG_HOVER)])

    # ─── UI Build ─────────────────────────────────────────────────────

    def _build_ui(self):
        GradientHeader(self).pack(fill="x")

        outer = tk.Frame(self, bg=BG_BASE)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        canvas = tk.Canvas(outer, bg=BG_BASE, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        self._body = tk.Frame(canvas, bg=BG_BASE)

        self._body.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        cw = canvas.create_window((0, 0), window=self._body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(cw, width=e.width))
        self.bind_all("<MouseWheel>",
                      lambda e: canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))

        sp = {"fill": "x", "padx": PAD, "pady": (PAD_S, 0)}

        self.url_section = URLSection(self._body, on_analyze=self._on_analyze)
        self.url_section.pack(**sp)

        self.format_section = FormatSection(self._body)
        self.format_section.pack(**sp)

        self.download_section = DownloadSection(
            self._body,
            on_add_queue=self._on_add_to_queue,
            on_download_now=self._on_download_now,
        )
        self.download_section.pack(**sp)

        self.queue_section = QueueSection(
            self._body,
            on_remove=lambda item: None,
            on_clear=self._on_clear_done,
        )
        self.queue_section.pack(fill="x", padx=PAD, pady=(PAD_S, 0))

        self.log_section = LogSection(self._body)
        self.log_section.pack(fill="both", expand=True, padx=PAD, pady=(PAD_S, PAD))

        tk.Frame(self, bg=BG_BASE, height=30).pack(fill="x")
        tk.Label(self, text="© 2026 Universal Media Downloader  •  yt-dlp + FFmpeg",
                 bg=BG_BASE, fg=FG_MUTED, font=FONT_SMALL).pack(pady=4)

        self.log_section.log("Ready. Paste a URL, click Analyze, then Add to Queue.", "accent")

    # ─── Analyze ──────────────────────────────────────────────────────

    def _on_analyze(self, url):
        self.url_section.set_busy(True)
        self.url_section.clear_info()
        self.log_section.log(f"Analyzing: {url}")

        def _worker():
            try:
                info = Downloader.analyze(url)
                self._media_info = info
                entries = info.get("entries")
                if entries is not None:
                    self._is_playlist = True
                    try:
                        entry_list = list(entries)
                    except Exception:
                        entry_list = []
                    self._playlist_total = len(entry_list)
                    info["entries"] = entry_list
                    playlist_title = info.get("title", "Unknown Playlist")
                    first_title = entry_list[0].get("title", "") if entry_list else ""
                    self.after(0, lambda: self.url_section.set_info(
                        platform=info.get("extractor_key", info.get("extractor", "Unknown")),
                        title=first_title or playlist_title,
                        playlist=playlist_title,
                        items=self._playlist_total,
                    ))
                    self.after(0, lambda: self.log_section.log(
                        f"Playlist: \"{playlist_title}\" — {self._playlist_total} items", "success"))
                else:
                    self._is_playlist = False
                    self._playlist_total = 1
                    self.after(0, lambda: self.url_section.set_info(
                        platform=info.get("extractor_key", info.get("extractor", "Unknown")),
                        title=info.get("title", "Unknown"),
                        playlist="N/A",
                        items=1,
                    ))
                    self.after(0, lambda: self.log_section.log(
                        f"Found: \"{info.get('title', 'Unknown')}\"", "success"))
            except Exception as exc:
                self._media_info = None
                msg = self._friendly_error(exc)
                self.after(0, lambda: messagebox.showerror("Analysis Failed", msg))
                self.after(0, lambda: self.log_section.log(f"Error: {msg}", "error"))
            finally:
                self.after(0, lambda: self.url_section.set_busy(False))

        threading.Thread(target=_worker, daemon=True).start()

    # ─── Add to Queue ─────────────────────────────────────────────────

    def _on_add_to_queue(self):
        url = self.url_section.get_url()
        if not url:
            messagebox.showwarning("No URL", "Please paste a URL and click Analyze first.")
            return
        folder = self.download_section.get_folder()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Invalid Folder", "Please choose a valid download folder.")
            return

        # Determine title for display
        title = "Unknown"
        is_playlist = self._is_playlist
        playlist_title = ""
        if self._media_info:
            title = self._media_info.get("title", "Unknown")
            if is_playlist:
                playlist_title = title

        item = QueueItem(
            url=url,
            fmt=self.format_section.get_format(),
            audio_bitrate=self.format_section.get_audio_bitrate(),
            video_height=self.format_section.get_video_height(),
            meta_opts=self.format_section.get_metadata_options(),
            folder=folder,
            title=title,
            is_playlist=is_playlist,
            playlist_title=playlist_title,
            playlist_total=self._playlist_total if is_playlist else 1,
        )

        self.queue_section.add_item(item)
        self._job_queue.put(item)
        self._queue_total += 1
        self.download_section.update_overall(self._queue_done, self._queue_total)
        self.log_section.log(f"➕ Added to queue: {title}", "accent")

        # Clear URL field so user can paste the next one immediately
        self.url_section.clear_url()
        self.url_section.clear_info()
        self._media_info = None

    # ─── Download Now (immediate, bypasses queue) ──────────────────────

    def _on_download_now(self):
        url = self.url_section.get_url()
        if not url:
            messagebox.showwarning("No URL", "Please paste a URL first.")
            return
        folder = self.download_section.get_folder()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Invalid Folder", "Please choose a valid download folder.")
            return

        is_playlist = self._is_playlist
        playlist_title = ""
        title = "Unknown"
        if self._media_info:
            title = self._media_info.get("title", "Unknown")
            if is_playlist:
                playlist_title = title

        item = QueueItem(
            url=url,
            fmt=self.format_section.get_format(),
            audio_bitrate=self.format_section.get_audio_bitrate(),
            video_height=self.format_section.get_video_height(),
            meta_opts=self.format_section.get_metadata_options(),
            folder=folder,
            title=title,
            is_playlist=is_playlist,
            playlist_title=playlist_title,
            playlist_total=self._playlist_total if is_playlist else 1,
        )

        self.download_section.set_busy(True)
        self.url_section.set_busy(True)
        self.log_section.log(f"⬇ Downloading now: {title}", "accent")

        def _worker():
            self._run_download(item)
            self.after(0, lambda: self.download_section.set_busy(False))
            self.after(0, lambda: self.url_section.set_busy(False))

        threading.Thread(target=_worker, daemon=True).start()

    # ─── Queue Worker (persistent background thread) ───────────────────

    def _queue_worker(self):
        """Continuously processes items from the job queue."""
        while True:
            item = self._job_queue.get()
            if item is None:
                break  # Sentinel: shut down
            self.after(0, lambda i=item: self._set_item_status(i, STATUS_DOWNLOADING))
            self._run_download(item)
            self._job_queue.task_done()

    def _set_item_status(self, item: QueueItem, status: str):
        item.status = status
        self.queue_section.update_item(item)

    # ─── Core download logic (shared by queue worker & download-now) ───

    def _run_download(self, item: QueueItem):
        """Blocking download for one QueueItem. Called from a background thread."""
        item_done_count = 0

        def _progress_hook(d):
            nonlocal item_done_count
            status = d.get("status", "")
            if status == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes", 0)
                pct = (downloaded / total * 100) if total else 0
                speed_raw = d.get("speed")
                speed = f"⚡ {speed_raw / 1024 / 1024:.2f} MB/s" if speed_raw else ""
                eta_raw = d.get("eta")
                eta = f"⏱ ETA {eta_raw}s" if eta_raw is not None else ""
                fname = os.path.basename(d.get("filename", ""))
                self.after(0, lambda: self.download_section.update_progress(pct, speed, eta, fname))
                self.after(0, lambda: self.download_section.set_current_item(item.title))

            elif status == "finished":
                fname = os.path.basename(d.get("filename", ""))
                self.after(0, lambda: self.download_section.update_progress(100, "", "✓ Done", fname))
                item_done_count += 1
                self._download_count += 1
                cnt = self._download_count
                self.after(0, lambda: self.download_section.set_count(cnt))
                self.after(0, lambda: self.log_section.log(f"✔ {fname}", "success"))

        try:
            # If not yet analyzed, do a quick analyze to get playlist info
            if not item.title or item.title == "Unknown":
                item.status = STATUS_ANALYZING
                self.after(0, lambda: self.queue_section.update_item(item))
                info = Downloader.analyze(item.url)
                item.title = info.get("title", item.url)
                entries = info.get("entries")
                if entries is not None:
                    item.is_playlist = True
                    try:
                        entry_list = list(entries)
                    except Exception:
                        entry_list = []
                    item.playlist_total = len(entry_list)
                    item.playlist_title = item.title
                self.after(0, lambda: self.queue_section.update_item(item))

            item.status = STATUS_DOWNLOADING
            self.after(0, lambda: self.queue_section.update_item(item))

            opts = Downloader.build_options(item, _progress_hook)
            Downloader.download(item.url, opts)

            item.status = STATUS_DONE
            self._queue_done += 1
            done, total = self._queue_done, self._queue_total
            self.after(0, lambda: self.queue_section.update_item(item))
            self.after(0, lambda: self.download_section.update_overall(done, total))
            self.after(0, lambda: self.log_section.log(
                f"✅ Completed: {item.title}", "success"))

        except Exception as exc:
            item.status = STATUS_ERROR
            item.error = str(exc)
            msg = self._friendly_error(exc)
            self.after(0, lambda: self.queue_section.update_item(item))
            self.after(0, lambda: self.log_section.log(
                f"❌ Failed: {item.title} — {msg}", "error"))

        finally:
            self.after(0, lambda: self.download_section.reset_progress())

    # ─── Clear done items ─────────────────────────────────────────────

    def _on_clear_done(self):
        self.queue_section.remove_done()

    # ─── Friendly errors ──────────────────────────────────────────────

    @staticmethod
    def _friendly_error(exc):
        msg = str(exc).lower()
        checks = [
            (["ffmpeg", "ffprobe"],
             "FFmpeg is not installed or not on PATH.\nInstall from https://ffmpeg.org"),
            (["urlopen error", "connection", "timed out", "network"],
             "Network error — check your internet connection."),
            (["drm", "widevine"],
             "DRM-protected content — cannot be downloaded."),
            (["login", "sign in", "authentication"],
             "Login required — cannot download without credentials."),
            (["age", "restrict"],
             "Age-restricted content."),
            (["geo", "not available in your country", "blocked"],
             "Geo-restricted in your region."),
            (["private", "unavailable", "removed", "deleted"],
             "Media is private, unavailable, or removed."),
            (["unsupported url", "no suitable"],
             "Website or URL not supported by yt-dlp."),
            (["permission", "access denied", "errno"],
             "File system error — try a different download folder."),
        ]
        for keywords, friendly in checks:
            if any(k in msg for k in keywords):
                return friendly
        return str(exc)

    def destroy(self):
        """Clean shutdown: stop the queue worker."""
        self._job_queue.put(None)  # sentinel
        super().destroy()


# ═══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = App()
    app.mainloop()
