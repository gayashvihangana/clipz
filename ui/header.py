"""The top bar: the Clipz logo, the page tabs, Settings and the window buttons.

It is also the window's title bar, so the window drags by its empty parts.
"""

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget
from qfluentwidgets import FluentIcon, TogglePushButton
from qfluentwidgets.window.fluent_window import FluentTitleBar

from . import theme

HEIGHT = 56


def draw_logo(painter, rect, fill, mark):
    """The Clipz mark: a rounded square with a play triangle pointing down
    (play + download). Drawn on a 34 x 34 grid, scaled to rect."""

    scale = rect.width() / 34
    painter.save()
    painter.translate(rect.topLeft())
    painter.scale(scale, scale)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(fill)
    painter.drawRoundedRect(QRectF(0, 0, 34, 34), 10, 10)

    pen = QPen(mark, 2.5)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(mark)
    painter.drawPolygon(
        QPolygonF([QPointF(10.5, 12.5), QPointF(23.5, 12.5), QPointF(17, 23)])
    )
    painter.restore()


def logo_pixmap(size, dark=False):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    index = 1 if dark else 0
    draw_logo(
        painter,
        QRectF(0, 0, size, size),
        QColor(theme.GREEN[index]),
        QColor(theme.ON_GREEN[index]),
    )
    painter.end()
    return pixmap


class Logo(QWidget):
    """Mark + "clipz" wordmark."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(108, 34)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        draw_logo(
            painter,
            QRectF(0, 1, 32, 32),
            theme.pick(theme.GREEN),
            theme.pick(theme.ON_GREEN),
        )

        font = QFont("Segoe UI Variable Display")
        font.setPixelSize(22)
        font.setWeight(QFont.Weight.ExtraBold)
        font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 97)
        painter.setFont(font)
        painter.setPen(theme.pick(theme.TEXT))
        painter.drawText(
            QRectF(41, 0, 70, 34),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            theme.APP_NAME.lower(),
        )


class Tab(QPushButton):
    """A page tab: its name, an optional count, and a green underline when
    it's the page you're on."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(text)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(8)

        self.label = QLabel(text, self)
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.label)

        # "4" while downloads run (see set_count)
        self.badge = QLabel(self)
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedHeight(20)
        self.badge.setMinimumWidth(20)
        self.badge.hide()
        layout.addWidget(self.badge)

        self.restyle()

    def text(self):
        return self.label.text()

    def sizeHint(self):
        # As wide as the name and count (a button only measures its own text)
        return QSize(self.layout().sizeHint().width(), HEIGHT)

    def minimumSizeHint(self):
        return self.sizeHint()

    def set_count(self, count):
        self.badge.setText(str(count))
        self.badge.setVisible(bool(count))
        self.updateGeometry()
        self.setAccessibleName(
            f"{self.label.text()}, {count}" if count else self.label.text()
        )

    def set_selected(self, selected):
        self.selected = selected
        self.restyle()

    def restyle(self):
        text = theme.pick(theme.TEXT if self.selected else theme.MUTED).name()
        weight = 700 if self.selected else 600
        self.label.setStyleSheet(
            f"color:{text}; font: {weight} 15px 'Segoe UI Variable Text','Segoe UI';"
            "background:transparent"
        )
        self.badge.setStyleSheet(
            f"color:{theme.pick(theme.ON_GREEN).name()};"
            f"background:{theme.pick(theme.BADGE).name()};"
            "border-radius:10px; padding:0 6px;"
            "font: 700 12px 'Segoe UI Variable Text','Segoe UI'"
        )
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        if self.underMouse() and not self.selected:
            hover = QColor(theme.pick(theme.TEXT))
            hover.setAlpha(12)
            painter.setBrush(hover)
            painter.drawRoundedRect(QRectF(0, 10, self.width(), HEIGHT - 20), 8, 8)

        if self.selected:
            painter.setBrush(theme.pick(theme.GREEN))
            painter.drawRoundedRect(
                QRectF(2, HEIGHT - 3, self.width() - 4, 3), 1.5, 1.5
            )

        if self.hasFocus():
            pen = QPen(theme.pick(theme.TEXT), 1.5)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(1, 11, self.width() - 2, HEIGHT - 22), 8, 8)

    def enterEvent(self, event):
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.update()


class Header(FluentTitleBar):
    """The window's title bar, made into the app's top bar."""

    tabClicked = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.setFixedHeight(HEIGHT)

        # The logo replaces the small window icon and title
        self.iconLabel.hide()
        self.titleLabel.hide()

        self.logo = Logo(self)
        self.tabs = {}
        self.tab_row = QHBoxLayout()
        self.tab_row.setSpacing(14)

        # Looks pressed (green) while Settings is on show
        self.settings_button = TogglePushButton(FluentIcon.SETTING, "Settings", self)

        layout = self.hBoxLayout  # [icon, title, stretch, window buttons]
        stretch_at = layout.count() - 2
        layout.insertSpacing(stretch_at, 20)
        layout.insertWidget(stretch_at + 1, self.logo, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.insertSpacing(stretch_at + 2, 28)
        layout.insertLayout(stretch_at + 3, self.tab_row)
        # after the stretch, before the window buttons
        layout.insertWidget(
            layout.count() - 1, self.settings_button, 0, Qt.AlignmentFlag.AlignVCenter
        )
        layout.insertSpacing(layout.count() - 1, 12)

    def add_tab(self, key, text):
        tab = Tab(text, self)
        tab.clicked.connect(lambda: self.tabClicked.emit(key))
        self.tab_row.addWidget(tab)
        self.tabs[key] = tab
        return tab

    def select(self, key):
        """Underline the tab for the page on show (None: Settings is on show)."""

        for name, tab in self.tabs.items():
            tab.set_selected(name == key)
        self.settings_button.setChecked(key is None)

    def restyle(self):
        self.logo.update()
        for tab in self.tabs.values():
            tab.restyle()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.pick(theme.SURFACE))
        painter.drawRect(self.rect())
        painter.setBrush(theme.pick(theme.LINE))
        painter.drawRect(0, self.height() - 1, self.width(), 1)
