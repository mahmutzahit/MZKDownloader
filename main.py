import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlsplit

from PySide6.QtCore import (
    QEvent,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontDatabase,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from downloader import DownloadWorker


def setup_logging():
    local_app_data = os.environ.get("LOCALAPPDATA")
    base_dir = (
        Path(local_app_data)
        if local_app_data
        else Path.home() / "AppData" / "Local"
    )
    log_dir = base_dir / "MZKDownloader"

    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_dir / "mzk_log.txt",
            maxBytes=512 * 1024,
            backupCount=1,
            encoding="utf-8",
        )
        logging.basicConfig(
            handlers=[handler],
            level=logging.ERROR,
            format="%(asctime)s - %(levelname)s - %(message)s",
        )
    except OSError:
        logging.basicConfig(
            handlers=[logging.NullHandler()],
            level=logging.ERROR,
        )


setup_logging()


def choose_ui_font():
    installed = set(QFontDatabase.families())
    for name in ("Poppins", "Montserrat", "Century Gothic", "Aptos", "Segoe UI"):
        if name in installed:
            return name
    return "Arial"


class TitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_offset = None
        self.setFixedHeight(32)

        minimize = QPushButton("—")
        minimize.setObjectName("windowButton")
        minimize.setFixedSize(34, 30)
        minimize.setCursor(Qt.CursorShape.PointingHandCursor)
        minimize.clicked.connect(parent.showMinimized)

        close = QPushButton("✕")
        close.setObjectName("closeButton")
        close.setFixedSize(34, 30)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(parent.close)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addStretch()
        layout.addWidget(minimize)
        layout.addWidget(close)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            if event.position().y() <= 8:
                self.window().begin_vertical_resize("top", event)
                return
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self.window().frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.window().is_resizing():
            self.window().update_vertical_resize(event)
            return

        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self.window().move(
                event.globalPosition().toPoint() - self._drag_offset
            )

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self.window().is_resizing():
            self.window().end_vertical_resize()
            return
        self._drag_offset = None


class CheckBadge(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(22, 22)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#b4d4ff"))
        painter.drawEllipse(QRectF(0.5, 0.5, 21, 21))

        pen = QPen(QColor("#161c24"))
        pen.setWidthF(2.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        path = QPainterPath()
        path.moveTo(6.6, 11.4)
        path.lineTo(9.8, 14.5)
        path.lineTo(15.6, 7.8)
        painter.drawPath(path)


class ModeButton(QPushButton):
    def __init__(self, label, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedHeight(42)
        self.setObjectName("modeButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.badge = CheckBadge(self)
        self.badge.hide()

        self.label = QLabel(label)
        self.label.setObjectName("modeLabel")
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout = QHBoxLayout()
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(8)
        layout.addStretch()
        layout.addWidget(self.badge)
        layout.addWidget(self.label)
        layout.addStretch()
        self.setLayout(layout)

        self.toggled.connect(self.badge.setVisible)


class HoverButton(QPushButton):
    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(8)
        self.shadow.setOffset(0, 2)
        self.shadow.setColor(QColor(0, 0, 0, 45))
        self.setGraphicsEffect(self.shadow)

        self._blur_animation = QPropertyAnimation(
            self.shadow, b"blurRadius", self
        )
        self._offset_animation = QPropertyAnimation(
            self.shadow, b"yOffset", self
        )

    def enterEvent(self, event):
        self._animate_shadow(13, 3)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_shadow(8, 2)
        super().leaveEvent(event)

    def _animate_shadow(self, blur, offset):
        self._blur_animation.stop()
        self._offset_animation.stop()

        self._blur_animation.setDuration(160)
        self._blur_animation.setStartValue(self.shadow.blurRadius())
        self._blur_animation.setEndValue(blur)
        self._blur_animation.start()

        self._offset_animation.setDuration(160)
        self._offset_animation.setStartValue(self.shadow.yOffset())
        self._offset_animation.setEndValue(offset)
        self._offset_animation.start()


class ClearableLineEdit(QLineEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTextMargins(0, 0, 38, 0)

        self.clear_button = HoverButton("×", self)
        self.clear_button.setObjectName("urlClearButton")
        self.clear_button.setFixedSize(26, 26)
        self.clear_button.setToolTip("Bağlantıyı temizle")
        self.clear_button.clicked.connect(self.clear)
        self.clear_button.hide()

        self.textChanged.connect(
            lambda text: self.clear_button.setVisible(bool(text))
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.clear_button.move(
            self.width() - self.clear_button.width() - 8,
            (self.height() - self.clear_button.height()) // 2,
        )


class VectorIcon(QWidget):
    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(46, 46)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#b8bac2"))
        pen.setWidthF(2.1)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.kind == "audio":
            painter.drawEllipse(QRectF(8, 29, 10, 8))
            painter.drawEllipse(QRectF(25, 25, 10, 8))

            path = QPainterPath()
            path.moveTo(18, 33)
            path.lineTo(18, 11)
            path.lineTo(35, 7)
            path.lineTo(35, 29)
            painter.drawPath(path)
            painter.drawLine(18, 16, 35, 12)
            return

        painter.drawRoundedRect(QRectF(7, 19, 22, 16), 3, 3)

        lens = QPainterPath()
        lens.moveTo(29, 24)
        lens.lineTo(38, 20)
        lens.lineTo(38, 35)
        lens.lineTo(29, 31)
        lens.closeSubpath()
        painter.drawPath(lens)

        painter.save()
        painter.translate(7, 18)
        painter.rotate(-14)
        painter.drawRoundedRect(QRectF(0, -5.5, 22, 5), 1.5, 1.5)
        painter.drawLine(6, -5.5, 9, -0.5)
        painter.drawLine(13, -5.5, 16, -0.5)
        painter.drawLine(19, -5.5, 21, -0.5)
        painter.restore()


class FolderCard(QFrame):
    clicked = Signal()

    def __init__(self, icon_kind, label, parent=None):
        super().__init__(parent)
        self.setObjectName("folderCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        icon_box = QFrame()
        icon_box.setObjectName("folderIconBox")
        icon_box.setFixedWidth(116)
        icon_box.setMinimumHeight(76)
        icon_box.setMaximumHeight(112)
        icon_box.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )

        icon_layout = QVBoxLayout(icon_box)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.addWidget(
            VectorIcon(icon_kind),
            0,
            Qt.AlignmentFlag.AlignCenter,
        )

        text = QLabel(label)
        text.setObjectName("folderLabel")
        text.setFixedHeight(18)
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 10)
        layout.setSpacing(8)
        layout.addWidget(
            icon_box,
            1,
            Qt.AlignmentFlag.AlignHCenter,
        )
        layout.addWidget(text, 0, Qt.AlignmentFlag.AlignHCenter)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class PlaylistDialog(QDialog):
    def __init__(self, count=0, parent=None):
        super().__init__(parent)
        self.choice = None
        self.setWindowTitle("Oynatma listesi")
        self.setMinimumWidth(320)

        title = QLabel("Oynatma listesi algılandı")
        title.setObjectName("dialogTitle")

        count_text = f" — {count} video" if count else ""
        message = QLabel(
            f"Bu bağlantı bir oynatma listesi içeriyor{count_text}. "
            "Nasıl devam edelim?"
        )
        message.setWordWrap(True)

        single = HoverButton("Sadece bu videoyu indir")
        all_items = HoverButton("Tüm listeyi indir")

        single.clicked.connect(lambda: self._choose("single"))
        all_items.clicked.connect(lambda: self._choose("all"))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(13)
        layout.addWidget(title)
        layout.addWidget(message)
        layout.addWidget(single)
        layout.addWidget(all_items)

    def _choose(self, choice):
        self.choice = choice
        self.accept()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()

        self.worker = None
        self.worker_result = None
        self.current_url = ""
        self.close_after_worker = False
        self.format_type = "mp4"
        self._resize_edge = None
        self._resize_start_y = 0
        self._resize_start_geom = None

        self._probe_messages = [
            "Bağlantı bilgileri kontrol ediliyor...",
            "Video bilgileri alınıyor...",
            "İndirme seçenekleri hazırlanıyor...",
        ]
        self._probe_message_index = 0
        self.probe_timer = QTimer(self)
        self.probe_timer.setInterval(900)
        self.probe_timer.timeout.connect(self._animate_probe_status)

        self.setWindowTitle("MZK Downloader")
        self.setFixedWidth(380)
        self.setMinimumHeight(570)
        self.setMaximumHeight(850)
        self.resize(380, 570)
        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 12, 22, 16)
        root.setSpacing(0)

        root.addWidget(TitleBar(self))
        root.addStretch(1)

        title = QLabel("MZK Downloader")
        title.setObjectName("mainTitle")
        root.addWidget(title)
        root.addStretch(2)

        self.audio_mode = ModeButton("Sesi indir")
        self.video_mode = ModeButton("Videoyu indir")
        self.audio_mode.clicked.connect(lambda: self._set_format("mp3"))
        self.video_mode.clicked.connect(lambda: self._set_format("mp4"))

        mode_frame = QFrame()
        mode_frame.setObjectName("modeFrame")
        mode_frame.setFixedHeight(52)

        mode_layout = QHBoxLayout(mode_frame)
        mode_layout.setContentsMargins(5, 5, 5, 5)
        mode_layout.setSpacing(4)
        mode_layout.addWidget(self.audio_mode)
        mode_layout.addWidget(self.video_mode)

        root.addWidget(mode_frame)
        root.addStretch(1)

        link_card = QFrame()
        link_card.setObjectName("linkCard")

        card_layout = QVBoxLayout(link_card)
        card_layout.setContentsMargins(16, 14, 16, 12)
        card_layout.setSpacing(12)

        self.url_input = ClearableLineEdit()
        self.url_input.setObjectName("urlInput")
        self.url_input.setPlaceholderText("linki buraya yapıştırın...")
        card_layout.addWidget(self.url_input)

        self.progress = QProgressBar()
        self.progress.setObjectName("progress")
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        card_layout.addWidget(self.progress)

        self.progress_text = QLabel("İndirmeye hazır")
        self.progress_text.setObjectName("progressText")
        self.progress_text.setAlignment(Qt.AlignmentFlag.AlignRight)
        card_layout.addWidget(self.progress_text)

        root.addWidget(link_card)
        root.addStretch(2)

        self.download_button = HoverButton("İndir")
        self.download_button.setObjectName("downloadButton")
        self.download_button.setFixedHeight(52)
        self.download_button.clicked.connect(self._download_clicked)
        root.addWidget(self.download_button)

        root.addStretch(1)

        self.cancel_button = HoverButton("İptal")
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setFixedSize(114, 40)
        self.cancel_button.setEnabled(True)
        self.cancel_button.clicked.connect(self._cancel_download)

        cancel_row = QHBoxLayout()
        cancel_row.addStretch()
        cancel_row.addWidget(self.cancel_button)
        cancel_row.addStretch()
        root.addLayout(cancel_row)

        root.addStretch(2)

        folders_title = QLabel("Klasörler")
        folders_title.setObjectName("sectionTitle")
        root.addWidget(folders_title)
        root.addSpacing(8)

        self.audio_folder = FolderCard("audio", "Ses dosyası")
        self.video_folder = FolderCard("video", "Video dosyası")

        self.audio_folder.clicked.connect(
            lambda: self._open_download_folder("MP3_Muzikler")
        )
        self.video_folder.clicked.connect(
            lambda: self._open_download_folder("MP4_Videolar")
        )

        folders = QHBoxLayout()
        folders.setSpacing(14)
        folders.addWidget(self.audio_folder)
        folders.addWidget(self.video_folder)
        root.addLayout(folders)

        root.addSpacing(6)

        self.status = QLabel("")
        self.status.setObjectName("status")
        self.status.setFixedHeight(16)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.status)

        self._apply_styles()
        self._set_format("mp3")

    def is_resizing(self):
        return self._resize_edge is not None

    def begin_vertical_resize(self, edge, event: QMouseEvent):
        window_handle = self.windowHandle()
        qt_edge = Qt.Edge.TopEdge if edge == "top" else Qt.Edge.BottomEdge

        if window_handle is not None and window_handle.startSystemResize(qt_edge):
            event.accept()
            return

        self._resize_edge = edge
        self._resize_start_y = event.globalPosition().toPoint().y()
        self._resize_start_geom = self.geometry()
        event.accept()

    def update_vertical_resize(self, event: QMouseEvent):
        if self._resize_edge is None or self._resize_start_geom is None:
            return

        delta_y = event.globalPosition().toPoint().y() - self._resize_start_y
        geometry = self._resize_start_geom

        if self._resize_edge == "bottom":
            new_height = max(
                self.minimumHeight(),
                min(self.maximumHeight(), geometry.height() + delta_y),
            )
            self.setGeometry(
                geometry.x(),
                geometry.y(),
                geometry.width(),
                new_height,
            )
        elif self._resize_edge == "top":
            new_height = max(
                self.minimumHeight(),
                min(self.maximumHeight(), geometry.height() - delta_y),
            )
            new_y = geometry.bottom() - new_height + 1
            self.setGeometry(
                geometry.x(),
                new_y,
                geometry.width(),
                new_height,
            )

        event.accept()

    def end_vertical_resize(self):
        self._resize_edge = None
        self._resize_start_geom = None
        self.unsetCursor()

    def event(self, event):
        if event.type() == QEvent.Type.HoverMove and not self.is_resizing():
            y = event.position().y()
            if y <= 10 or y >= self.height() - 14:
                self.setCursor(Qt.CursorShape.SizeVerCursor)
            else:
                self.unsetCursor()
        return super().event(event)

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            y = event.position().y()
            if y <= 10:
                self.begin_vertical_resize("top", event)
                return
            if y >= self.height() - 14:
                self.begin_vertical_resize("bottom", event)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self.is_resizing():
            self.update_vertical_resize(event)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if self.is_resizing():
            self.end_vertical_resize()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor("#121316"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(self.rect(), 28, 28)

        painter.setBrush(QColor("#3c404b"))
        bar_x = (self.width() - 40) / 2
        painter.drawRoundedRect(QRectF(bar_x, 5, 40, 2.5), 1.25, 1.25)
        painter.drawRoundedRect(
            QRectF(bar_x, self.height() - 7, 40, 2.5),
            1.25,
            1.25,
        )

    def _apply_styles(self):
        rules = [
            "QWidget { color: #f3f4f6; font-size: 13px; }",
            "QPushButton { border: none; outline: none; }",
            "QLabel#mainTitle { color: #f7f7f8; font-size: 27px; font-weight: 700; }",
            "QPushButton#windowButton, QPushButton#closeButton { color: #d1d3d8; background: transparent; border-radius: 15px; font-size: 18px; }",
            "QPushButton#windowButton:hover { background-color: #282a2f; color: white; }",
            "QPushButton#closeButton:hover { background-color: #e0433a; color: white; }",
            "QFrame#modeFrame { background-color: #1c1d21; border-radius: 26px; }",
            "QPushButton#modeButton { background: transparent; border-radius: 21px; color: #f7f7f8; padding: 0; }",
            "QPushButton#modeButton:checked { background-color: #2b2d33; color: #f7f7f8; }",
            "QLabel#modeLabel { background: transparent; border: none; color: #f7f7f8; font-size: 13px; font-weight: 600; }",
            "QFrame#linkCard { background-color: #1c1d21; border-radius: 22px; }",
            "QLineEdit#urlInput { background-color: #e6e7eb; color: #24252a; border: none; border-radius: 22px; padding: 0 18px; min-height: 44px; selection-background-color: #a9cfff; font-size: 13px; }",
            "QPushButton#urlClearButton { color: #555963; background-color: #d1d3d8; border: none; border-radius: 13px; font-size: 20px; font-weight: 500; padding: 0; }",
            "QPushButton#urlClearButton:hover { color: #3d424b; background-color: #bfc3ca; }",
            "QProgressBar#progress { background-color: #2d2f36; border: none; border-radius: 3px; min-height: 6px; max-height: 6px; }",
            "QProgressBar#progress::chunk { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b4d4ff, stop:1 #b8ece6); border-radius: 3px; }",
            "QLabel#progressText { color: #9a9ca6; font-size: 12px; }",
            "QPushButton#downloadButton { color: #161b22; background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #b4d4ff, stop:1 #b8ece6); border-radius: 26px; font-size: 16px; font-weight: 700; }",
            "QPushButton#downloadButton:hover { background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #bedaff, stop:1 #c2f0eb); }",
            "QPushButton#downloadButton:pressed { background: #a6caf8; }",
            "QPushButton#downloadButton:disabled { color: #848b95; background: #3d434c; }",
            "QPushButton#cancelButton { color: white; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #e8443a, stop:1 #cf3229); border-top: 1px solid #f26860; border-bottom: 1px solid #a8221a; border-radius: 20px; font-size: 14px; font-weight: 700; }",
            "QPushButton#cancelButton:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #f05248, stop:1 #d93b32); }",
            "QPushButton#cancelButton:pressed { background: #c72d24; }",
            "QPushButton#cancelButton:disabled { color: #a98482; background: #573635; }",
            "QLabel#sectionTitle { color: #f3f4f6; font-size: 16px; font-weight: 600; }",
            "QFrame#folderCard { background-color: #1c1d21; border-radius: 18px; }",
            "QFrame#folderCard:hover { background-color: #24262b; }",
            "QFrame#folderIconBox { background-color: #282a2f; border-radius: 14px; }",
            "QLabel#folderLabel { background: transparent; color: #d0d2da; font-size: 12px; }",
            "QLabel#status { color: #8e919b; font-size: 11px; }",
            "QDialog { background-color: #1c1d21; color: #f3f4f6; }",
            "QLabel#dialogTitle { color: #f3f4f6; font-size: 16px; font-weight: 700; }",
            "QDialog QPushButton { background-color: #2b2d33; color: #f3f4f6; border-radius: 10px; padding: 10px; }",
            "QDialog QPushButton:hover { background-color: #393c44; }",
            "QDialog QPushButton#secondaryButton { background: transparent; color: #a5a7b0; }",
        ]
        self.setStyleSheet("\n".join(rules))

    def _set_format(self, format_type):
        self.format_type = format_type
        self.audio_mode.setChecked(format_type == "mp3")
        self.video_mode.setChecked(format_type == "mp4")

    def _valid_url(self):
        value = self.url_input.text().strip()

        try:
            parsed = urlsplit(value)
            valid = (
                parsed.scheme in ("http", "https")
                and parsed.hostname is not None
            )
        except ValueError:
            valid = False

        if not valid:
            QMessageBox.warning(
                self,
                "Bağlantı gerekli",
                "Lütfen http:// veya https:// ile başlayan "
                "geçerli bir bağlantı girin.",
            )
            return None

        return value

    @staticmethod
    def _url_has_playlist_marker(url):
        try:
            parsed = urlsplit(url)
            query = parse_qs(parsed.query)

            if query.get("list"):
                return True

            return "/playlist" in parsed.path.lower()
        except ValueError:
            return False

    def _download_clicked(self):
        if self.worker is not None:
            return

        url = self._valid_url()
        if url is None:
            return

        self.current_url = url
        self.progress.setValue(0)

        if self._url_has_playlist_marker(url):
            self._show_playlist_dialog()
        else:
            self._start_worker("probe")

    def _show_playlist_dialog(self, count=0):
        self.probe_timer.stop()
        self.progress_text.setText("Oynatma listesi algılandı.")

        dialog = PlaylistDialog(count, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._start_worker("download", dialog.choice)
        else:
            self._reset_after_cancel()

    def _start_worker(self, task, playlist_mode=None):
        if self.worker is not None:
            return

        self.worker_result = None
        self.worker = DownloadWorker(
            url=self.current_url,
            format_type=self.format_type,
            task=task,
            playlist_mode=playlist_mode,
        )

        self.worker.progress.connect(self._on_progress)
        self.worker.playlist_found.connect(
            lambda count: self._set_result("playlist", count)
        )
        self.worker.single_video_ready.connect(
            lambda: self._set_result("single", None)
        )
        self.worker.completed.connect(
            lambda folder: self._set_result("completed", folder)
        )
        self.worker.failed.connect(
            lambda error: self._set_result("failed", error)
        )
        self.worker.finished.connect(self._on_worker_finished)

        self._set_busy(True)
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("İptal")

        if task == "probe":
            self._probe_message_index = 0
            self.progress_text.setText("Bağlantı kontrol ediliyor...")
            self.probe_timer.start()
        else:
            self.probe_timer.stop()
            self.status.setText("İndirme başlatılıyor...")
            self.progress_text.setText("Lütfen bekleyin")

        self.worker.start()

    def _animate_probe_status(self):
        if self.worker is None:
            self.probe_timer.stop()
            return

        if getattr(self.worker, "cancel_requested", False):
            self.probe_timer.stop()
            return

        message = self._probe_messages[self._probe_message_index]
        self.status.setText(message)
        self._probe_message_index = (
            self._probe_message_index + 1
        ) % len(self._probe_messages)

    def _set_result(self, kind, value):
        self.worker_result = (kind, value)

    def _on_progress(self, percent, filename):
        if (
            self.worker is None
            or getattr(self.worker, "cancel_requested", False)
        ):
            return

        self.progress.setValue(max(0, min(100, int(percent))))

        if filename == "::PROCESSING::":
            self.progress_text.setText("Dosya işleniyor...")
            self.status.setText("Dönüştürme veya birleştirme yapılıyor...")
        else:
            self.progress_text.setText(f"%{percent:.0f}")
            self.status.setText(f"İndiriliyor: {filename[:34]}")

    def _reset_after_cancel(self):
        self.probe_timer.stop()
        self._set_busy(False)

        self.url_input.clear()
        self.progress.setValue(0)
        self.progress_text.setText("İndirmeye hazır")
        self.cancel_button.setText("İptal")
        self.cancel_button.setEnabled(True)
        self._set_format("mp3")

        self.status.setText("İndirme iptal edildi.")
        QTimer.singleShot(2500, self._clear_cancel_status)

    def _clear_cancel_status(self):
        if (
            self.worker is None
            and self.status.text() == "İndirme iptal edildi."
        ):
            self.status.clear()

    def _reset_after_completion(self):
        if (
            self.worker is not None
            or self.status.text() != "İndirme başarıyla tamamlandı."
        ):
            return

        self.url_input.clear()
        self.progress.setValue(0)
        self.progress_text.setText("İndirmeye hazır")
        self.cancel_button.setText("İptal")
        self._set_busy(False)
        self._set_format("mp3")
        self.status.clear()

    def _on_worker_finished(self):
        worker = self.worker
        if worker is None:
            return

        self.probe_timer.stop()

        cancelled = worker.cancel_requested
        result = self.worker_result
        self.worker = None
        self.worker_result = None
        self.cancel_button.setText("İptal")
        self.cancel_button.setEnabled(True)

        if self.close_after_worker:
            self.close()
            return

        if cancelled:
            self._reset_after_cancel()
            return

        if result is None:
            self._set_busy(False)
            self.status.setText("İşlem tamamlanamadı.")
            return

        kind, value = result

        if kind == "playlist":
            self._set_busy(False)
            self._show_playlist_dialog(value)

        elif kind == "single":
            self._start_worker("download", "single")

        elif kind == "completed":
            self._set_busy(False)
            self.progress.setValue(100)
            self.progress_text.setText("Tamamlandı - %100")
            self.status.setText("İndirme başarıyla tamamlandı.")
            QTimer.singleShot(5000, self._reset_after_completion)

        elif kind == "failed":
            self._set_busy(False)
            self.status.setText("İndirme tamamlanamadı.")
            logging.error("İndirme hatası: %s", value)
            QMessageBox.critical(
                self,
                "İndirme hatası",
                f"Bir sorun oluştu:\n{value}",
            )

    def _cancel_download(self):
        if self.worker is None:
            return

        if getattr(self.worker, "cancel_requested", False):
            return

        self.probe_timer.stop()
        self.worker.cancel()

        self.cancel_button.setText("Durduruluyor...")
        self.download_button.setEnabled(False)
        self.url_input.setEnabled(False)
        self.audio_mode.setEnabled(False)
        self.video_mode.setEnabled(False)

        self.progress_text.setText("İptal ediliyor...")
        self.status.setText("İşlem iptal ediliyor...")

    def _set_busy(self, busy):
        self.download_button.setEnabled(not busy)
        self.cancel_button.setEnabled(True)
        self.url_input.setEnabled(not busy)
        self.audio_mode.setEnabled(not busy)
        self.video_mode.setEnabled(not busy)

    def _open_download_folder(self, folder_name):
        folder = DownloadWorker.download_directory(folder_name)

        try:
            folder.mkdir(parents=True, exist_ok=True)
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        except OSError as exc:
            QMessageBox.warning(
                self,
                "Klasör açılamadı",
                f"{folder}\n\n{exc}",
            )

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            answer = QMessageBox.question(
                self,
                "İndirme sürüyor",
                "İptal isteği gönderip uygulamayı kapatmak istiyor musunuz?",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )

            if answer == QMessageBox.StandardButton.No:
                event.ignore()
                return

            self.close_after_worker = True
            self.probe_timer.stop()
            self.worker.cancel()

            for widget in (
                self.download_button,
                self.cancel_button,
                self.url_input,
                self.audio_mode,
                self.video_mode,
            ):
                widget.setEnabled(False)

            self.status.setText(
                "İşlem durduruluyor; pencere işlem bitince kapanacak..."
            )
            event.ignore()
            return

        event.accept()


app = QApplication.instance() or QApplication(sys.argv)
app.setStyle("Fusion")

ui_font = choose_ui_font()
app.setFont(QFont(ui_font, 10))

DownloadWorker.cleanup_stale_temp_dirs()

window = MainWindow()
window.show()
window.raise_()
window.activateWindow()
sys.exit(app.exec())