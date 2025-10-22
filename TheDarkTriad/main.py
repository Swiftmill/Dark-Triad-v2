import json
import math
import random
import sys
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

try:  # Optional dependency for video playback
    import cv2  # type: ignore
except Exception:  # pragma: no cover - allow running without OpenCV during development
    cv2 = None


APP_ROOT = Path(__file__).resolve().parent
CONFIG_PATH = APP_ROOT / "config.json"
GLYPH_PATH = APP_ROOT / "glyphs.json"
MEDIA_ROOT = APP_ROOT / "media"
STYLES_ROOT = APP_ROOT / "styles"


def load_json(path: Path, fallback):
    if not path.exists():
        return fallback
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


class VideoBackgroundWidget(QtWidgets.QWidget):
    def __init__(self, backgrounds, parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setAutoFillBackground(False)

        self.backgrounds = backgrounds
        self.current_index = 0
        self.capture = None
        self.frame_timer = QtCore.QTimer(self)
        self.frame_timer.timeout.connect(self._update_frame)
        self.frame_timer.setInterval(16)

        self.display_label = QtWidgets.QLabel(self)
        self.display_label.setScaledContents(True)

        self.fade_label = QtWidgets.QLabel(self)
        self.fade_label.setScaledContents(True)
        self.fade_label.hide()

        self.fade_effect = QtWidgets.QGraphicsOpacityEffect(self.fade_label)
        self.fade_label.setGraphicsEffect(self.fade_effect)

        self.layout = QtWidgets.QStackedLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        self.layout.setStackingMode(QtWidgets.QStackedLayout.StackAll)
        self.layout.addWidget(self.display_label)
        self.layout.addWidget(self.fade_label)

        self.set_background(self.current_index, initial=True)

    def sizeHint(self):
        return QtCore.QSize(1280, 720)

    def _close_capture(self):
        if self.capture is not None:
            try:
                self.capture.release()
            except Exception:
                pass
            self.capture = None
            self.frame_timer.stop()

    def _is_video(self, path: Path):
        return path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv", ".webm"}

    def _load_pixmap(self, path: Path):
        pixmap = QtGui.QPixmap(str(path))
        if pixmap.isNull():
            return None
        return pixmap

    def set_background(self, index: int, initial: bool = False):
        if not self.backgrounds:
            return
        index = index % len(self.backgrounds)
        path = APP_ROOT / self.backgrounds[index]
        if not path.exists():
            # fallback to any available image
            alt_image = next((p for p in MEDIA_ROOT.glob("*.*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"}), None)
            if alt_image:
                path = alt_image
            else:
                return

        self.current_index = index
        self._close_capture()

        if self._is_video(path) and cv2 is not None:
            capture = cv2.VideoCapture(str(path))
            if capture is not None and capture.isOpened():
                self.capture = capture
                ok, frame = capture.read()
                if ok:
                    pixmap = self._frame_to_pixmap(frame)
                    self._apply_pixmap(pixmap, initial)
                self.frame_timer.start()
                return

        pixmap = self._load_pixmap(path)
        if pixmap is None:
            # fallback color fill
            image = QtGui.QImage(1280, 720, QtGui.QImage.Format_RGB32)
            image.fill(QtGui.QColor("#050505"))
            pixmap = QtGui.QPixmap.fromImage(image)
        self._apply_pixmap(pixmap, initial)

    def _apply_pixmap(self, pixmap: QtGui.QPixmap, initial: bool):
        if initial:
            self.display_label.setPixmap(pixmap)
            return

        self.fade_label.setPixmap(pixmap)
        self.fade_label.show()
        self.fade_effect.setOpacity(0.0)

        animation = QtCore.QPropertyAnimation(self.fade_effect, b"opacity", self)
        animation.setDuration(600)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QtCore.QEasingCurve.InOutQuad)

        def on_finished():
            self.display_label.setPixmap(pixmap)
            self.fade_label.hide()

        animation.finished.connect(on_finished)
        animation.start(QtCore.QAbstractAnimation.DeleteWhenStopped)

    def _frame_to_pixmap(self, frame):
        if frame is None:
            return None
        height, width, channels = frame.shape
        image = QtGui.QImage(frame.data, width, height, channels * width, QtGui.QImage.Format_BGR888)
        return QtGui.QPixmap.fromImage(image)

    def _update_frame(self):
        if self.capture is None:
            self.frame_timer.stop()
            return
        ok, frame = self.capture.read()
        if not ok:
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.capture.read()
            if not ok:
                self._close_capture()
                return
        pixmap = self._frame_to_pixmap(frame)
        if pixmap is not None:
            self.display_label.setPixmap(pixmap)

    def next_background(self):
        next_index = (self.current_index + 1) % len(self.backgrounds)
        self.set_background(next_index)


class NoiseOverlayWidget(QtWidgets.QWidget):
    def __init__(self, scanline_alpha: float, grain_alpha: float, parent=None):
        super().__init__(parent)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(QtCore.Qt.WA_NoSystemBackground, True)
        self.setObjectName("overlay")
        self.scanline_alpha = scanline_alpha
        self.grain_alpha = grain_alpha
        self._noise_image = None
        self._noise_timer = QtCore.QTimer(self)
        self._noise_timer.timeout.connect(self._refresh_noise)
        self._noise_timer.start(90)

    def _refresh_noise(self):
        size = self.size()
        if size.isEmpty():
            return
        lines = QtGui.QImage(size, QtGui.QImage.Format_ARGB32)
        lines.fill(QtCore.Qt.transparent)
        painter = QtGui.QPainter(lines)
        alpha = int(255 * max(0.02, min(0.5, self.scanline_alpha)))
        for y in range(0, size.height(), 4):
            color = QtGui.QColor(255, 255, 255, alpha)
            painter.fillRect(0, y, size.width(), 1, color)
        accent_alpha = int(255 * max(0.01, min(0.4, self.scanline_alpha * 0.6)))
        accent_color = QtGui.QColor(246, 200, 76, accent_alpha)
        for x in range(0, size.width(), 160):
            painter.fillRect(x, 0, 1, size.height(), accent_color)
        painter.end()

        noise_size = QtCore.QSize(max(1, size.width() // 2), max(1, size.height() // 2))
        noise_small = QtGui.QImage(noise_size, QtGui.QImage.Format_ARGB32)
        noise_small.fill(QtCore.Qt.transparent)
        bytes_per_line = noise_small.bytesPerLine()
        total = bytes_per_line * noise_small.height()
        buffer = bytearray(total)
        alpha_noise = int(255 * max(0.05, min(0.35, self.grain_alpha + 0.1)))
        for y in range(noise_small.height()):
            for x in range(noise_small.width()):
                idx = y * bytes_per_line + x * 4
                value = random.randint(0, 70)
                buffer[idx] = value
                buffer[idx + 1] = value
                buffer[idx + 2] = value
                buffer[idx + 3] = alpha_noise
        noise_bits = noise_small.bits()
        noise_bits.setsize(total)
        noise_bits[:] = bytes(buffer)
        noise = noise_small.scaled(size, QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.FastTransformation)

        self._noise_image = (lines, noise)
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_noise()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        rect = self.rect()

        painter.setOpacity(1.0)
        painter.setPen(QtGui.QPen(QtGui.QColor(120, 80, 20, 60), 1))
        painter.drawLine(rect.center().x(), rect.top(), rect.center().x(), rect.bottom())
        painter.drawLine(rect.left(), rect.center().y(), rect.right(), rect.center().y())

        if self._noise_image:
            lines_image, grain_image = self._noise_image
            painter.setOpacity(1.0)
            painter.drawImage(0, 0, lines_image)
            painter.setOpacity(self.grain_alpha)
            painter.drawImage(0, 0, grain_image)

        painter.end()


class GlyphThread(QtCore.QThread):
    text_ready = QtCore.Signal(str)

    def __init__(self, glyphs, rate_ms, parent=None):
        super().__init__(parent)
        self._glyphs = glyphs
        self._rate_ms = max(1, int(rate_ms))
        self._running = True
        self._paused = False
        self._mutex = QtCore.QMutex()

    def run(self):
        while self._running:
            self._mutex.lock()
            paused = self._paused
            self._mutex.unlock()
            if paused:
                self.msleep(20)
                continue
            glyph = random.choice(self._glyphs)
            self.text_ready.emit(glyph)
            self.msleep(self._rate_ms)

    def stop(self):
        self._running = False
        self.wait(200)

    def pause(self):
        self._mutex.lock()
        self._paused = True
        self._mutex.unlock()

    def resume(self):
        self._mutex.lock()
        self._paused = False
        self._mutex.unlock()


class GlyphButton(QtWidgets.QPushButton):
    def __init__(self, entry, glyph_rate, reveal_rate, parent=None):
        super().__init__(random.choice(entry["glyphs"]), parent)
        self.entry = entry
        self.real_text = entry["real"]
        self.reveal_rate = max(1, int(reveal_rate))
        self.setCursor(QtCore.Qt.PointingHandCursor)

        self._revealing = False
        self._showing_real = False

        self.worker = GlyphThread(entry["glyphs"], glyph_rate, self)
        self.worker.text_ready.connect(self._apply_glyph)
        self.worker.start()

        self.reveal_timer = QtCore.QTimer(self)
        self.reveal_timer.timeout.connect(self._reveal_step)

        self.revert_timer = QtCore.QTimer(self)
        self.revert_timer.setSingleShot(True)
        self.revert_timer.timeout.connect(self._resume_glyphs)

        self._reveal_index = 0

    def _apply_glyph(self, glyph: str):
        if self._revealing or self._showing_real:
            return
        self.setText(glyph)

    def _reveal_step(self):
        if self._reveal_index >= len(self.real_text):
            self.reveal_timer.stop()
            self._revealing = False
            self._showing_real = True
            self.setText(self.real_text)
            return
        self._reveal_index += 1
        self.setText(self.real_text[: self._reveal_index])

    def _resume_glyphs(self):
        self._showing_real = False
        self._revealing = False
        self.worker.resume()

    def enterEvent(self, event):
        super().enterEvent(event)
        self.revert_timer.stop()
        self.worker.pause()
        self._revealing = True
        self._reveal_index = 0
        self.reveal_timer.start(self.reveal_rate)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.reveal_timer.stop()
        self.revert_timer.start(500)

    def stop(self):
        self.worker.stop()


class TitleLabel(QtWidgets.QLabel):
    clicked = QtCore.Signal()

    def __init__(self, glitch_interval_ms: int, glitch_duration_ms: int, parent=None):
        super().__init__(parent)
        self.setObjectName("titleLabel")
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setTextInteractionFlags(QtCore.Qt.NoTextInteraction)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self._phase = 0.0
        self.glitch_duration = glitch_duration_ms

        self.drop_shadow = QtWidgets.QGraphicsDropShadowEffect(self)
        self.drop_shadow.setColor(QtGui.QColor(255, 210, 120, 200))
        self.drop_shadow.setOffset(0, 0)
        self.drop_shadow.setBlurRadius(45)
        self.setGraphicsEffect(self.drop_shadow)

        self.glitch_timer = QtCore.QTimer(self)
        self.glitch_timer.setInterval(max(500, glitch_interval_ms))
        self.glitch_timer.timeout.connect(self._trigger_glitch)
        self.glitch_timer.start()

        self.reset_timer = QtCore.QTimer(self)
        self.reset_timer.setSingleShot(True)
        self.reset_timer.timeout.connect(self._reset_glitch)

        self.glow_timer = QtCore.QTimer(self)
        self.glow_timer.setInterval(90)
        self.glow_timer.timeout.connect(self._update_glow)
        self.glow_timer.start()

        self._update_glow()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def _update_glow(self):
        self._phase = (self._phase + 0.18) % (2 * math.pi)
        pulse = 0.5 + 0.5 * math.sin(self._phase)
        halo = int(120 + 80 * pulse)
        span = (
            "<span style=\"color:#f0f0f0;\">THE DARK</span> "
            f"<span style=\"color:#f6c84c;text-shadow:0 0 {12 + int(12 * pulse)}px rgba(246,200,76,0.9);\">TRIAD</span>"
        )
        self.setText(span)
        self.drop_shadow.setBlurRadius(35 + halo * 0.2)

    def _trigger_glitch(self):
        jitter_x = random.randint(-6, 6)
        jitter_y = random.randint(-4, 4)
        color_shift = QtGui.QColor(255, 80, 40, 120)
        self.drop_shadow.setColor(color_shift)
        self.drop_shadow.setOffset(jitter_x, jitter_y)
        self.reset_timer.start(self.glitch_duration)

    def _reset_glitch(self):
        self.drop_shadow.setColor(QtGui.QColor(255, 210, 120, 200))
        self.drop_shadow.setOffset(0, 0)


class SubtitleLabel(QtWidgets.QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("subtitleLabel")
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setText("THE GATE TO EVERYTHING DIVINE INTELLECTUAL")


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, config, glyphs):
        super().__init__()
        self.setWindowTitle("THE DARK TRIAD")
        self.resize(1280, 720)
        self.setMinimumSize(960, 540)

        self.config = config
        self.glyphs = glyphs

        self.background_widget = VideoBackgroundWidget(config.get("backgrounds", []), self)
        start_index = config.get("current_bg", 0)
        self.background_widget.set_background(start_index, initial=True)

        central = QtWidgets.QWidget(self)
        self.setCentralWidget(central)

        stack = QtWidgets.QStackedLayout(central)
        stack.setStackingMode(QtWidgets.QStackedLayout.StackAll)
        stack.setContentsMargins(0, 0, 0, 0)
        stack.addWidget(self.background_widget)

        overlay = QtWidgets.QWidget(self)
        overlay.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents, False)
        overlay_layout = QtWidgets.QVBoxLayout(overlay)
        overlay_layout.setContentsMargins(80, 60, 80, 60)
        overlay_layout.setSpacing(24)
        overlay_layout.addStretch()

        logo_label = QtWidgets.QLabel()
        logo_label.setObjectName("logoLabel")
        logo_label.setAlignment(QtCore.Qt.AlignCenter)

        logo_setting = Path(config.get("logo_path", "media/logo-triangle.png"))
        logo_path = logo_setting if logo_setting.is_absolute() else APP_ROOT / logo_setting
        image_suffixes = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".svg"}
        logo_pixmap = QtGui.QPixmap()
        if logo_path.exists() and logo_path.suffix.lower() in image_suffixes:
            logo_pixmap = QtGui.QPixmap(str(logo_path))

        if not logo_pixmap.isNull():
            logo_label.setPixmap(
                logo_pixmap.scaled(220, 220, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
            )
        else:
            placeholder_path = MEDIA_ROOT / "logo-triangle.txt"
            if placeholder_path.exists():
                try:
                    logo_label.setText(placeholder_path.read_text(encoding="utf-8").strip())
                except Exception:
                    logo_label.setText("ADD TRIANGLE LOGO")
            else:
                logo_label.setText("ADD TRIANGLE LOGO")
            logo_label.setWordWrap(True)
        overlay_layout.addWidget(logo_label, alignment=QtCore.Qt.AlignHCenter)

        self.title_label = TitleLabel(config.get("glitch_interval_ms", 2000), config.get("glitch_duration_ms", 180))
        self.title_label.clicked.connect(self._cycle_background)
        overlay_layout.addWidget(self.title_label, alignment=QtCore.Qt.AlignHCenter)

        subtitle = SubtitleLabel()
        overlay_layout.addWidget(subtitle, alignment=QtCore.Qt.AlignHCenter)
        overlay_layout.addSpacing(24)

        self.button_container = QtWidgets.QWidget()
        button_layout = QtWidgets.QHBoxLayout(self.button_container)
        button_layout.setSpacing(18)
        button_layout.setContentsMargins(0, 0, 0, 0)
        button_layout.addStretch()

        glyph_rate = config.get("glyph_rate_ms", 90)
        reveal_rate = config.get("reveal_rate_ms", 20)

        self.glyph_buttons = []
        for entry in glyphs:
            button = GlyphButton(entry, glyph_rate, reveal_rate)
            button_layout.addWidget(button)
            self.glyph_buttons.append(button)
        button_layout.addStretch()

        overlay_layout.addWidget(self.button_container)
        overlay_layout.addStretch()

        stack.addWidget(overlay)

        self.overlay_effect = NoiseOverlayWidget(config.get("scanline_alpha", 0.08), config.get("grain_alpha", 0.04))
        self.overlay_effect.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        stack.addWidget(self.overlay_effect)

        self.statusBar().hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.overlay_effect.resize(event.size())

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_F11:
            if self.isFullScreen():
                self.showNormal()
            else:
                self.showFullScreen()
        else:
            super().keyPressEvent(event)

    def _cycle_background(self):
        self.background_widget.next_background()

    def closeEvent(self, event):
        for button in self.glyph_buttons:
            button.stop()
        super().closeEvent(event)


def apply_stylesheet(app: QtWidgets.QApplication):
    qss_path = STYLES_ROOT / "theme_dark.qss"
    if qss_path.exists():
        with qss_path.open("r", encoding="utf-8") as style_file:
            app.setStyleSheet(style_file.read())


def main():
    config = load_json(
        CONFIG_PATH,
        {
            "glyph_rate_ms": 70,
            "reveal_rate_ms": 15,
            "backgrounds": [],
            "scanline_alpha": 0.08,
            "grain_alpha": 0.05,
            "glitch_interval_ms": 2000,
            "glitch_duration_ms": 160,
            "logo_path": "media/logo-triangle.png",
        },
    )
    glyphs = load_json(GLYPH_PATH, [])

    app = QtWidgets.QApplication(sys.argv)
    apply_stylesheet(app)

    window = MainWindow(config, glyphs)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
