"""The Downloads page's pieces: one task per link, its row, and the history.

A DownloadTask is plain data. Its download runs on a background thread,
which only reads `cancel_requested` / `resume_event`; everything else is
changed on the UI thread (by the window).
"""

import itertools
import json
import os
import threading
import time

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from qfluentwidgets import (
    BodyLabel,
    CaptionLabel,
    FluentIcon,
    PrimaryPushButton,
    ProgressBar,
    PushButton,
    SimpleCardWidget,
    ToolTipFilter,
    TransparentToolButton,
)

import core
from core import AUDIO, PHOTOS, human_size

from . import theme
from .widgets import Thumbnail, pil_to_pixmap

# What a download is doing
QUEUED = "queued"  # waiting for a free slot
DOWNLOADING = "downloading"
PAUSED = "paused"
DONE = "done"
FAILED = "failed"
CANCELLED = "cancelled"

ACTIVE = (QUEUED, DOWNLOADING, PAUSED)

HISTORY_LIMIT = 100  # recent downloads remembered between sessions


class DownloadTask:
    """One link being downloaded (or finished)."""

    _ids = itertools.count(1)

    def __init__(self, url, mode, height=None, quality="", **details):
        self.id = next(self._ids)
        self.url = url
        self.mode = mode  # Video / Audio / Photos
        self.height = height  # exact pixel height to download (None = best)
        self.quality = quality  # what the user picked, e.g. "1080p"

        # What it is (from the preview, or from yt-dlp once it starts)
        self.title = details.get("title") or ""
        self.site = details.get("site") or ""
        self.thumbnail = details.get("thumbnail")  # PIL image, not saved
        self.thumbnail_url = details.get("thumbnail_url") or ""

        self.state = details.get("state", QUEUED)
        self.fraction = 0.0
        self.status = "Waiting to start…"  # line under the progress bar
        self.error = details.get("error") or ""
        self.saved = details.get("saved") or 0  # files saved
        self.path = details.get("path")  # the file (or photo folder) saved
        self.size = details.get("size") or 0
        self.finished_at = details.get("finished_at")

        # How to download it (set by the window when it's queued)
        self.job = None  # job(task) -> files saved
        self.options = None
        self.batch = 0  # links started together share a batch
        self.stop_on_error = False

        # Thread control
        self.running = False
        self.cancel_requested = False
        self.resume_event = threading.Event()
        self.resume_event.set()
        self.helper_process = None  # ffmpeg / gallery-dl, for pause / cancel
        self.asked_details = False

    @property
    def active(self):
        return self.state in ACTIVE

    def name(self):
        return self.title or self.url

    def meta(self):
        """ "YouTube · Video · 1080p" """

        parts = [self.site]
        if self.mode == AUDIO:
            parts += ["Audio", "MP3"]
        elif self.mode == PHOTOS:
            parts.append("Photos")
        else:
            parts += ["Video", self.quality]
        return "  ·  ".join(part for part in parts if part)

    def result_text(self):
        """The line shown once it's finished."""

        if self.state == DONE:
            parts = ["✓  Saved"]
            if self.mode == PHOTOS:
                parts.append(f"{self.saved} photo{'s' if self.saved != 1 else ''}")
            elif self.size:
                parts.append(human_size(self.size))
            parts.append(when(self.finished_at))
            return "  ·  ".join(part for part in parts if part)

        if self.state == CANCELLED:
            return "Cancelled  ·  " + when(self.finished_at)

        return f"✕  {self.error or 'Download failed.'}"

    # --- remembered between sessions ---

    def to_record(self):
        return {
            "url": self.url,
            "mode": self.mode,
            "height": self.height,
            "quality": self.quality,
            "title": self.title,
            "site": self.site,
            "thumbnail_url": self.thumbnail_url,
            "state": self.state,
            "error": self.error,
            "saved": self.saved,
            "path": self.path,
            "size": self.size,
            "finished_at": self.finished_at,
        }

    @classmethod
    def from_record(cls, record):
        details = {key: value for key, value in record.items() if key != "url"}
        mode = details.pop("mode", "Video")
        height = details.pop("height", None)
        quality = details.pop("quality", "")
        task = cls(record["url"], mode, height, quality, **details)
        if task.state in ACTIVE:
            # The app closed while it was downloading
            task.state, task.error = CANCELLED, ""
        return task


def when(timestamp):
    """ "5:30 PM" today, "Yesterday", or "12 Nov"."""

    if not timestamp:
        return ""

    then = time.localtime(timestamp)
    now = time.localtime()

    if then[:3] == now[:3]:
        return time.strftime("%I:%M %p", then).lstrip("0")

    yesterday = time.localtime(time.time() - 86400)
    if then[:3] == yesterday[:3]:
        return "Yesterday"

    return time.strftime("%d %b", then).lstrip("0")


def history_file():
    """Next to the settings file (so tests use their own temporary one)."""

    base, _ = os.path.splitext(core.SETTINGS_FILE)
    return base + "_downloads.json"


def load_history():
    try:
        with open(history_file(), encoding="utf-8") as file:
            records = json.load(file)
        return [DownloadTask.from_record(r) for r in records if r.get("url")]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def save_history(tasks):
    try:
        with open(history_file(), "w", encoding="utf-8") as file:
            json.dump([t.to_record() for t in tasks[:HISTORY_LIMIT]], file, indent=1)
    except OSError:
        pass  # a lost history isn't worth an error message


class ElidedLabel(BodyLabel):
    """One line that ends in "…" when it doesn't fit (never widens the window)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.full_text = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def set_full_text(self, text):
        self.full_text = text
        self.setToolTip(text)
        self.elide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.elide()

    def elide(self):
        width = max(self.width(), 40)
        self.setText(
            self.fontMetrics().elidedText(
                self.full_text, Qt.TextElideMode.ElideRight, width
            )
        )


class ThickBar(ProgressBar):
    """A progress bar you can see at a glance: a green bar on a soft track."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        radius = self.height() / 2

        track = theme.pick(theme.LINE)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(self.rect()), radius, radius)

        if self.isPaused():
            color = theme.pick(theme.MUTED)
        elif self.isError():
            color = theme.pick(theme.BAD)
        else:
            color = theme.pick(theme.GREEN)
        span = self.maximum() - self.minimum()
        fraction = (self.val - self.minimum()) / span if span else 0
        width = self.width() * max(0.0, min(1.0, fraction))
        if width > 0:
            painter.setBrush(color)
            painter.drawRoundedRect(
                QRectF(0, 0, max(width, self.height()), self.height()), radius, radius
            )


class DownloadRow(SimpleCardWidget):
    """A download: picture, title, progress and its buttons.

    A row on the Downloads page, or (tile=True) a card in the Library grid.
    """

    def __init__(self, task, actions, parent=None, tile=False):
        """actions: {"pause"|"cancel"|"open"|"folder"|"retry"|"remove": fn(task)}"""

        super().__init__(parent)
        self.task = task
        self.tile = tile
        self.setBorderRadius(14)
        self.has_picture = False

        if tile:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(10, 10, 10, 12)
            layout.setSpacing(8)
            self.thumbnail = Thumbnail(self, 200, 112)
        else:
            layout = QHBoxLayout(self)
            layout.setContentsMargins(14, 14, 10, 14)
            layout.setSpacing(16)
            self.thumbnail = Thumbnail(self, 144, 81)
        self.thumbnail.RADIUS = 10
        layout.addWidget(self.thumbnail, 0, Qt.AlignmentFlag.AlignTop)

        text = QVBoxLayout()
        text.setSpacing(3)
        if tile:
            text.setContentsMargins(4, 0, 4, 0)

        self.title = ElidedLabel(self)
        font = self.title.font()
        font.setBold(True)
        font.setPixelSize(15)
        self.title.setFont(font)
        text.addWidget(self.title)

        self.meta = CaptionLabel(self)
        theme.paint(self.meta, theme.MUTED)
        text.addWidget(self.meta)

        text.addSpacing(4)
        self.progress = ThickBar(self)
        self.progress.setRange(0, 1000)
        text.addWidget(self.progress)

        self.status = CaptionLabel(self)
        self.status.setWordWrap(True)
        text.addWidget(self.status)
        text.addStretch(1)

        layout.addLayout(text, 1)

        # Buttons; which ones show depends on the state (see refresh). On a
        # Library card, Play and Try again have words on them.
        if tile:
            button_row = QHBoxLayout()
            button_row.setContentsMargins(4, 4, 0, 0)
            button_row.setSpacing(4)
            layout.addLayout(button_row)

        self.buttons = {}
        for key, icon, tip in (
            ("pause", FluentIcon.PAUSE, "Pause"),
            ("open", FluentIcon.PLAY, "Play"),
            ("folder", FluentIcon.FOLDER, "Show in folder"),
            ("retry", FluentIcon.SYNC, "Try again"),
            ("cancel", FluentIcon.CLOSE, "Cancel"),
            ("remove", FluentIcon.DELETE, "Delete…"),
        ):
            if tile and key == "open":
                button = PrimaryPushButton(icon, tip, self)
            elif tile and key == "retry":
                button = PushButton(icon, tip, self)
            else:
                button = TransparentToolButton(icon, self)
                button.setToolTip(tip)
                button.installEventFilter(ToolTipFilter(button))
            button.setAccessibleName(tip)
            button.clicked.connect(lambda _=False, k=key: actions[k](self.task))
            if tile:
                button_row.addWidget(button)
                if key == "retry":
                    button_row.addStretch(1)
            else:
                layout.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
            self.buttons[key] = button

        self.refresh()

    def set_width(self, width):
        """Library cards: fill the grid column, picture at 16:9."""

        self.setFixedWidth(width)
        picture = width - 20
        self.thumbnail.set_size(picture, picture * 9 // 16)

    def visible_buttons(self):
        return [key for key, button in self.buttons.items() if not button.isHidden()]

    def refresh(self):
        task = self.task

        self.title.set_full_text(task.name())
        self.meta.setText(task.meta())
        self.meta.setVisible(bool(task.meta()))

        if task.thumbnail is not None and not self.has_picture:
            self.thumbnail.set_image(pil_to_pixmap(task.thumbnail))
            self.has_picture = True
        elif not self.has_picture:
            self.thumbnail.set_placeholder(
                {AUDIO: FluentIcon.MUSIC, PHOTOS: FluentIcon.PHOTO}.get(
                    task.mode, FluentIcon.VIDEO
                )
            )

        if task.active:
            self.progress.show()
            self.progress.setValue(int(task.fraction * 1000))
            if task.state == PAUSED:
                self.progress.pause()
            else:
                self.progress.resume()
            self.status.setText(task.status)
            theme.paint(self.status, theme.MUTED)
        else:
            self.progress.hide()
            self.status.setText(task.result_text())
            color = {DONE: theme.GOOD, FAILED: theme.BAD}.get(task.state, theme.MUTED)
            theme.paint(self.status, color)

        pause = self.buttons["pause"]
        if task.state == PAUSED:
            pause.setIcon(FluentIcon.PLAY)
            pause.setToolTip("Resume")
            pause.setAccessibleName("Resume")
        else:
            pause.setIcon(FluentIcon.PAUSE)
            pause.setToolTip("Pause")
            pause.setAccessibleName("Pause")

        exists = bool(task.path) and os.path.exists(task.path)
        show = {
            "pause": task.running and not task.cancel_requested,
            "cancel": task.active and not task.cancel_requested,
            "open": task.state == DONE and exists,
            "folder": task.state == DONE,
            "retry": task.state in (FAILED, CANCELLED),
            "remove": not task.active,
        }
        for key, button in self.buttons.items():
            button.setVisible(show[key])


class TileGrid(QWidget):
    """Library cards in as many columns as fit the page's width.

    Has the bits of a layout the window uses: indexOf, insertWidget and
    removeWidget."""

    MIN_WIDTH = 220
    GAP = 14

    def __init__(self, parent=None):
        super().__init__(parent)
        self.tiles = []
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(self.GAP)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.columns = 0

    def indexOf(self, tile):
        return self.tiles.index(tile) if tile in self.tiles else -1

    def insertWidget(self, index, tile):
        if tile in self.tiles:
            self.tiles.remove(tile)
        self.tiles.insert(index, tile)
        self.relayout()

    def removeWidget(self, tile):
        if tile in self.tiles:
            self.tiles.remove(tile)
            self.grid.removeWidget(tile)
            self.relayout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.relayout()

    def relayout(self):
        width = max(self.width(), self.MIN_WIDTH)
        columns = max(1, (width + self.GAP) // (self.MIN_WIDTH + self.GAP))
        tile_width = (width - self.GAP * (columns - 1)) // columns

        for tile in self.tiles:
            self.grid.removeWidget(tile)
        for index, tile in enumerate(self.tiles):
            tile.set_width(tile_width)
            self.grid.addWidget(
                tile,
                index // columns,
                index % columns,
                Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
            )
            tile.show()
        self.columns = columns
