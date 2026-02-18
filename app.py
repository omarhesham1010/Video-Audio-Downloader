#!/usr/bin/env python3
"""
Universal Media Downloader
==========================
A professional Python desktop application for downloading media from any
website supported by yt-dlp.  Supports video (MP4) and audio (MP3) downloads,
playlists, metadata/thumbnail embedding, and a modern dark-themed GUI.

Requirements:
    pip install yt-dlp
    FFmpeg must be installed and on your system PATH.
"""

import os
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime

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

# -- Background layers (darkest → lightest)
BG_BASE        = "#0f0f1a"       # app background
BG_SURFACE     = "#181828"       # section cards
BG_ELEVATED    = "#1e1e36"       # inner containers
BG_INPUT       = "#252545"       # text inputs / combo fields
BG_HOVER       = "#2d2d55"       # button hover

# -- Text
FG_PRIMARY     = "#e2e8f8"
FG_SECONDARY   = "#a0a8c8"
FG_DIM         = "#5c6080"
FG_MUTED       = "#3e4260"

# -- Accents
ACCENT_BLUE    = "#6c8cff"
ACCENT_CYAN    = "#56d4e8"
ACCENT_PURPLE  = "#a78bfa"
ACCENT_GREEN   = "#6ee7b7"
ACCENT_RED     = "#f87171"
ACCENT_ORANGE  = "#fb923c"
ACCENT_PINK    = "#f472b6"

# -- Semantic
SUCCESS        = ACCENT_GREEN
ERROR          = ACCENT_RED
WARNING        = ACCENT_ORANGE

# -- Misc
BORDER         = "#2a2a48"
CARD_BORDER    = "#333358"
PROGRESS_BG    = "#252548"
SHADOW         = "#08081a"

# -- Gradient accents for header canvas
GRAD_START     = "#6c8cff"
GRAD_END       = "#a78bfa"

# -- Fonts
FONT_FAMILY      = "Segoe UI"
FONT_TITLE       = (FONT_FAMILY, 22, "bold")
FONT_SUBTITLE    = (FONT_FAMILY, 10)
FONT_HEADING     = (FONT_FAMILY, 11, "bold")
FONT_NORMAL      = (FONT_FAMILY, 10)
FONT_SMALL       = (FONT_FAMILY, 9)
FONT_MONO        = ("Cascadia Code", 9)
FONT_BUTTON      = (FONT_FAMILY, 10, "bold")
FONT_BIG_BUTTON  = (FONT_FAMILY, 12, "bold")

# -- Spacing
PAD   = 16
PAD_S = 8
CARD_PAD = 14
CARD_RADIUS = 10


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _sanitize(name: str) -> str:
    """Remove characters unsafe for file/folder names."""
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip()


def _rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    """Draw a rounded rectangle on a tk.Canvas."""
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ═══════════════════════════════════════════════════════════════════════════════
# Custom Widgets
# ═══════════════════════════════════════════════════════════════════════════════

class GradientHeader(tk.Canvas):
    """A canvas-based header with a smooth horizontal gradient and title text."""

    def __init__(self, master, **kw):
        super().__init__(master, height=80, highlightthickness=0, **kw)
        self.bind("<Configure>", self._draw)

    def _draw(self, event=None):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()

        # Draw vertical gradient strips
        steps = max(w, 1)
        r1, g1, b1 = 0x6c, 0x8c, 0xff  # GRAD_START
        r2, g2, b2 = 0xa7, 0x8b, 0xfa  # GRAD_END
        for i in range(steps):
            t = i / steps
            r = int(r1 + (r2 - r1) * t)
            g = int(g1 + (g2 - g1) * t)
            b = int(b1 + (b2 - b1) * t)
            colour = f"#{r:02x}{g:02x}{b:02x}"
            self.create_line(i, 0, i, h, fill=colour)

        # Overlay a dark bottom-fade for blending
        for j in range(h // 2, h):
            alpha = (j - h // 2) / (h // 2)
            r = int(0x0f * alpha)
            g = int(0x0f * alpha)
            b = int(0x1a * alpha)
            # Blend with gradient mid-colour
            mr, mg, mb = 0x8a, 0x8c, 0xfc
            rr = int(mr * (1 - alpha) + r)
            gg = int(mg * (1 - alpha) + g)
            bb = int(mb * (1 - alpha) + b)
            rr = min(rr, 255)
            gg = min(gg, 255)
            bb = min(bb, 255)
            c = f"#{rr:02x}{gg:02x}{bb:02x}"
            self.create_line(0, j, w, j, fill=c)

        # Title text
        self.create_text(
            PAD + 4, h // 2 - 8,
            text="⬇  Universal Media Downloader",
            anchor="w", fill="white",
            font=FONT_TITLE,
        )
        self.create_text(
            PAD + 6, h // 2 + 18,
            text="Download video & audio from any website • Powered by yt-dlp",
            anchor="w", fill="#d0d0ff",
            font=FONT_SUBTITLE,
        )


class HoverButton(tk.Canvas):
    """A custom flat button with smooth hover animation and rounded look."""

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
        self._bg_hover = ACCENT_PURPLE if accent else BG_HOVER
        self._fg_normal = "#ffffff" if accent else FG_PRIMARY
        self._fg_disabled = FG_DIM

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Configure>", lambda e: self._draw())
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width() or self._width
        h = self.winfo_height() or self._height

        if self._disabled:
            bg = BG_INPUT
            fg = self._fg_disabled
        elif self._hover:
            bg = self._bg_hover
            fg = self._fg_normal
        else:
            bg = self._bg_normal
            fg = self._fg_normal

        # Background rect
        self.configure(bg=self.master.cget("bg") if hasattr(self.master, "cget") else BG_SURFACE)
        _rounded_rect(self, 2, 2, w - 2, h - 2, 8, fill=bg, outline="")

        # Subtle glow on accent buttons
        if self._accent and not self._disabled:
            _rounded_rect(self, 2, 2, w - 2, h - 2, 8, fill="", outline=ACCENT_BLUE, width=1)

        # Text
        self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font)

    def _on_enter(self, e):
        if not self._disabled:
            self._hover = True
            self._draw()

    def _on_leave(self, e):
        self._hover = False
        self._draw()

    def _on_click(self, e):
        if not self._disabled and self._command:
            self._command()

    def set_disabled(self, disabled: bool):
        self._disabled = disabled
        self.configure(cursor="" if disabled else "hand2")
        self._draw()


class CardFrame(tk.Frame):
    """A visually distinct card container with a border and inner padding."""

    def __init__(self, master, title="", icon="", **kw):
        super().__init__(master, bg=BG_SURFACE, highlightbackground=CARD_BORDER,
                         highlightthickness=1, **kw)

        if title:
            header = tk.Frame(self, bg=BG_SURFACE)
            header.pack(fill="x", padx=CARD_PAD, pady=(CARD_PAD, 4))

            tk.Label(header, text=f"{icon}  {title}" if icon else title,
                     bg=BG_SURFACE, fg=ACCENT_BLUE, font=FONT_HEADING).pack(side="left")

            # Decorative accent line
            line = tk.Frame(self, bg=ACCENT_BLUE, height=1)
            line.pack(fill="x", padx=CARD_PAD, pady=(0, PAD_S))

        # Content area
        self.content = tk.Frame(self, bg=BG_SURFACE)
        self.content.pack(fill="both", expand=True, padx=CARD_PAD, pady=(0, CARD_PAD))


class InfoRow(tk.Frame):
    """A single label + value info row with a subtle dot indicator."""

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
    """A custom animated progress bar with glow effect."""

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

        # Track
        _rounded_rect(self, 0, 4, w, h - 4, 6, fill=PROGRESS_BG, outline="")

        # Fill
        if self._pct > 0:
            fill_w = max(12, int(w * self._pct / 100))

            # Gradient fill simulation (3 bands)
            r1, g1, b1 = 0x6c, 0x8c, 0xff
            r2, g2, b2 = 0xa7, 0x8b, 0xfa
            steps = max(fill_w, 1)
            for i in range(steps):
                t = i / steps
                r = int(r1 + (r2 - r1) * t)
                g = int(g1 + (g2 - g1) * t)
                b = int(b1 + (b2 - b1) * t)
                c = f"#{r:02x}{g:02x}{b:02x}"
                self.create_line(i, 6, i, h - 6, fill=c)

            # Rounded cap at the end
            _rounded_rect(self, 0, 4, fill_w, h - 4, 6, fill="", outline="")

        # Percentage text
        self.create_text(w // 2, h // 2, text=f"{self._pct:.0f}%",
                         fill="white" if self._pct > 15 else FG_SECONDARY,
                         font=(FONT_FAMILY, 8, "bold"))


# ═══════════════════════════════════════════════════════════════════════════════
# Section: URL Input
# ═══════════════════════════════════════════════════════════════════════════════

class URLSection(CardFrame):
    """URL entry, Analyze button, and detected media info display."""

    def __init__(self, master, on_analyze, **kw):
        super().__init__(master, title="URL Input", icon="🔗", **kw)
        self._on_analyze = on_analyze

        # URL entry row
        entry_row = tk.Frame(self.content, bg=BG_SURFACE)
        entry_row.pack(fill="x", pady=(0, PAD_S))
        entry_row.columnconfigure(0, weight=1)

        self.url_var = tk.StringVar()
        self.entry = tk.Entry(
            entry_row, textvariable=self.url_var,
            bg=BG_INPUT, fg=FG_PRIMARY, insertbackground=ACCENT_CYAN,
            font=FONT_NORMAL, relief="flat", bd=0,
            highlightthickness=2, highlightbackground=BORDER,
            highlightcolor=ACCENT_BLUE,
        )
        self.entry.grid(row=0, column=0, sticky="ew", ipady=8, padx=(0, PAD_S))

        self.analyze_btn = HoverButton(
            entry_row, text="🔍  Analyze", accent=True,
            command=self._do_analyze, width=130, height=38,
        )
        self.analyze_btn.grid(row=0, column=1, sticky="e")

        # Info rows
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

        # --- Format toggle ---
        toggle_row = tk.Frame(self.content, bg=BG_SURFACE)
        toggle_row.pack(fill="x", pady=(0, PAD_S))

        self.format_var = tk.StringVar(value="mp4")

        # Custom toggle buttons
        self._mp3_btn = self._make_toggle(toggle_row, "🎵  MP3 (Audio)", "mp3")
        self._mp3_btn.pack(side="left", padx=(0, 8))
        self._mp4_btn = self._make_toggle(toggle_row, "🎥  MP4 (Video)", "mp4")
        self._mp4_btn.pack(side="left")

        # --- Options container ---
        self._opts_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self._opts_frame.pack(fill="x", pady=(PAD_S, 0))

        # Audio quality
        self.audio_quality_var = tk.StringVar(value="Best available")
        self._audio_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)
        tk.Label(self._audio_frame, text="Audio Quality", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w")
        self._audio_combo = ttk.Combobox(
            self._audio_frame, textvariable=self.audio_quality_var, state="readonly",
            values=["Best available", "320 kbps", "192 kbps", "128 kbps"], width=18,
        )
        self._audio_combo.pack(anchor="w", pady=(2, 0))

        # Video quality
        self.video_quality_var = tk.StringVar(value="Best available")
        self._video_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)
        tk.Label(self._video_frame, text="Resolution", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w")
        self._video_combo = ttk.Combobox(
            self._video_frame, textvariable=self.video_quality_var, state="readonly",
            values=["Best available", "1080p", "720p", "480p", "360p"], width=18,
        )
        self._video_combo.pack(anchor="w", pady=(2, 0))

        # Metadata options (MP3 only)
        self._meta_frame = tk.Frame(self._opts_frame, bg=BG_SURFACE)

        self.embed_meta_var = tk.BooleanVar(value=True)
        self.embed_thumb_var = tk.BooleanVar(value=True)
        self.save_thumb_var = tk.BooleanVar(value=False)

        tk.Label(self._meta_frame, text="MP3 Options", bg=BG_SURFACE,
                 fg=FG_SECONDARY, font=FONT_SMALL).pack(anchor="w", pady=(0, 4))

        for text, var in [
            ("Embed metadata", self.embed_meta_var),
            ("Embed thumbnail as cover", self.embed_thumb_var),
            ("Save thumbnail separately", self.save_thumb_var),
        ]:
            cb = tk.Checkbutton(
                self._meta_frame, text=text, variable=var,
                bg=BG_SURFACE, fg=FG_PRIMARY, selectcolor=BG_INPUT,
                activebackground=BG_SURFACE, activeforeground=FG_PRIMARY,
                font=FONT_NORMAL, bd=0, highlightthickness=0,
            )
            cb.pack(anchor="w", pady=1)

        self._update_panels()

    def _make_toggle(self, parent, text, value):
        """Create a toggle-style radio button."""
        btn = tk.Radiobutton(
            parent, text=text, variable=self.format_var, value=value,
            indicatoron=False,
            bg=BG_ELEVATED, fg=FG_PRIMARY, selectcolor=ACCENT_BLUE,
            activebackground=ACCENT_PURPLE, activeforeground="white",
            font=FONT_BUTTON, bd=0, highlightthickness=0,
            padx=18, pady=8, cursor="hand2",
        )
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

    # -- Public getters --
    def get_format(self) -> str:
        return self.format_var.get()

    def get_audio_bitrate(self) -> str | None:
        val = self.audio_quality_var.get()
        return None if val == "Best available" else val.split()[0]

    def get_video_height(self) -> int | None:
        val = self.video_quality_var.get()
        return None if val == "Best available" else int(val.replace("p", ""))

    def get_metadata_options(self) -> dict:
        return {
            "embed_metadata": self.embed_meta_var.get(),
            "embed_thumbnail": self.embed_thumb_var.get(),
            "write_thumbnail": self.save_thumb_var.get(),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Download Controls & Progress
# ═══════════════════════════════════════════════════════════════════════════════

class DownloadSection(CardFrame):
    """Folder picker, download button, progress bar, and stats."""

    def __init__(self, master, on_download, **kw):
        super().__init__(master, title="Download", icon="📥", **kw)
        self._on_download = on_download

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

        self.browse_btn = HoverButton(
            folder_row, text="📁  Browse", width=110, height=34, command=self._pick_folder,
        )
        self.browse_btn.grid(row=0, column=1)

        # -- Download button --
        self.dl_btn = HoverButton(
            self.content, text="⬇  Start Download", accent=True,
            width=300, height=44, command=self._start,
        )
        self.dl_btn.pack(pady=(PAD_S, PAD))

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

        # -- Overall playlist progress --
        self.overall_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self.overall_progress = GlowProgress(self.overall_frame, height=16)
        self.overall_label = tk.Label(self.overall_frame, text="Playlist: 0/0",
                                      bg=BG_SURFACE, fg=ACCENT_PURPLE, font=FONT_SMALL)
        self.overall_label.pack(anchor="w")
        self.overall_progress.pack(fill="x", pady=(2, 0))

        # -- File count --
        self.count_frame = tk.Frame(self.content, bg=BG_SURFACE)
        self.count_frame.pack(fill="x", pady=(PAD_S, 0))

        self._count_dot = tk.Label(self.count_frame, text="●", bg=BG_SURFACE,
                                   fg=ACCENT_GREEN, font=(FONT_FAMILY, 8))
        self._count_dot.pack(side="left")
        self.count_label = tk.Label(self.count_frame, text="  Downloaded: 0 files",
                                    bg=BG_SURFACE, fg=SUCCESS, font=FONT_NORMAL)
        self.count_label.pack(side="left")

    # -- Public API --
    def get_folder(self) -> str:
        return self.folder_var.get()

    def set_busy(self, busy: bool):
        self.dl_btn.set_disabled(busy)
        self.browse_btn.set_disabled(busy)

    def reset_progress(self):
        self.progress.set(0)
        self.speed_label.config(text="")
        self.eta_label.config(text="")
        self.file_label.config(text="")
        self.overall_progress.set(0)
        self.overall_label.config(text="Playlist: 0/0")

    def update_progress(self, pct, speed, eta, filename):
        self.progress.set(pct)
        self.speed_label.config(text=speed)
        self.eta_label.config(text=eta)
        # Truncate long filenames
        if len(filename) > 50:
            filename = "…" + filename[-47:]
        self.file_label.config(text=filename)

    def update_overall(self, current, total):
        pct = (current / total * 100) if total else 0
        self.overall_progress.set(pct)
        self.overall_label.config(text=f"Playlist: {current}/{total}")

    def show_overall(self, show):
        if show:
            self.overall_frame.pack(fill="x", pady=(PAD_S, 0), before=self.count_frame)
        else:
            self.overall_frame.pack_forget()

    def set_count(self, n):
        self.count_label.config(text=f"  Downloaded: {n} file{'s' if n != 1 else ''}")

    # -- Internal --
    def _pick_folder(self):
        folder = filedialog.askdirectory(title="Choose Download Folder")
        if folder:
            self.folder_var.set(folder)

    def _start(self):
        self._on_download()


# ═══════════════════════════════════════════════════════════════════════════════
# Section: Scrollable Log Panel
# ═══════════════════════════════════════════════════════════════════════════════

class LogSection(CardFrame):
    """Scrollable, colour-coded log with timestamp and clear button."""

    def __init__(self, master, **kw):
        super().__init__(master, title="Log", icon="📋", **kw)

        # Text widget
        text_frame = tk.Frame(self.content, bg=BG_BASE)
        text_frame.pack(fill="both", expand=True)

        self.text = tk.Text(
            text_frame, wrap="word", height=10, state="disabled",
            bg=BG_BASE, fg=FG_SECONDARY, insertbackground=FG_PRIMARY,
            font=FONT_MONO, borderwidth=0, highlightthickness=0,
            selectbackground=ACCENT_BLUE, selectforeground="white",
            padx=8, pady=8,
        )
        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        # Tags
        self.text.tag_configure("info", foreground=FG_SECONDARY)
        self.text.tag_configure("success", foreground=SUCCESS)
        self.text.tag_configure("warning", foreground=WARNING)
        self.text.tag_configure("error", foreground=ERROR)
        self.text.tag_configure("accent", foreground=ACCENT_BLUE)
        self.text.tag_configure("time", foreground=FG_DIM)

        # Clear button
        btn_row = tk.Frame(self.content, bg=BG_SURFACE)
        btn_row.pack(fill="x", pady=(PAD_S, 0))
        self.clear_btn = HoverButton(btn_row, text="🗑  Clear Log", width=110, height=30,
                                     command=self.clear)
        self.clear_btn.pack(side="right")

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
    def build_options(fmt, folder, audio_bitrate, video_height,
                      meta_opts, is_playlist, playlist_title, progress_hook) -> dict:
        if is_playlist and playlist_title:
            outtmpl = os.path.join(folder, _sanitize(playlist_title), "%(title)s.%(ext)s")
        else:
            outtmpl = os.path.join(folder, "%(title)s.%(ext)s")

        opts = {
            "outtmpl": outtmpl,
            "noplaylist": not is_playlist,
            "ignoreerrors": True,
            "quiet": True,
            "no_warnings": True,
            "progress_hooks": [progress_hook],
            "retries": 5,
            "fragment_retries": 5,
        }
        postprocessors = []

        if fmt == "mp3":
            opts["format"] = "bestaudio/best"
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}
            if audio_bitrate:
                pp["preferredquality"] = audio_bitrate
            postprocessors.append(pp)

            if meta_opts.get("embed_metadata"):
                postprocessors.append({"key": "FFmpegMetadata"})
            if meta_opts.get("embed_thumbnail"):
                postprocessors.append({"key": "EmbedThumbnail"})
                opts["writethumbnail"] = True
            if meta_opts.get("write_thumbnail"):
                opts["writethumbnail"] = True
        else:
            if video_height:
                opts["format"] = (
                    f"bestvideo[height<={video_height}]+bestaudio/"
                    f"best[height<={video_height}]/best"
                )
            else:
                opts["format"] = "bestvideo+bestaudio/best"
            opts["merge_output_format"] = "mp4"

        opts["postprocessors"] = postprocessors
        return opts

    def download(self, url: str, opts: dict):
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([url])


# ═══════════════════════════════════════════════════════════════════════════════
# Main Application
# ═══════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    """Root window and controller."""

    def __init__(self):
        super().__init__()

        self.title("Universal Media Downloader")
        self.geometry("880x850")
        self.minsize(640, 600)
        self.configure(bg=BG_BASE)

        # Try to set dark title bar on Windows 10/11
        try:
            from ctypes import windll, byref, sizeof, c_int
            HWND = windll.user32.GetParent(self.winfo_id())
            DWMWA_USE_IMMERSIVE_DARK_MODE = 20
            value = c_int(1)
            windll.dwmapi.DwmSetWindowAttribute(
                HWND, DWMWA_USE_IMMERSIVE_DARK_MODE, byref(value), sizeof(value)
            )
        except Exception:
            pass

        # State
        self._media_info = None
        self._is_playlist = False
        self._playlist_total = 0
        self._playlist_done = 0
        self._download_count = 0
        self._downloader = Downloader()

        self._apply_theme()
        self._build_ui()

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
        # Gradient header
        header = GradientHeader(self)
        header.pack(fill="x")

        # Scrollable body
        outer = tk.Frame(self, bg=BG_BASE)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(0, weight=1)
        outer.rowconfigure(0, weight=1)

        canvas = tk.Canvas(outer, bg=BG_BASE, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        self._body = tk.Frame(canvas, bg=BG_BASE)

        self._body.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas_window = canvas.create_window((0, 0), window=self._body, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        # Make body width track canvas
        def _resize_body(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", _resize_body)

        # Mousewheel scroll
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.bind_all("<MouseWheel>", _on_mousewheel)

        # --- Sections ---
        section_pad = {"fill": "x", "padx": PAD, "pady": (PAD_S, 0)}

        self.url_section = URLSection(self._body, on_analyze=self._on_analyze)
        self.url_section.pack(**section_pad)

        self.format_section = FormatSection(self._body)
        self.format_section.pack(**section_pad)

        self.download_section = DownloadSection(self._body, on_download=self._on_download)
        self.download_section.pack(**section_pad)

        self.log_section = LogSection(self._body)
        self.log_section.pack(fill="both", expand=True, padx=PAD, pady=(PAD_S, PAD))

        # Footer
        footer = tk.Frame(self, bg=BG_BASE, height=30)
        footer.pack(fill="x")
        tk.Label(footer, text="© 2026 Universal Media Downloader  •  yt-dlp + FFmpeg",
                 bg=BG_BASE, fg=FG_MUTED, font=FONT_SMALL).pack(pady=4)

        self.log_section.log("Ready. Paste a URL and click Analyze to begin.", "accent")

    # ─── Analyze (threaded) ───────────────────────────────────────────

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

    # ─── Download (threaded) ──────────────────────────────────────────

    def _on_download(self):
        url = self.url_section.get_url()
        if not url:
            messagebox.showwarning("No URL", "Please paste a media URL first.")
            return

        folder = self.download_section.get_folder()
        if not folder or not os.path.isdir(folder):
            messagebox.showwarning("Invalid Folder", "Please choose a valid download folder.")
            return

        fmt = self.format_section.get_format()
        audio_bitrate = self.format_section.get_audio_bitrate()
        video_height = self.format_section.get_video_height()
        meta_opts = self.format_section.get_metadata_options()

        is_playlist = self._is_playlist
        playlist_title = self._media_info.get("title") if is_playlist and self._media_info else None

        self.download_section.reset_progress()
        self.download_section.show_overall(is_playlist and self._playlist_total > 1)
        self._playlist_done = 0

        self.download_section.set_busy(True)
        self.url_section.set_busy(True)
        self.log_section.log(f"Downloading as {fmt.upper()}…", "accent")

        def _progress_hook(d):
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

            elif status == "finished":
                fname = os.path.basename(d.get("filename", ""))
                self.after(0, lambda: self.download_section.update_progress(100, "", "✓ Done", fname))
                self._playlist_done += 1
                self._download_count += 1
                done, total = self._playlist_done, self._playlist_total
                self.after(0, lambda: self.download_section.update_overall(done, total))
                self.after(0, lambda: self.download_section.set_count(self._download_count))
                self.after(0, lambda: self.log_section.log(f"✔ {fname}", "success"))

        def _worker():
            try:
                opts = Downloader.build_options(
                    fmt=fmt, folder=folder, audio_bitrate=audio_bitrate,
                    video_height=video_height, meta_opts=meta_opts,
                    is_playlist=is_playlist, playlist_title=playlist_title,
                    progress_hook=_progress_hook,
                )
                self._downloader.download(url, opts)
                self.after(0, lambda: self.log_section.log("All downloads complete!", "success"))
                self.after(0, lambda: messagebox.showinfo("Complete", "Download finished successfully!"))
            except yt_dlp.utils.DownloadError as exc:
                msg = self._friendly_error(exc)
                self.after(0, lambda: self.log_section.log(f"Download error: {msg}", "error"))
                self.after(0, lambda: messagebox.showerror("Download Error", msg))
            except Exception as exc:
                msg = self._friendly_error(exc)
                self.after(0, lambda: self.log_section.log(f"Error: {msg}", "error"))
                self.after(0, lambda: messagebox.showerror("Error", msg))
            finally:
                self.after(0, lambda: self.download_section.set_busy(False))
                self.after(0, lambda: self.url_section.set_busy(False))

        threading.Thread(target=_worker, daemon=True).start()

    # ─── Friendly errors ──────────────────────────────────────────────

    @staticmethod
    def _friendly_error(exc):
        msg = str(exc).lower()
        checks = [
            (["ffmpeg", "ffprobe"],
             "FFmpeg is not installed or not on PATH.\n\n"
             "Install from https://ffmpeg.org and add to PATH."),
            (["urlopen error", "connection", "timed out", "network"],
             "Network error — check your internet connection and try again."),
            (["drm", "widevine"],
             "This content is DRM-protected and cannot be downloaded."),
            (["login", "sign in", "authentication"],
             "This content requires login/authentication."),
            (["age", "restrict"],
             "This content is age-restricted."),
            (["geo", "not available in your country", "blocked"],
             "This content is geo-restricted in your region."),
            (["private", "unavailable", "removed", "deleted"],
             "This media is private, unavailable, or removed."),
            (["unsupported url", "no suitable"],
             "This website or URL is not supported."),
            (["permission", "access denied", "errno"],
             "File system error — try a different download folder."),
        ]
        for keywords, friendly in checks:
            if any(k in msg for k in keywords):
                return friendly
        return str(exc)


# ═══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = App()
    app.mainloop()
