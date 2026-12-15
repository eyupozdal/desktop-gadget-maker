#!/usr/bin/env python3
"""Masaüstü Gadget Oluşturucu: görsel, metin, ses, saat, takvim ve GIF gadget'ları (PySide6).

Tüm gadget'lar tek bir süreçte çalışır (düşük bellek) ve görev çubuğunda görünmez.
Uygulama kapatılınca gadget'lar bildirim alanındaki (tepsi) simgeyle çalışmaya devam eder.
"""
import calendar as pycal
import copy
import json
import math
import os
import random
import shutil
import sys
import time
import traceback
import uuid
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontDatabase, QFontMetricsF, QGuiApplication, QIcon,
    QLinearGradient, QMovie, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog, QFileDialog,
    QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMenu,
    QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSpinBox,
    QStackedWidget, QSystemTrayIcon, QToolButton, QVBoxLayout, QWidget,
)

# ---------------------------------------------------------------- Yollar ve sabitler
if sys.platform == "win32":
    DATA_DIR = Path(os.environ.get("APPDATA", Path.home())) / "DesktopGadgetMaker"
else:
    DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "desktop-gadget-maker"
GADGETS_DIR = DATA_DIR / "gadgets"
IMG_DIR = DATA_DIR / "images"
FONT_DIR = DATA_DIR / "fonts"

SERVER_NAME = "DesktopGadgetMaker-7e0a2c4b"      # tek kopya çalışması için
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "DesktopGadgetMaker"
RUNTIME_KEYS = ("pos", "active", "volume")       # çalışırken değişen, editörün ezmemesi gereken alanlar
NO_DRAW_KEYS = {"pos", "active", "volume", "updated", "name", "autoplay", "layer", "todos"}


def resource_path(rel):
    """Paketlenmiş (.exe) ya da kaynak koddan çalışırken dosya yolunu bulur."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base / rel)


# ---------------------------------------------------------------- Tema
GOLD = "#c9a45c"
GOLD_HOVER = "#d9b470"
BG = "#0e1014"
PANEL = "#15181e"
PANEL_2 = "#1b1f27"
BORDER = "#2a2e36"
TEXT = "#ececec"
MUTED = "#8a8f99"
DANGER = "#e05a4f"

MATERIALS = [
    ("Altın Sarısı", "#d4a84b"),
    ("Gümüş", "#c4c9d2"),
    ("Bronz", "#a86b3c"),
    ("Mat Siyah", "#1c1c20"),
    ("Ahşap", "wood"),
    ("Kırmızı", "#d63b3b"),
    ("Mavi", "#2f6fd6"),
    ("Yeşil", "#2fa35a"),
    ("Mor", "#60519b"),
    ("Lacivert", "#1e202c"),
    ("Antrasit", "#31323e"),
    ("Açık Gri", "#bfc0d1"),
]
FINISHES = [("metal", "Metal"), ("mat", "Mat"), ("solid", "Düz"), ("neon", "Neon"), ("glass", "Buğlu")]

KINDS = [("image", "Görsel"), ("text", "Metin"), ("audio", "Ses"),
         ("clock", "Saat"), ("calendar", "Takvim"), ("todo", "Yapılacaklar"), ("gif", "GIF")]
KIND_LABEL = dict(KINDS)
BG_KINDS = {"text", "clock", "calendar", "audio", "todo"}          # arka planı (malzeme/düz renk) seçilebilenler
FONT_KINDS = {"text", "clock", "calendar", "todo"}
KIND_SIZE = {"image": (300, 300), "text": (340, 200), "audio": (340, 200),
             "clock": (320, 170), "calendar": (330, 320), "todo": (300, 380), "gif": (300, 300)}
DEFAULT_TEXT_SIZE = {"todo": 22}      # diğer türlerde varsayılan yazı boyutu 40

SHAPES = [("rect", "Dikdörtgen"), ("circle", "Daire"), ("heart", "Kalp"), ("star", "Yıldız")]
LAYERS = [("bottom", "Masaüstünde (pencerelerin arkasında)"), ("top", "Her zaman üstte")]

FONTS = [("pixel", "Piksel"), ("duz", "Düz"), ("basic", "Basic"), ("elyazisi", "El Yazısı")]
FONT_CANDIDATES = {
    "pixel": ["Press Start 2P", "Silkscreen", "Pixelify Sans", "VT323", "Consolas"],
    "duz": ["Segoe UI", "Noto Sans", "Arial"],
    "basic": ["Georgia", "Noto Serif", "Times New Roman"],
    "elyazisi": ["Segoe Script", "Ink Free", "Lucida Handwriting", "Caveat", "Kalam", "Comic Sans MS"],
}
FONT_FALLBACK = {"pixel": "Monospace", "duz": "Sans Serif", "basic": "Serif", "elyazisi": "Sans Serif", "custom": "Sans Serif"}

MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
DAYS_FULL_TR = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
DAYS_MON = ["Pt", "Sa", "Ça", "Pe", "Cu", "Ct", "Pz"]
DAYS_SUN = ["Pz", "Pt", "Sa", "Ça", "Pe", "Cu", "Ct"]

AUDIO_FILTER = "Ses dosyaları (*.mp3 *.ogg *.oga *.wav *.flac *.m4a *.aac *.opus)"
BTN_CSS = (
    "QPushButton { background: rgba(0,0,0,120); border: 1px solid rgba(255,255,255,70);"
    " border-radius: 8px; color: #ffffff; padding: 4px 10px; }"
    f"QPushButton:hover {{ border-color: {GOLD}; color: {GOLD}; }}"
)

ALIGN_C = Qt.AlignmentFlag.AlignCenter.value
WRAP = Qt.TextFlag.TextWordWrap.value
ALIGN_VL = Qt.AlignmentFlag.AlignVCenter.value | Qt.AlignmentFlag.AlignLeft.value
ALIGN_VR = Qt.AlignmentFlag.AlignVCenter.value | Qt.AlignmentFlag.AlignRight.value
FAMILIES = set()


def rgba(hex_, a):
    h = hex_.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def luminance(color):
    c = QColor(color)
    return 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()


def text_on(bg):
    return "#111111" if luminance(bg) > 150 else "#ffffff"


STYLE = f"""
QMainWindow, QWidget#root {{ background: {BG}; }}
QWidget {{ color: {TEXT}; font-size: 14px; }}
QScrollArea {{ background: transparent; border: none; }}
QWidget#qt_scrollarea_viewport {{ background: transparent; }}
QMessageBox {{ background: {PANEL}; }}
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px; }}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {GOLD}; }}
QPushButton {{ background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px;
              padding: 7px 14px; color: {TEXT}; }}
QPushButton:hover {{ border-color: {GOLD}; color: {GOLD}; }}
QPushButton:checked {{ background: {GOLD}; color: #14110a; border-color: {GOLD}; }}
QPushButton#primary {{ background: {GOLD}; color: #14110a; border: none; font-weight: bold; }}
QPushButton#primary:hover {{ background: {GOLD_HOVER}; color: #14110a; }}
QPushButton#danger {{ color: {DANGER}; border-color: {rgba(DANGER, 0.5)}; background: transparent; }}
QPushButton#danger:hover {{ background: {rgba(DANGER, 0.12)}; }}
QPushButton#fab {{ background: {GOLD}; color: #14110a; border: none; border-radius: 28px;
                  font-size: 26px; font-weight: bold; padding: 0;
                  min-width: 56px; max-width: 56px; min-height: 56px; max-height: 56px; }}
QPushButton#fab:hover {{ background: {GOLD_HOVER}; color: #14110a; }}
QFrame#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#muted {{ color: {MUTED}; }}
QSlider::groove:horizontal {{ background: {BORDER}; height: 4px; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {GOLD}; width: 14px; margin: -6px 0; border-radius: 7px; }}
QMenu {{ background: {PANEL_2}; border: 1px solid {BORDER}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; }}
QMenu::item:selected {{ background: {rgba(GOLD, 0.2)}; color: {GOLD}; }}
"""


# ---------------------------------------------------------------- Windows yardımcıları
def win_apply_toolwindow(w):
    """Pencereyi görev çubuğundan ve Alt+Tab'dan gizler, tıklayınca odak çalmasını engeller."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        hwnd = wintypes.HWND(int(w.winId()))
        style = u.GetWindowLongPtrW(hwnd, -20)                      # GWL_EXSTYLE
        style = (style | 0x00000080 | 0x08000000) & ~0x00040000     # TOOLWINDOW | NOACTIVATE, APPWINDOW kapalı
        u.SetWindowLongPtrW(hwnd, -20, style)
    except Exception:
        traceback.print_exc()


def win_zorder(w, top):
    """Pencereyi en öne ya da en arkaya (masaüstü katmanına) gönderir; odağı almaz."""
    if sys.platform != "win32":
        if top:
            w.raise_()
        else:
            w.lower()
        return
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        hwnd = wintypes.HWND(int(w.winId()))
        after = wintypes.HWND(0) if top else wintypes.HWND(1)       # HWND_TOP / HWND_BOTTOM
        u.SetWindowPos(hwnd, after, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # NOSIZE | NOMOVE | NOACTIVATE
    except Exception:
        traceback.print_exc()


def autostart_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    return f'"{sys.executable}" "{os.path.abspath(sys.argv[0])}" --background'


def autostart_enabled():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
        return True
    except OSError:
        return False


def set_autostart(enabled):
    if sys.platform != "win32":
        return
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, RUN_VALUE)
                except FileNotFoundError:
                    pass
    except OSError:
        traceback.print_exc()


# ---------------------------------------------------------------- Font
def font_status(g):
    """(aile, bulundu_mu). Bulunamazsa yedek font kullanılır."""
    key = g.get("font", "duz")
    if key == "custom":
        fam = g.get("font_family", "")
        if fam and fam in FAMILIES:
            return fam, True
        return FONT_FALLBACK["custom"], False
    for name in FONT_CANDIDATES.get(key, []):
        if name in FAMILIES:
            return name, True
    return FONT_FALLBACK.get(key, "Sans Serif"), False


def import_font(path):
    """Cihazdan seçilen font dosyasını uygulama klasörüne kopyalar ve yükler. Aile adını döndürür."""
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    src = Path(path)
    dst = FONT_DIR / src.name
    if src.resolve() != dst.resolve():
        shutil.copy(src, dst)
    fid = QFontDatabase.addApplicationFont(str(dst))
    if fid < 0:
        return None
    fams = QFontDatabase.applicationFontFamilies(fid)
    if not fams:
        return None
    FAMILIES.update(fams)
    return fams[0]


def make_font(g, px):
    fam, _ = font_status(g)
    f = QFont(fam)
    f.setPixelSize(max(6, int(px)))
    if g.get("font") == "pixel":
        f.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
        f.setBold(True)
    return f


@lru_cache(maxsize=3)
def load_pix(path):
    """Görseli yükler; çok büyükse bellek için küçültür. Son 3 görsel önbellekte kalır."""
    if not path:
        return None
    pm = QPixmap(path)
    if pm.isNull():
        return None
    if max(pm.width(), pm.height()) > 1600:
        pm = pm.scaled(1600, 1600, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    return pm


# ---------------------------------------------------------------- Şekil
def shape_path(shape, rect, radius):
    path = QPainterPath()
    if shape == "circle":
        path.addEllipse(rect)
    elif shape == "heart":
        sx = rect.width() / 100.0
        sy = rect.height() / 88.0

        def P(x, y):
            return rect.left() + x * sx, rect.top() + y * sy

        path.moveTo(*P(50, 88))
        path.cubicTo(*P(20, 65), *P(0, 45), *P(0, 25))
        path.cubicTo(*P(0, 10), *P(12, 0), *P(25, 0))
        path.cubicTo(*P(36, 0), *P(45, 7), *P(50, 17))
        path.cubicTo(*P(55, 7), *P(64, 0), *P(75, 0))
        path.cubicTo(*P(88, 0), *P(100, 10), *P(100, 25))
        path.cubicTo(*P(100, 45), *P(80, 65), *P(50, 88))
        path.closeSubpath()
    elif shape == "star":
        cx, cy = rect.center().x(), rect.center().y()
        r_out = min(rect.width(), rect.height()) / 2.0
        r_in = r_out * 0.48
        for i in range(10):
            ang = math.radians(-90 + i * 36)
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(ang)
            y = cy + r * math.sin(ang)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()
    else:
        path.addRoundedRect(rect, radius, radius)
    return path


def shape_geometry(g, rect, scale):
    fw = g["frame"]["width"] * scale
    radius = g.get("radius", 18) * scale
    shape = g.get("shape", "rect")
    outer = shape_path(shape, rect, radius)
    inner = rect.adjusted(fw, fw, -fw, -fw)
    ipath = shape_path(shape, inner, max(radius - fw, 2))
    return outer, inner, ipath


# ---------------------------------------------------------------- Malzeme çizimi
def fill_material(p, rect, color, finish):
    p.save()
    p.setPen(Qt.NoPen)
    if color == "wood":
        gr = QLinearGradient(rect.left(), 0, rect.right(), 0)
        gr.setColorAt(0.0, QColor("#6b4423"))
        gr.setColorAt(0.5, QColor("#8f5f32"))
        gr.setColorAt(1.0, QColor("#6b4423"))
        p.fillRect(rect, QBrush(gr))
        rnd = random.Random(11)
        p.setPen(QPen(QColor(40, 20, 8, 80), 1))
        y = rect.top() + 2
        while y < rect.bottom():
            path = QPainterPath()
            path.moveTo(rect.left(), y)
            phase = rnd.uniform(0, 6)
            x = rect.left()
            while x < rect.right():
                x += 6
                path.lineTo(x, y + math.sin(x / 37.0 + phase) * 1.5)
            p.drawPath(path)
            y += rnd.uniform(3, 6)
    elif finish == "solid":
        p.fillRect(rect, QBrush(QColor(color)))
    elif finish == "mat":
        base = QColor(color)
        p.fillRect(rect, QBrush(base))
        rnd = random.Random(5)
        count = int(min(1200, rect.width() * rect.height() / 250))
        for _ in range(count):
            x = rect.left() + rnd.random() * rect.width()
            y = rect.top() + rnd.random() * rect.height()
            c = QColor(base.lighter(118) if rnd.random() < 0.5 else base.darker(118))
            c.setAlpha(55)
            p.setBrush(c)
            p.drawRect(QRectF(x, y, 1.6, 1.6))
    elif finish == "glass":
        base = QColor(color)
        base.setAlpha(120)
        p.fillRect(rect, QBrush(base))
        gr = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gr.setColorAt(0.0, QColor(255, 255, 255, 110))
        gr.setColorAt(0.5, QColor(255, 255, 255, 25))
        gr.setColorAt(1.0, QColor(255, 255, 255, 80))
        p.fillRect(rect, QBrush(gr))
        rnd = random.Random(9)
        count = int(min(900, rect.width() * rect.height() / 300))
        p.setBrush(QColor(255, 255, 255, 30))
        for _ in range(count):
            x = rect.left() + rnd.random() * rect.width()
            y = rect.top() + rnd.random() * rect.height()
            p.drawRect(QRectF(x, y, 1.4, 1.4))
    elif finish == "neon":
        p.fillRect(rect, QBrush(QColor("#0a0b0f")))
        base = QColor(color)
        for width, alpha in ((16, 22), (10, 40), (5, 90), (2, 255)):
            c = QColor(base)
            c.setAlpha(alpha)
            p.setPen(QPen(c, width))
            p.setBrush(Qt.NoBrush)
            h = width / 2.0
            p.drawRect(rect.adjusted(h, h, -h, -h))
        p.setPen(Qt.NoPen)
    else:  # metal
        base = QColor(color)
        gr = QLinearGradient(rect.left(), rect.top(), rect.right(), rect.bottom())
        gr.setColorAt(0.0, base.lighter(160))
        gr.setColorAt(0.3, base)
        gr.setColorAt(0.5, base.lighter(130))
        gr.setColorAt(0.7, base.darker(125))
        gr.setColorAt(1.0, base.lighter(115))
        p.fillRect(rect, QBrush(gr))
    p.restore()


def swatch_icon(color, finish, size=40):
    pm = QPixmap(size, size)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    r = QRectF(0, 0, size, size)
    clip = QPainterPath()
    clip.addRoundedRect(r, 9, 9)
    p.setClipPath(clip)
    fill_material(p, r, color, finish)
    p.end()
    return QIcon(pm)


# ---------------------------------------------------------------- İçerik çizimi
def draw_pixmap_fit(p, pm, rect, fit):
    if pm is None or pm.isNull():
        return
    pw, ph = float(pm.width()), float(pm.height())
    if pw <= 0 or ph <= 0:
        return
    s = max(rect.width() / pw, rect.height() / ph) if fit == "cover" else min(rect.width() / pw, rect.height() / ph)
    w, h = pw * s, ph * s
    target = QRectF(rect.x() + (rect.width() - w) / 2, rect.y() + (rect.height() - h) / 2, w, h)
    p.drawPixmap(target, pm, QRectF(0, 0, pw, ph))


def draw_text(p, rect, g, scale, text, color, glow=False):
    p.setFont(make_font(g, g.get("text_size", 40) * scale))
    pad = 12 * scale
    area = rect.adjusted(pad, pad, -pad, -pad)
    flags = ALIGN_C | WRAP
    if glow:
        gc = QColor(color)
        gc.setAlpha(70)
        p.setPen(gc)
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-3, -3), (3, 3), (-3, 3), (3, -3)):
            p.drawText(area.translated(dx * scale, dy * scale), flags, text)
    p.setPen(QColor(color))
    p.drawText(area, flags, text)


def draw_fit_text(p, rect, text, g, color, ratio=0.8, bold=False):
    """Yazıyı verilen alana sığacak büyüklükte, ortalı çizer."""
    f = make_font(g, rect.height() * ratio)
    if bold:
        f.setBold(True)
    w = QFontMetricsF(f).horizontalAdvance(text)
    if w > rect.width() > 0:
        f.setPixelSize(max(6, int(f.pixelSize() * rect.width() / w)))
    p.setFont(f)
    p.setPen(color)
    p.drawText(rect, ALIGN_C, text)


def draw_clock(p, inner, g, scale, now):
    col = QColor(g.get("text_color", "#f2f2f2"))
    pad = 10 * scale
    area = inner.adjusted(pad, pad, -pad, -pad)
    show_date = g.get("clock_date", True)
    date_str = f"{now.day} {MONTHS_TR[now.month - 1]} {now.year}, {DAYS_FULL_TR[now.weekday()]}"
    secs = g.get("clock_seconds", False)

    if g.get("clock_style", "digital") == "analog":
        c = area.center()
        r = min(area.width(), area.height()) / 2.0 * 0.95
        faint = QColor(col)
        faint.setAlpha(150)
        p.save()
        p.translate(c)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(faint, max(1.5, 2 * scale)))
        p.drawEllipse(QPointF(0, 0), r, r)
        for i in range(60):
            major = i % 5 == 0
            a = math.radians(i * 6)
            r1 = r * (0.84 if major else 0.92)
            r2 = r * 0.97
            p.setPen(QPen(col if major else faint, (2.6 if major else 1.1) * scale))
            p.drawLine(QPointF(r1 * math.sin(a), -r1 * math.cos(a)), QPointF(r2 * math.sin(a), -r2 * math.cos(a)))
        if show_date:
            small = QColor(col)
            small.setAlpha(210)
            draw_fit_text(p, QRectF(-r * 0.6, r * 0.28, r * 1.2, r * 0.22),
                          f"{now.day} {MONTHS_TR[now.month - 1][:3]}", g, small, 0.8)

        def hand(deg, length, width, color):
            p.save()
            p.rotate(deg)
            p.setPen(QPen(color, width * scale, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(0, r * 0.1), QPointF(0, -r * length))
            p.restore()

        hand((now.hour % 12 + now.minute / 60.0) * 30, 0.5, 5.0, col)
        hand((now.minute + now.second / 60.0) * 6, 0.76, 3.4, col)
        if secs:
            hand(now.second * 6, 0.86, 1.6, QColor("#e05a4f"))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(0, 0), 4.5 * scale, 4.5 * scale)
        p.restore()
        return

    if g.get("clock_24h", True):
        ts = now.strftime("%H:%M:%S" if secs else "%H:%M")
    else:
        ts = now.strftime("%I:%M:%S" if secs else "%I:%M").lstrip("0") + (" ÖÖ" if now.hour < 12 else " ÖS")
    if show_date:
        t_rect = QRectF(area.x(), area.y(), area.width(), area.height() * 0.66)
        d_rect = QRectF(area.x(), area.y() + area.height() * 0.68, area.width(), area.height() * 0.30)
        draw_fit_text(p, t_rect, ts, g, col, 0.85)
        dc = QColor(col)
        dc.setAlpha(210)
        draw_fit_text(p, d_rect, date_str, g, dc, 0.6)
    else:
        draw_fit_text(p, area, ts, g, col, 0.7)


def draw_calendar(p, inner, g, scale, now):
    col = QColor(g.get("text_color", "#f2f2f2"))
    accent = QColor(g.get("cal_accent", GOLD))
    monday = g.get("cal_monday", True)
    weeks = pycal.Calendar(firstweekday=0 if monday else 6).monthdayscalendar(now.year, now.month)
    heads = DAYS_MON if monday else DAYS_SUN
    pad = 10 * scale
    area = inner.adjusted(pad, pad, -pad, -pad)
    units = 1.5 + 1.0 + len(weeks)
    unit = area.height() / units
    col_w = area.width() / 7.0

    # Başlık: ay ve yıl
    title_rect = QRectF(area.x(), area.y(), area.width(), unit * 1.5)
    draw_fit_text(p, title_rect, f"{MONTHS_TR[now.month - 1]} {now.year}", g, col, 0.62, bold=True)

    # Gün adları
    faint = QColor(col)
    faint.setAlpha(150)
    y = area.y() + unit * 1.5
    for i, h in enumerate(heads):
        draw_fit_text(p, QRectF(area.x() + i * col_w, y, col_w, unit), h, g, faint, 0.55)

    # Günler
    y += unit
    for r, week in enumerate(weeks):
        for i, day in enumerate(week):
            if day == 0:
                continue
            cell = QRectF(area.x() + i * col_w, y + r * unit, col_w, unit)
            weekend = (i >= 5) if monday else (i == 0 or i == 6)
            if day == now.day:
                p.save()
                p.setPen(Qt.NoPen)
                p.setBrush(accent)
                side = min(cell.width(), cell.height()) * 0.92
                p.drawEllipse(QRectF(cell.center().x() - side / 2, cell.center().y() - side / 2, side, side))
                p.restore()
                draw_fit_text(p, cell, str(day), g, QColor(text_on(accent.name())), 0.55, bold=True)
            else:
                draw_fit_text(p, cell, str(day), g, faint if weekend else col, 0.55)


def parse_todos(text):
    """Editördeki metni görev listesine çevirir. Başında [x] ya da ✓ olan görev tamamlanmış sayılır."""
    out = []
    for line in text.splitlines():
        t = line.strip()
        if not t:
            continue
        done = False
        if t.startswith("✓"):
            done, t = True, t[1:].strip()
        elif t.lower().startswith("[x]"):
            done, t = True, t[3:].strip()
        if t:
            out.append({"text": t, "done": done})
    return out


def todos_to_text(todos):
    return "\n".join(("[x] " if t.get("done") else "") + str(t.get("text", "")) for t in todos)


def todo_metrics(inner, g, scale):
    """Yapılacaklar gadget'ının yerleşimi. Çizim ve fare tıklaması aynı değerleri kullanır."""
    pad = 12 * scale
    area = inner.adjusted(pad, pad, -pad, -pad)
    px = max(10, g.get("text_size", 22)) * scale
    row_h = px * 1.8
    head_h = row_h * 1.1
    head = QRectF(area.x(), area.y(), area.width(), head_h)
    side = head_h * 0.78
    plus = QRectF(head.right() - side, head.y() + (head_h - side) / 2, side, side)
    lst = QRectF(area.x(), head.bottom() + 4 * scale, area.width(),
                 max(0.0, area.bottom() - head.bottom() - 4 * scale))
    visible = max(1, int(lst.height() // row_h))
    return area, head, plus, lst, row_h, visible, px


def draw_todo(p, inner, g, scale, dyn):
    col = QColor(g.get("text_color", "#f2f2f2"))
    faint = QColor(col)
    faint.setAlpha(120)
    accent = QColor(g.get("cal_accent", GOLD))
    on_accent = QColor(text_on(accent.name()))
    todos = g.get("todos", [])
    area, head, plus, lst, row_h, visible, px = todo_metrics(inner, g, scale)

    # Başlık, tamamlanan sayısı ve + düğmesi
    tf = make_font(g, px * 1.1)
    tf.setBold(True)
    p.setFont(tf)
    p.setPen(col)
    title_rect = QRectF(head.x(), head.y(), max(10.0, head.width() - plus.width() - 70 * scale), head.height())
    title = QFontMetricsF(tf).elidedText(g.get("todo_title", "Yapılacaklar"), Qt.TextElideMode.ElideRight, title_rect.width())
    p.drawText(title_rect, ALIGN_VL, title)
    if todos:
        done_n = sum(1 for t in todos if t.get("done"))
        p.setFont(make_font(g, px * 0.85))
        p.setPen(faint)
        p.drawText(QRectF(plus.x() - 64 * scale, head.y(), 58 * scale, head.height()), ALIGN_VR, f"{done_n}/{len(todos)}")
    p.setPen(Qt.NoPen)
    p.setBrush(accent)
    p.drawEllipse(plus)
    p.setPen(QPen(on_accent, 2.2 * scale, Qt.SolidLine, Qt.RoundCap))
    c = plus.center()
    r = plus.width() * 0.22
    p.drawLine(QPointF(c.x() - r, c.y()), QPointF(c.x() + r, c.y()))
    p.drawLine(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
    sep = QColor(col)
    sep.setAlpha(50)
    p.setPen(QPen(sep, 1))
    p.drawLine(QPointF(head.x(), head.bottom() + scale), QPointF(head.right(), head.bottom() + scale))

    if not todos:
        p.setFont(make_font(g, px * 0.9))
        p.setPen(faint)
        p.drawText(lst, ALIGN_C | WRAP, "Henüz görev yok.\n+ ile ekle")
        return

    n = len(todos)
    offset = max(0, min(int(dyn.get("todo_offset", 0)), max(0, n - visible)))
    for i in range(offset, min(n, offset + visible)):
        t = todos[i]
        done = bool(t.get("done"))
        r_ = QRectF(lst.x(), lst.y() + (i - offset) * row_h, lst.width(), row_h)
        box = row_h * 0.5
        bx = QRectF(r_.x() + 2 * scale, r_.center().y() - box / 2, box, box)
        if done:
            p.setPen(Qt.NoPen)
            p.setBrush(accent)
        else:
            p.setPen(QPen(col, 1.8 * scale))
            p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(bx, 4 * scale, 4 * scale)
        if done:
            p.setPen(QPen(on_accent, 2.2 * scale, Qt.SolidLine, Qt.RoundCap))
            a = QPointF(bx.x() + box * 0.22, bx.y() + box * 0.54)
            b = QPointF(bx.x() + box * 0.43, bx.y() + box * 0.74)
            c2 = QPointF(bx.x() + box * 0.80, bx.y() + box * 0.28)
            p.drawLine(a, b)
            p.drawLine(b, c2)
        f = make_font(g, px)
        f.setStrikeOut(done)
        p.setFont(f)
        p.setPen(faint if done else col)
        text_rect = QRectF(bx.right() + 10 * scale, r_.y(), max(10.0, r_.right() - bx.right() - 12 * scale), r_.height())
        txt = QFontMetricsF(f).elidedText(str(t.get("text", "")), Qt.TextElideMode.ElideRight, text_rect.width())
        p.drawText(text_rect, ALIGN_VL, txt)

    # Kaydırılabilir: yukarıda / aşağıda başka görevler varsa küçük ok göster
    p.setFont(make_font(g, px * 0.8))
    p.setPen(faint)
    if offset > 0:
        p.drawText(QRectF(lst.right() - 20 * scale, lst.y() - 2 * scale, 20 * scale, row_h * 0.6), ALIGN_C, "▲")
    if offset + visible < n:
        p.drawText(QRectF(lst.right() - 20 * scale, lst.bottom() - row_h * 0.6, 20 * scale, row_h * 0.6), ALIGN_C, "▼")


# ---------------------------------------------------------------- Gadget çizimi (sabit + dinamik)
def paint_static(p, rect, g, scale):
    """Çerçeve ve sabit arka plan. Önbelleğe alınan kısım."""
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    outer, inner, ipath = shape_geometry(g, rect, scale)

    p.save()
    p.setClipPath(outer)
    fill_material(p, rect, g["frame"]["color"], g["frame"]["finish"])
    p.restore()

    if inner.width() > 2 and inner.height() > 2:
        p.save()
        p.setClipPath(ipath)
        kind = g["kind"]
        if kind in BG_KINDS:
            bg = g["bg"]
            if bg["mode"] == "solid":
                p.fillRect(inner, QColor(bg["solid"]))
            else:
                fill_material(p, inner, bg["color"], bg["finish"])
        else:
            p.fillRect(inner, QColor("#1a1c22"))
            if kind == "image":
                draw_pixmap_fit(p, load_pix(g.get("image", "")), inner, g.get("fit", "contain"))
        p.restore()

    p.setPen(QPen(QColor(0, 0, 0, 150), 1))
    p.setBrush(Qt.NoBrush)
    p.drawPath(outer)


def paint_dynamic(p, rect, g, scale, dyn):
    """Zamanla ya da içerikle değişen kısım: metin, saat, takvim, GIF karesi."""
    kind = g["kind"]
    if kind not in ("text", "clock", "calendar", "todo", "gif"):
        return
    outer, inner, ipath = shape_geometry(g, rect, scale)
    if inner.width() <= 2 or inner.height() <= 2:
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.setClipPath(ipath)
    now = dyn.get("now") or datetime.now()
    if kind == "text":
        bg = g["bg"]
        glow = (bg.get("mode") == "material" and bg.get("finish") == "neon") or g["frame"]["finish"] == "neon"
        draw_text(p, inner, g, scale, g.get("text", ""), g.get("text_color", "#f2f2f2"), glow)
    elif kind == "clock":
        draw_clock(p, inner, g, scale, now)
    elif kind == "calendar":
        draw_calendar(p, inner, g, scale, now)
    elif kind == "todo":
        draw_todo(p, inner, g, scale, dyn)
    elif kind == "gif":
        draw_pixmap_fit(p, dyn.get("frame"), inner, g.get("fit", "contain"))
    p.restore()


class Renderer:
    """Sabit kısmı bir kez çizip saklar, her yenilemede yalnızca dinamik kısmı çizer (düşük CPU)."""

    def __init__(self, g):
        self.cache = None
        self.ckey = None
        self.set_data(g)

    def set_data(self, g):
        self.g = g
        self.dkey = json.dumps({k: v for k, v in g.items() if k not in NO_DRAW_KEYS}, sort_keys=True)
        self.cache = None

    def paint(self, p, rect, scale, dpr, dyn):
        w, h = rect.width(), rect.height()
        key = (self.dkey, round(w, 1), round(h, 1), round(scale, 3), dpr)
        if self.cache is None or self.ckey != key:
            pm = QPixmap(max(1, int(w * dpr)), max(1, int(h * dpr)))
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            try:
                paint_static(q, QRectF(0, 0, w, h), self.g, scale)
            finally:
                q.end()
            self.cache = pm
            self.ckey = key
        p.drawPixmap(rect.topLeft(), self.cache)
        paint_dynamic(p, rect, self.g, scale, dyn)


# ---------------------------------------------------------------- Veri
def new_gadget(kind="text"):
    w, h = KIND_SIZE[kind]
    return {
        "id": uuid.uuid4().hex,
        "name": "Yeni Gadget",
        "kind": kind,
        "active": False,
        "image": "",
        "gif": "",
        "fit": "contain",
        "audio": "",
        "audio_name": "",
        "volume": 60,
        "autoplay": True,
        "text": "Merhaba",
        "font": "duz",
        "font_family": "",
        "text_size": 40,
        "text_color": "#f2f2f2",
        "clock_style": "digital",
        "clock_24h": True,
        "clock_seconds": False,
        "clock_date": True,
        "cal_monday": True,
        "cal_accent": "#c9a45c",
        "todos": [],
        "todo_title": "Yapılacaklar",
        "frame": {"color": "#d4a84b", "finish": "metal", "width": 14},
        "bg": {"mode": "solid", "color": "#d4a84b", "finish": "mat", "solid": "#101318"},
        "size": [w, h],
        "radius": 18,
        "shape": "rect",
        "layer": "bottom",
        "updated": time.time(),
    }


def write_gadget(d):
    GADGETS_DIR.mkdir(parents=True, exist_ok=True)
    (GADGETS_DIR / f"{d['id']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def read_gadget(gid):
    try:
        d = json.loads((GADGETS_DIR / f"{gid}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    full = new_gadget(d.get("kind", "text"))
    full.update(d)
    return full


def load_all():
    GADGETS_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for p in GADGETS_DIR.glob("*.json"):
        d = read_gadget(p.stem)
        if d:
            out.append(d)
    out.sort(key=lambda d: d.get("updated", 0), reverse=True)
    return out


def save_field(gid, key, value):
    d = read_gadget(gid)
    if d:
        d[key] = value
        write_gadget(d)


def delete_gadget(d):
    (GADGETS_DIR / f"{d['id']}.json").unlink(missing_ok=True)
    for key in ("image", "gif"):
        path = d.get(key)
        if path and IMG_DIR in Path(path).parents:
            Path(path).unlink(missing_ok=True)


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def section(title, content):
    box = QFrame()
    box.setObjectName("card")
    v = QVBoxLayout(box)
    v.setContentsMargins(14, 12, 14, 12)
    v.setSpacing(8)
    lbl = QLabel(title)
    lbl.setStyleSheet("font-weight: bold;")
    v.addWidget(lbl)
    v.addWidget(content)
    box.title_label = lbl
    return box


def paint_color_btn(btn, color):
    btn.setStyleSheet(
        f"QPushButton {{ background: {color}; border: 1px solid #888; border-radius: 8px; padding: 0; }}"
        f"QPushButton:hover {{ border-color: {GOLD}; }}"
    )


# ---------------------------------------------------------------- Bileşenler
class GadgetPreview(QWidget):
    """Gadget'ı verilen veriye göre çizen önizleme."""

    def __init__(self, data):
        super().__init__()
        self.data = data
        self.renderer = Renderer(data)
        self.setMinimumSize(160, 120)

    def refresh(self):
        self.renderer.set_data(self.data)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        try:
            p.fillRect(self.rect(), QColor("#0b0d11"))
            gw, gh = self.data["size"]
            avail = QRectF(self.rect()).adjusted(10, 10, -10, -10)
            s = min(avail.width() / gw, avail.height() / gh)
            w, h = gw * s, gh * s
            rect = QRectF(avail.x() + (avail.width() - w) / 2, avail.y() + (avail.height() - h) / 2, w, h)
            frame = load_pix(self.data.get("gif", "")) if self.data["kind"] == "gif" else None
            self.renderer.paint(p, rect, s, self.devicePixelRatioF(), {"now": datetime.now(), "frame": frame})
        except Exception:
            traceback.print_exc()
        finally:
            p.end()


class SwatchPicker(QWidget):
    picked = Signal(str)

    def __init__(self, items):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        self.buttons = []
        for i, (label, color) in enumerate(items):
            b = QToolButton()
            b.setCheckable(True)
            b.setToolTip(label)
            b.setFixedSize(48, 48)
            b.setIconSize(QSize(38, 38))
            b.setStyleSheet(
                "QToolButton { border: 2px solid transparent; border-radius: 10px; background: transparent; }"
                f"QToolButton:checked {{ border: 2px solid {GOLD}; }}"
            )
            b.clicked.connect(lambda _=False, c=color: self.picked.emit(c))
            grid.addWidget(b, i // 6, i % 6)
            self.buttons.append((b, color))

    def set_selection(self, color, finish):
        for b, c in self.buttons:
            b.setIcon(swatch_icon(c, finish))
            b.setChecked(c == color)


def finish_row(current, on_change):
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(6)
    grp = QButtonGroup(w)
    grp.setExclusive(True)
    for key, label in FINISHES:
        b = QPushButton(label)
        b.setCheckable(True)
        b.setChecked(key == current)
        b.clicked.connect(lambda _=False, k=key: on_change(k))
        grp.addButton(b)
        h.addWidget(b)
    return w


class GadgetCard(QFrame):
    def __init__(self, d, on_toggle, on_edit, on_delete, is_on):
        super().__init__()
        self.setObjectName("card")
        self.setFixedWidth(470)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(10)

        top = QHBoxLayout()
        name = QLabel(d.get("name") or "İsimsiz")
        name.setStyleSheet("font-size: 17px; font-weight: bold;")
        kind = QLabel(KIND_LABEL.get(d["kind"], ""))
        kind.setObjectName("muted")
        top.addWidget(name)
        top.addStretch()
        if is_on:
            on = QLabel("● Masaüstünde")
            on.setStyleSheet("color: #5cb85c; font-size: 12px;")
            top.addWidget(on)
        top.addWidget(kind)
        v.addLayout(top)

        prev = GadgetPreview(d)
        prev.setFixedHeight(170)
        v.addWidget(prev)

        btns = QHBoxLayout()
        btns.setSpacing(8)
        b1 = QPushButton("Masaüstünden Kaldır" if is_on else "Masaüstüne Ekle")
        if not is_on:
            b1.setObjectName("primary")
        b1.clicked.connect(lambda _=False: on_toggle(d))
        b2 = QPushButton("Düzenle")
        b2.clicked.connect(lambda _=False: on_edit(d))
        b3 = QPushButton("Sil")
        b3.setObjectName("danger")
        b3.clicked.connect(lambda _=False: on_delete(d))
        btns.addWidget(b1)
        btns.addWidget(b2)
        btns.addWidget(b3)
        btns.addStretch()
        v.addLayout(btns)


class ListPage(QWidget):
    new_requested = Signal()
    edit_requested = Signal(dict)
    delete_requested = Signal(dict)
    toggle_requested = Signal(dict)

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setObjectName("root")
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(18)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        t = QLabel("Gadget'lar")
        t.setStyleSheet("font-size: 28px; font-weight: bold;")
        self.count = QLabel("")
        self.count.setObjectName("muted")
        titles.addWidget(t)
        titles.addWidget(self.count)
        head.addLayout(titles)
        head.addStretch()
        fab = QPushButton("+")
        fab.setObjectName("fab")
        fab.setToolTip("Yeni gadget")
        fab.clicked.connect(lambda _=False: self.new_requested.emit())
        head.addWidget(fab)
        root.addLayout(head)

        if sys.platform == "win32":
            self.auto = QCheckBox("Windows açılınca masaüstündeki gadget'ları otomatik başlat")
            self.auto.setChecked(autostart_enabled())
            self.auto.toggled.connect(set_autostart)
            root.addWidget(self.auto)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.grid.setSpacing(16)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)

    def refresh(self):
        clear_layout(self.grid)
        items = load_all()
        self.count.setText(f"{len(items)} gadget")
        if not items:
            msg = QLabel("Henüz gadget yok. + ile yeni bir gadget oluştur.")
            msg.setObjectName("muted")
            self.grid.addWidget(msg, 0, 0)
            return
        for i, d in enumerate(items):
            card = GadgetCard(d, self.toggle_requested.emit, self.edit_requested.emit,
                              self.delete_requested.emit, self.controller.is_open(d["id"]))
            self.grid.addWidget(card, i // 2, i % 2)


# ---------------------------------------------------------------- Editör
class Editor(QWidget):
    closed = Signal()
    saved = Signal(str)

    def __init__(self, data):
        super().__init__()
        self.setObjectName("root")
        base = new_gadget(data.get("kind", "text"))
        base.update(copy.deepcopy(data))
        self.s = base
        self.size_touched = tuple(self.s["size"]) != KIND_SIZE.get(self.s["kind"])
        self.todos_dirty = False

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(12)

        top = QHBoxLayout()
        back = QPushButton("← Gadget'lar")
        back.clicked.connect(lambda _=False: self.go_back())
        self.name_edit = QLineEdit(self.s["name"])
        self.name_edit.setPlaceholderText("Gadget adı")
        self.name_edit.setStyleSheet("font-size: 20px; font-weight: bold; padding: 10px 12px;")
        self.name_edit.textChanged.connect(lambda t: self.s.update(name=t))
        top.addWidget(back)
        top.addWidget(self.name_edit, 1)
        root.addLayout(top)

        mid = QHBoxLayout()
        mid.setSpacing(18)

        left = QVBoxLayout()
        self.preview = GadgetPreview(self.s)
        self.preview.setMinimumSize(420, 320)
        left.addWidget(self.preview, 1)
        self.font_note = QLabel("")
        self.font_note.setObjectName("muted")
        self.font_note.setWordWrap(True)
        left.addWidget(self.font_note)
        mid.addLayout(left, 3)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(390)
        panel = QWidget()
        pl = QVBoxLayout(panel)
        pl.setContentsMargins(0, 0, 8, 0)
        pl.setSpacing(12)

        # Tür
        self.kind = QComboBox()
        self.kind.addItems([label for _, label in KINDS])
        self.kind.setCurrentIndex([k for k, _ in KINDS].index(self.s["kind"]))
        self.kind.currentIndexChanged.connect(self.on_kind)
        pl.addWidget(section("Tür", self.kind))

        # Görsel / GIF kaynağı
        src_w = QWidget()
        sv0 = QVBoxLayout(src_w)
        sv0.setContentsMargins(0, 0, 0, 0)
        sv0.setSpacing(8)
        self.src_btn = QPushButton("Dosya seç")
        self.src_btn.clicked.connect(lambda _=False: self.pick_source())
        self.src_name = QLabel("")
        self.src_name.setObjectName("muted")
        self.src_name.setWordWrap(True)
        self.fit_combo = QComboBox()
        self.fit_combo.addItems(["Sığdır (tamamı görünsün)", "Doldur (ortadan kırp)"])
        self.fit_combo.setCurrentIndex(0 if self.s["fit"] == "contain" else 1)
        self.fit_combo.currentIndexChanged.connect(self.on_fit)
        sv0.addWidget(self.src_btn)
        sv0.addWidget(self.src_name)
        sv0.addWidget(self.fit_combo)
        self.src_box = section("Görsel", src_w)
        pl.addWidget(self.src_box)

        # Ses
        au_w = QWidget()
        av = QVBoxLayout(au_w)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(8)
        pick_au = QPushButton("Bilgisayardan ses dosyası seç")
        pick_au.clicked.connect(lambda _=False: self.pick_audio())
        self.au_name = QLabel(Path(self.s["audio"]).name if self.s["audio"] else "Seçilmedi")
        self.au_name.setObjectName("muted")
        self.au_name.setWordWrap(True)
        av.addWidget(pick_au)
        av.addWidget(self.au_name)
        note = QLabel("Ses dosyası kopyalanmaz, bulunduğu yerden çalınır. Dosyayı taşırsan gadget çalmaz.")
        note.setObjectName("muted")
        note.setStyleSheet("font-size: 12px;")
        note.setWordWrap(True)
        av.addWidget(note)
        self.au_box = section("Ses", au_w)
        pl.addWidget(self.au_box)

        # Saat
        ck_w = QWidget()
        cv = QVBoxLayout(ck_w)
        cv.setContentsMargins(0, 0, 0, 0)
        cv.setSpacing(8)
        self.clock_style = QComboBox()
        self.clock_style.addItems(["Dijital", "Analog"])
        self.clock_style.setCurrentIndex(0 if self.s["clock_style"] == "digital" else 1)
        self.clock_style.currentIndexChanged.connect(
            lambda i: self.set_field("clock_style", "digital" if i == 0 else "analog"))
        cv.addWidget(self.clock_style)
        for key, label in (("clock_24h", "24 saat biçimi (dijital)"),
                           ("clock_seconds", "Saniyeyi göster"),
                           ("clock_date", "Tarihi göster")):
            cb = QCheckBox(label)
            cb.setChecked(bool(self.s[key]))
            cb.toggled.connect(lambda c, k=key: self.set_field(k, c))
            cv.addWidget(cb)
        self.clock_box = section("Saat", ck_w)
        pl.addWidget(self.clock_box)

        # Takvim
        cal_w = QWidget()
        lv = QVBoxLayout(cal_w)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(8)
        mon = QCheckBox("Hafta Pazartesi ile başlasın")
        mon.setChecked(bool(self.s["cal_monday"]))
        mon.toggled.connect(lambda c: self.set_field("cal_monday", c))
        lv.addWidget(mon)
        acc_row = QHBoxLayout()
        acc_row.addWidget(QLabel("Bugünün vurgu rengi"))
        self.acc_btn = QPushButton()
        self.acc_btn.setFixedSize(38, 30)
        self.acc_btn.setCursor(Qt.PointingHandCursor)
        self.acc_btn.clicked.connect(lambda _=False: self.pick_accent())
        paint_color_btn(self.acc_btn, self.s["cal_accent"])
        acc_row.addWidget(self.acc_btn)
        acc_row.addStretch()
        lv.addLayout(acc_row)
        self.cal_box = section("Takvim", cal_w)
        pl.addWidget(self.cal_box)

        # Yapılacaklar
        td_w = QWidget()
        tdv = QVBoxLayout(td_w)
        tdv.setContentsMargins(0, 0, 0, 0)
        tdv.setSpacing(8)
        self.todo_title = QLineEdit(self.s["todo_title"])
        self.todo_title.setPlaceholderText("Başlık")
        self.todo_title.textChanged.connect(lambda t: self.set_field("todo_title", t))
        tdv.addWidget(self.todo_title)
        self.todo_text = QPlainTextEdit(todos_to_text(self.s["todos"]))
        self.todo_text.setPlaceholderText("Her satıra bir görev yaz")
        self.todo_text.setFixedHeight(140)
        self.todo_text.textChanged.connect(self.on_todo_text)
        tdv.addWidget(self.todo_text)
        tip = QLabel("Başına [x] yazılan görev tamamlanmış sayılır. Masaüstünde görevlere tıklayarak tik atabilir, "
                     "+ düğmesiyle yeni görev ekleyebilirsin.")
        tip.setObjectName("muted")
        tip.setStyleSheet("font-size: 12px;")
        tip.setWordWrap(True)
        tdv.addWidget(tip)
        acc2 = QHBoxLayout()
        acc2.addWidget(QLabel("Vurgu rengi"))
        self.acc_btn2 = QPushButton()
        self.acc_btn2.setFixedSize(38, 30)
        self.acc_btn2.setCursor(Qt.PointingHandCursor)
        self.acc_btn2.clicked.connect(lambda _=False: self.pick_accent())
        paint_color_btn(self.acc_btn2, self.s["cal_accent"])
        acc2.addWidget(self.acc_btn2)
        acc2.addStretch()
        tdv.addLayout(acc2)
        self.todo_box = section("Yapılacaklar", td_w)
        pl.addWidget(self.todo_box)

        # Metin
        self.text_edit = QPlainTextEdit(self.s["text"])
        self.text_edit.setFixedHeight(80)
        self.text_edit.textChanged.connect(self.on_text)
        self.text_box = section("Metin", self.text_edit)
        pl.addWidget(self.text_box)

        # Yazı tipi ve renk
        ft_w = QWidget()
        tv = QVBoxLayout(ft_w)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(8)
        self.font_combo = QComboBox()
        self.font_combo.currentIndexChanged.connect(self.on_font)
        tv.addWidget(self.font_combo)
        self.size_row = QWidget()
        sr = QHBoxLayout(self.size_row)
        sr.setContentsMargins(0, 0, 0, 0)
        sr.addWidget(QLabel("Boyut"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(8, 200)
        self.size_spin.setValue(self.s["text_size"])
        self.size_spin.valueChanged.connect(lambda v: self.set_field("text_size", v))
        sr.addWidget(self.size_spin)
        sr.addStretch()
        tv.addWidget(self.size_row)
        tc = QPushButton("Yazı rengi seç")
        tc.clicked.connect(lambda _=False: self.pick_text_color())
        tv.addWidget(tc)
        self.font_box = section("Yazı", ft_w)
        pl.addWidget(self.font_box)

        # Çerçeve
        fr_w = QWidget()
        fv = QVBoxLayout(fr_w)
        fv.setContentsMargins(0, 0, 0, 0)
        fv.setSpacing(8)
        self.frame_swatch = SwatchPicker(MATERIALS)
        self.frame_swatch.picked.connect(self.on_frame_color)
        fv.addWidget(self.frame_swatch)
        fv.addWidget(finish_row(self.s["frame"]["finish"], self.on_frame_finish))
        fb = QPushButton("Renk seçici")
        fb.clicked.connect(lambda _=False: self.pick_frame_color())
        fv.addWidget(fb)
        wr = QHBoxLayout()
        wr.addWidget(QLabel("Kalınlık"))
        self.fw = QSlider(Qt.Horizontal)
        self.fw.setRange(4, 40)
        self.fw.setValue(self.s["frame"]["width"])
        self.fw.valueChanged.connect(self.on_frame_width)
        wr.addWidget(self.fw)
        fv.addLayout(wr)
        self.frame_note = QLabel("")
        self.frame_note.setObjectName("muted")
        fv.addWidget(self.frame_note)
        pl.addWidget(section("Çerçeve", fr_w))

        # Arka plan
        bg_w = QWidget()
        bv = QVBoxLayout(bg_w)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(8)
        self.bg_mode = QComboBox()
        self.bg_mode.addItems(["Malzeme", "Düz renk"])
        self.bg_mode.setCurrentIndex(0 if self.s["bg"]["mode"] == "material" else 1)
        self.bg_mode.currentIndexChanged.connect(self.on_bg_mode)
        bv.addWidget(self.bg_mode)
        self.bg_material = QWidget()
        bm = QVBoxLayout(self.bg_material)
        bm.setContentsMargins(0, 0, 0, 0)
        bm.setSpacing(8)
        self.bg_swatch = SwatchPicker(MATERIALS)
        self.bg_swatch.picked.connect(self.on_bg_color)
        bm.addWidget(self.bg_swatch)
        bm.addWidget(finish_row(self.s["bg"]["finish"], self.on_bg_finish))
        bv.addWidget(self.bg_material)
        self.bg_solid = QWidget()
        bs = QVBoxLayout(self.bg_solid)
        bs.setContentsMargins(0, 0, 0, 0)
        sb = QPushButton("Düz renk seç")
        sb.clicked.connect(lambda _=False: self.pick_bg_solid())
        bs.addWidget(sb)
        bv.addWidget(self.bg_solid)
        self.bg_box = section("Arka plan", bg_w)
        pl.addWidget(self.bg_box)

        # Boyut ve görünüm
        sz_w = QWidget()
        sv = QVBoxLayout(sz_w)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(8)
        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Şekil"))
        self.shape_combo = QComboBox()
        self.shape_combo.addItems([label for _, label in SHAPES])
        self.shape_combo.setCurrentIndex([k for k, _ in SHAPES].index(self.s.get("shape", "rect")))
        self.shape_combo.currentIndexChanged.connect(lambda i: self.set_field("shape", SHAPES[i][0]))
        r1.addWidget(self.shape_combo, 1)
        sv.addLayout(r1)
        row = QHBoxLayout()
        row.addWidget(QLabel("Genişlik"))
        self.sw = QSpinBox()
        self.sw.setRange(120, 1600)
        self.sw.setValue(self.s["size"][0])
        self.sw.valueChanged.connect(self.on_size)
        row.addWidget(self.sw)
        row.addWidget(QLabel("Yükseklik"))
        self.sh = QSpinBox()
        self.sh.setRange(120, 1600)
        self.sh.setValue(self.s["size"][1])
        self.sh.valueChanged.connect(self.on_size)
        row.addWidget(self.sh)
        sv.addLayout(row)
        rr = QHBoxLayout()
        rr.addWidget(QLabel("Köşe"))
        self.radius = QSlider(Qt.Horizontal)
        self.radius.setRange(0, 60)
        self.radius.setValue(self.s["radius"])
        self.radius.valueChanged.connect(lambda v: self.set_field("radius", v))
        rr.addWidget(self.radius)
        sv.addLayout(rr)
        ly = QHBoxLayout()
        ly.addWidget(QLabel("Katman"))
        self.layer_combo = QComboBox()
        self.layer_combo.addItems([label for _, label in LAYERS])
        self.layer_combo.setCurrentIndex([k for k, _ in LAYERS].index(self.s.get("layer", "bottom")))
        self.layer_combo.currentIndexChanged.connect(lambda i: self.set_field("layer", LAYERS[i][0]))
        ly.addWidget(self.layer_combo, 1)
        sv.addLayout(ly)
        pl.addWidget(section("Boyut ve Görünüm", sz_w))
        pl.addStretch()

        scroll.setWidget(panel)
        mid.addWidget(scroll, 2)
        root.addLayout(mid, 1)

        bar = QHBoxLayout()
        bar.addStretch()
        cancel = QPushButton("İptal")
        cancel.clicked.connect(lambda _=False: self.go_back())
        save = QPushButton("Kaydet")
        save.setObjectName("primary")
        save.clicked.connect(lambda _=False: self.save())
        bar.addWidget(cancel)
        bar.addWidget(save)
        root.addLayout(bar)

        # Saat önizlemesi saniyede bir tazelenir (yalnızca saat türündeyken)
        self.tick = QTimer(self)
        self.tick.setInterval(1000)
        self.tick.timeout.connect(self.on_tick)
        self.tick.start()

        self.rebuild_font_combo()
        self.frame_swatch.set_selection(self.s["frame"]["color"], self.s["frame"]["finish"])
        self.bg_swatch.set_selection(self.s["bg"]["color"], self.s["bg"]["finish"])
        self.refresh_ui()

    def on_tick(self):
        if self.s["kind"] == "clock":
            self.preview.update()

    def set_field(self, key, value):
        self.s[key] = value
        self.refresh_ui()

    # --- ekran durumu
    def refresh_ui(self):
        self.preview.refresh()
        k = self.s["kind"]
        self.src_box.setVisible(k in ("image", "gif"))
        self.au_box.setVisible(k == "audio")
        self.clock_box.setVisible(k == "clock")
        self.cal_box.setVisible(k == "calendar")
        self.todo_box.setVisible(k == "todo")
        self.text_box.setVisible(k == "text")
        self.font_box.setVisible(k in FONT_KINDS or k == "audio")
        self.font_combo.setVisible(k in FONT_KINDS)
        self.size_row.setVisible(k in ("text", "todo"))
        self.bg_box.setVisible(k in BG_KINDS)
        mat_bg = self.s["bg"]["mode"] == "material"
        self.bg_material.setVisible(mat_bg)
        self.bg_solid.setVisible(not mat_bg)
        self.radius.setEnabled(self.s.get("shape", "rect") == "rect")
        self.frame_note.setText("Ahşap malzemede yüzey seçimi etkisizdir." if self.s["frame"]["color"] == "wood" else "")
        self.update_source_labels()
        if k in FONT_KINDS:
            fam, ok = font_status(self.s)
            if ok:
                self.font_note.setText(f"Kullanılan font: {fam}")
            else:
                self.font_note.setText(
                    f"Bu font sistemde bulunamadı, yedek font kullanılıyor ({fam}). "
                    f"\"Cihazdan seç…\" ile bilgisayarındaki bir fontu kullanabilirsin."
                )
        else:
            self.font_note.setText("")

    def update_source_labels(self):
        k = self.s["kind"]
        if k == "gif":
            self.src_box.title_label.setText("GIF")
            self.src_btn.setText("GIF seç")
            path = self.s.get("gif", "")
        else:
            self.src_box.title_label.setText("Görsel")
            self.src_btn.setText("Görsel seç")
            path = self.s.get("image", "")
        self.src_name.setText(Path(path).name if path else "Seçilmedi")

    # --- tür / kaynak
    def on_kind(self, i):
        old_kind = self.s["kind"]
        self.s["kind"] = KINDS[i][0]
        old_ts = DEFAULT_TEXT_SIZE.get(old_kind, 40)
        if self.s["text_size"] == old_ts:        # yazı boyutu elle değiştirilmediyse türün varsayılanına geç
            new_ts = DEFAULT_TEXT_SIZE.get(self.s["kind"], 40)
            self.s["text_size"] = new_ts
            self.size_spin.blockSignals(True)
            self.size_spin.setValue(new_ts)
            self.size_spin.blockSignals(False)
        if not self.size_touched:
            w, h = KIND_SIZE[self.s["kind"]]
            self.s["size"] = [w, h]
            for sp, val in ((self.sw, w), (self.sh, h)):
                sp.blockSignals(True)
                sp.setValue(val)
                sp.blockSignals(False)
        self.refresh_ui()

    def on_fit(self, i):
        self.s["fit"] = "contain" if i == 0 else "cover"
        self.refresh_ui()

    def pick_source(self):
        gif = self.s["kind"] == "gif"
        flt = "GIF (*.gif)" if gif else "Görseller (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
        f, _ = QFileDialog.getOpenFileName(self, "GIF seç" if gif else "Görsel seç", "", flt)
        if not f:
            return
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        dst = IMG_DIR / f"{uuid.uuid4().hex}{Path(f).suffix.lower()}"
        shutil.copy(f, dst)
        self.s["gif" if gif else "image"] = str(dst)
        self.refresh_ui()

    def pick_audio(self):
        f, _ = QFileDialog.getOpenFileName(self, "Ses dosyası seç", "", AUDIO_FILTER)
        if not f:
            return
        self.s["audio"] = f
        self.s["audio_name"] = Path(f).stem
        self.au_name.setText(Path(f).name)
        self.refresh_ui()

    # --- metin / font
    def rebuild_font_combo(self):
        self.font_combo.blockSignals(True)
        self.font_combo.clear()
        labels = [label for _, label in FONTS]
        if self.s.get("font_family"):
            labels.append(f"Cihazdan: {self.s['font_family']}")
        labels.append("Cihazdan seç…")
        self.font_combo.addItems(labels)
        idx = len(FONTS) if self.s["font"] == "custom" else [k for k, _ in FONTS].index(self.s["font"])
        self.font_combo.setCurrentIndex(idx)
        self.font_combo.blockSignals(False)

    def on_font(self, i):
        if i == self.font_combo.count() - 1:
            self.pick_custom_font()
            return
        if i < len(FONTS):
            self.s["font"] = FONTS[i][0]
        elif self.s.get("font_family"):
            self.s["font"] = "custom"
        self.refresh_ui()

    def pick_custom_font(self):
        f, _ = QFileDialog.getOpenFileName(self, "Font seç", "", "Fontlar (*.ttf *.otf)")
        if not f:
            self.rebuild_font_combo()
            return
        fam = import_font(f)
        if not fam:
            QMessageBox.warning(self, "Hata", "Bu font dosyası okunamadı.")
            self.rebuild_font_combo()
            return
        self.s["font"] = "custom"
        self.s["font_family"] = fam
        self.rebuild_font_combo()
        self.refresh_ui()

    def on_text(self):
        self.s["text"] = self.text_edit.toPlainText()
        self.refresh_ui()

    def on_todo_text(self):
        self.s["todos"] = parse_todos(self.todo_text.toPlainText())
        self.todos_dirty = True
        self.refresh_ui()

    def pick_text_color(self):
        c = QColorDialog.getColor(QColor(self.s["text_color"]), self, "Yazı rengi")
        if c.isValid():
            self.s["text_color"] = c.name()
            self.refresh_ui()

    def pick_accent(self):
        c = QColorDialog.getColor(QColor(self.s["cal_accent"]), self, "Vurgu rengi")
        if c.isValid():
            self.s["cal_accent"] = c.name()
            paint_color_btn(self.acc_btn, c.name())
            paint_color_btn(self.acc_btn2, c.name())
            self.refresh_ui()

    # --- çerçeve
    def on_frame_color(self, color):
        self.s["frame"]["color"] = color
        self.frame_swatch.set_selection(color, self.s["frame"]["finish"])
        self.refresh_ui()

    def on_frame_finish(self, finish):
        self.s["frame"]["finish"] = finish
        self.frame_swatch.set_selection(self.s["frame"]["color"], finish)
        self.refresh_ui()

    def pick_frame_color(self):
        cur = self.s["frame"]["color"]
        base = QColor("#c4c9d2") if cur == "wood" else QColor(cur)
        c = QColorDialog.getColor(base, self, "Çerçeve rengi")
        if c.isValid():
            self.on_frame_color(c.name())

    def on_frame_width(self, v):
        self.s["frame"]["width"] = v
        self.refresh_ui()

    # --- arka plan
    def on_bg_mode(self, i):
        self.s["bg"]["mode"] = "material" if i == 0 else "solid"
        self.refresh_ui()

    def on_bg_color(self, color):
        self.s["bg"]["color"] = color
        self.bg_swatch.set_selection(color, self.s["bg"]["finish"])
        self.refresh_ui()

    def on_bg_finish(self, finish):
        self.s["bg"]["finish"] = finish
        self.bg_swatch.set_selection(self.s["bg"]["color"], finish)
        self.refresh_ui()

    def pick_bg_solid(self):
        c = QColorDialog.getColor(QColor(self.s["bg"]["solid"]), self, "Arka plan rengi")
        if c.isValid():
            self.s["bg"]["solid"] = c.name()
            self.refresh_ui()

    # --- boyut
    def on_size(self, _=None):
        self.size_touched = True
        self.s["size"] = [self.sw.value(), self.sh.value()]
        self.refresh_ui()

    # --- kaydet / çık
    def save(self):
        self.s["name"] = self.s["name"].strip() or "İsimsiz Gadget"
        self.s["updated"] = time.time()
        cur = read_gadget(self.s["id"])
        if cur is not None:
            for k in RUNTIME_KEYS:
                if k in cur:
                    self.s[k] = cur[k]
            if not self.todos_dirty and "todos" in cur:      # masaüstünde atılan tikler kaybolmasın
                self.s["todos"] = cur["todos"]
        write_gadget(self.s)
        self.saved.emit(self.s["id"])
        self.closed.emit()

    def go_back(self):
        if QMessageBox.question(self, "Çık", "Kaydetmeden çıkmak istiyor musun?") == QMessageBox.StandardButton.Yes:
            self.closed.emit()


# ---------------------------------------------------------------- Yönetim penceresi
class MainWindow(QMainWindow):
    """Gadget listesi ve editör. Kapatılınca bellekten tamamen silinir (gadget'lar çalışmaya devam eder)."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setWindowTitle("Masaüstü Gadget Oluşturucu")
        self.resize(1280, 820)
        self.stack = QStackedWidget()
        self.list_page = ListPage(controller)
        self.list_page.new_requested.connect(lambda: self.open_editor(new_gadget()))
        self.list_page.edit_requested.connect(self.open_editor)
        self.list_page.delete_requested.connect(self.confirm_delete)
        self.list_page.toggle_requested.connect(self.toggle_desktop)
        self.stack.addWidget(self.list_page)
        self.setCentralWidget(self.stack)
        controller.changed.connect(self.list_page.refresh)
        self.list_page.refresh()

    def closeEvent(self, e):
        self.controller.manager_closing()
        super().closeEvent(e)

    def open_editor(self, data):
        ed = Editor(data)
        ed.closed.connect(lambda ed=ed: self.close_editor(ed))
        ed.saved.connect(self.controller.refresh_gadget)
        self.stack.addWidget(ed)
        self.stack.setCurrentWidget(ed)

    def close_editor(self, ed):
        self.stack.setCurrentWidget(self.list_page)
        self.stack.removeWidget(ed)
        ed.deleteLater()
        self.list_page.refresh()

    def toggle_desktop(self, d):
        self.controller.toggle(d["id"])

    def confirm_delete(self, d):
        name = d.get("name") or "İsimsiz Gadget"
        if QMessageBox.question(self, "Sil", f"'{name}' silinsin mi?") == QMessageBox.StandardButton.Yes:
            self.controller.close_gadget(d["id"], persist=False)
            delete_gadget(d)
            self.list_page.refresh()


# ---------------------------------------------------------------- Hızlı yazı girişi (yapılacaklar için)
class QuickInput(QDialog):
    """Görev eklemek/düzenlemek için küçük pencere. Görev çubuğunda görünmez."""

    def __init__(self, title, initial, ok_text):
        super().__init__(None, Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("quick")
        self.setStyleSheet(f"QDialog#quick {{ background: {PANEL}; border: 1px solid {GOLD}; border-radius: 10px; }}")
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)
        lbl = QLabel(title)
        lbl.setStyleSheet("font-weight: bold;")
        v.addWidget(lbl)
        self.edit = QLineEdit(initial)
        self.edit.setMinimumWidth(320)
        self.edit.returnPressed.connect(self.accept)
        v.addWidget(self.edit)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("İptal")
        cancel.clicked.connect(self.reject)
        ok = QPushButton(ok_text)
        ok.setObjectName("primary")
        ok.clicked.connect(self.accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        v.addLayout(row)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self.focus_edit)

    def focus_edit(self):
        self.raise_()
        self.activateWindow()
        self.edit.setFocus()
        self.edit.selectAll()


def ask_text(anchor, title, initial="", ok_text="Ekle"):
    """Gadget'ın yanında küçük bir giriş kutusu açar. İptal edilirse None döner."""
    dlg = QuickInput(title, initial, ok_text)
    dlg.adjustSize()
    scr = QGuiApplication.screenAt(anchor.frameGeometry().center()) or QGuiApplication.primaryScreen()
    geo = scr.availableGeometry()
    pos = anchor.frameGeometry().topLeft() + QPoint(16, 16)
    x = max(geo.left(), min(pos.x(), geo.right() - dlg.width()))
    y = max(geo.top(), min(pos.y(), geo.bottom() - dlg.height()))
    dlg.move(x, y)
    ok = dlg.exec() == QDialog.DialogCode.Accepted
    text = dlg.edit.text().strip()
    dlg.deleteLater()
    return text if ok and text else None


# ---------------------------------------------------------------- Masaüstü gadget penceresi
class GadgetWindow(QWidget):
    """Masaüstündeki gadget. Görev çubuğunda görünmez. Sürüklenerek taşınır, sağ tık menüsü vardır."""

    def __init__(self, d, controller):
        flags = Qt.FramelessWindowHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
        if d.get("layer") == "top":
            flags |= Qt.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.d = d
        self.controller = controller
        self.renderer = Renderer(d)
        self._press = None
        self._press_off = QPoint(0, 0)
        self._moved = False
        self._target = None
        self.todo_offset = 0
        self.d.setdefault("todos", [])
        self.movie = None
        self.player = None
        self.audio_out = None
        self.timer = None
        self._last_key = None
        self.first_placement = False

        gw, gh = d["size"]
        self.setFixedSize(gw, gh)
        self.setWindowTitle(d["name"])
        self.place()

        kind = d["kind"]
        if kind == "gif":
            self.start_gif()
        elif kind in ("clock", "calendar"):
            self.start_timer()
        elif kind == "audio":
            self.build_audio()

    def place(self):
        gw, gh = self.d["size"]
        pos = self.d.get("pos")
        if pos:
            pt = QPoint(int(pos[0]), int(pos[1]))
            if any(s.availableGeometry().contains(pt) for s in QGuiApplication.screens()):
                self.move(pt)
                return
        geo = QGuiApplication.primaryScreen().availableGeometry()
        self.move(geo.center().x() - gw // 2, geo.center().y() - gh // 2)
        self.first_placement = True

    def show_gadget(self, bring_front):
        self.winId()                    # yerel pencereyi oluştur
        win_apply_toolwindow(self)
        self.show()
        if self.d.get("layer") == "top":
            return
        if bring_front or self.first_placement:
            win_zorder(self, True)       # yeni eklenen gadget birkaç saniye öne gelir, böylece görünür
            QTimer.singleShot(6000, self.send_back)
        else:
            win_zorder(self, False)

    def bring_front(self):
        if self.isVisible():
            win_zorder(self, True)

    def send_back(self):
        if self.isVisible() and self.d.get("layer") != "top":
            win_zorder(self, False)

    # --- GIF
    def start_gif(self):
        path = self.d.get("gif", "")
        if not path:
            return
        self.movie = QMovie(path)
        if not self.movie.isValid():
            self.movie = None
            return
        self.movie.setCacheMode(QMovie.CacheNone)       # kareleri bellekte biriktirme
        self.movie.frameChanged.connect(lambda _=0: self.update())
        self.movie.start()

    # --- saat / takvim
    def start_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(1000 if self.d["kind"] == "clock" else 30000)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start()

    def on_tick(self):
        n = datetime.now()
        if self.d["kind"] == "clock":
            key = (n.hour, n.minute, n.second if self.d.get("clock_seconds") else 0)
        else:
            key = (n.year, n.month, n.day)
        if key != self._last_key:
            self._last_key = key
            self.update()

    # --- ses
    def build_audio(self):
        pad = int(self.d["frame"]["width"]) + 14
        v = QVBoxLayout(self)
        v.setContentsMargins(pad, pad, pad, pad)
        v.setSpacing(8)

        self.name_label = QLabel(self.d.get("audio_name") or "Ses")
        self.name_label.setAlignment(Qt.AlignCenter)
        self.name_label.setStyleSheet(
            f"color: {self.d.get('text_color', '#f2f2f2')}; font-size: 15px; font-weight: bold; background: transparent;")
        v.addWidget(self.name_label)

        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        except ImportError:
            self.name_label.setText("Ses modülü bulunamadı")
            return
        self._QMediaPlayer = QMediaPlayer

        row = QHBoxLayout()
        row.setSpacing(6)
        self.play_btn = QPushButton("▶")
        self.stop_btn = QPushButton("■")
        self.mute_btn = QPushButton("Sessiz")
        for b in (self.play_btn, self.stop_btn, self.mute_btn):
            b.setStyleSheet(BTN_CSS)
            b.setCursor(Qt.PointingHandCursor)
            row.addWidget(b)
        v.addLayout(row)

        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(int(self.d.get("volume", 60)))
        v.addWidget(self.vol)

        self.audio_out = QAudioOutput(self)
        self.audio_out.setVolume(self.vol.value() / 100.0)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_out)
        self.player.setSource(QUrl.fromLocalFile(self.d.get("audio", "")))
        self.player.mediaStatusChanged.connect(self.on_media_status)
        self.player.errorOccurred.connect(lambda *_: self.name_label.setText("Ses dosyası açılamadı"))

        self.play_btn.clicked.connect(self.toggle_play)
        self.stop_btn.clicked.connect(self.stop_audio)
        self.mute_btn.clicked.connect(self.toggle_mute)
        self.vol.valueChanged.connect(self.on_volume)

        if self.d.get("autoplay", True) and self.d.get("audio"):
            QTimer.singleShot(400, self.start_playing)

    def start_playing(self):
        if self.player is not None:
            self.player.play()
            self.play_btn.setText("❚❚")

    def toggle_play(self):
        if self.player.playbackState() == self._QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
            self.play_btn.setText("▶")
        else:
            self.player.play()
            self.play_btn.setText("❚❚")

    def stop_audio(self):
        self.player.stop()
        self.play_btn.setText("▶")

    def toggle_mute(self):
        m = not self.audio_out.isMuted()
        self.audio_out.setMuted(m)
        self.mute_btn.setText("Sesi aç" if m else "Sessiz")

    def on_volume(self, v):
        self.audio_out.setVolume(v / 100.0)
        save_field(self.d["id"], "volume", v)

    def on_media_status(self, st):
        if st == self._QMediaPlayer.MediaStatus.EndOfMedia:
            self.player.setPosition(0)       # parça bitince baştan çal
            self.player.play()

    # --- kapatma
    def shutdown(self):
        if self.timer is not None:
            self.timer.stop()
        if self.movie is not None:
            self.movie.stop()
        if self.player is not None:
            self.player.stop()

    # --- çizim ve fare
    def paintEvent(self, e):
        p = QPainter(self)
        try:
            frame = self.movie.currentPixmap() if self.movie is not None else None
            self.renderer.paint(p, QRectF(self.rect()), 1.0, self.devicePixelRatioF(),
                                {"now": datetime.now(), "frame": frame, "todo_offset": self.todo_offset})
        except Exception:
            traceback.print_exc()
        finally:
            p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press = e.globalPosition().toPoint()
            self._press_off = self._press - self.frameGeometry().topLeft()
            self._moved = False
            self._target = self.todo_target(e.position())
            e.accept()

    def mouseMoveEvent(self, e):
        if self._press is not None and (e.buttons() & Qt.LeftButton):
            gp = e.globalPosition().toPoint()
            if not self._moved and (gp - self._press).manhattanLength() >= 4:
                self._moved = True           # küçük titremeler tıklamayı bozmasın
            if self._moved:
                self.move(gp - self._press_off)

    def mouseReleaseEvent(self, e):
        if self._press is None or e.button() != Qt.LeftButton:
            return
        moved, target = self._moved, self._target
        self._press = None
        self._target = None
        self._moved = False
        if moved:
            save_field(self.d["id"], "pos", [self.x(), self.y()])
            self.send_back()
        elif target is not None:
            self.todo_click(target)

    def wheelEvent(self, e):
        if self.d["kind"] == "todo":
            self.todo_offset += -1 if e.angleDelta().y() > 0 else 1
            self.clamp_offset()
            self.update()
            e.accept()

    # --- yapılacaklar
    def todo_geometry(self):
        outer, inner, ipath = shape_geometry(self.d, QRectF(self.rect()), 1.0)
        return todo_metrics(inner, self.d, 1.0)

    def todo_target(self, pos):
        """Tıklanan nokta: ("add", None), ("item", sıra) ya da None."""
        if self.d["kind"] != "todo":
            return None
        area, head, plus, lst, row_h, visible, px = self.todo_geometry()
        if plus.contains(pos):
            return ("add", None)
        if lst.contains(pos):
            idx = self.todo_offset + int((pos.y() - lst.y()) // row_h)
            if 0 <= idx < len(self.d["todos"]) and idx < self.todo_offset + visible:
                return ("item", idx)
        return None

    def todo_save(self):
        save_field(self.d["id"], "todos", self.d["todos"])
        self.update()

    def clamp_offset(self, to_end=False):
        visible = self.todo_geometry()[5]
        max_off = max(0, len(self.d["todos"]) - visible)
        self.todo_offset = max_off if to_end else max(0, min(self.todo_offset, max_off))

    def todo_click(self, target):
        kind, idx = target
        if kind == "add":
            self.todo_add()
        else:
            t = self.d["todos"][idx]
            t["done"] = not t.get("done")
            self.todo_save()

    def todo_add(self):
        text = ask_text(self, "Yeni görev")
        if text:
            self.d["todos"].append({"text": text, "done": False})
            self.clamp_offset(to_end=True)
            self.todo_save()

    def todo_edit(self, idx):
        if 0 <= idx < len(self.d["todos"]):
            text = ask_text(self, "Görevi düzenle", self.d["todos"][idx]["text"], "Kaydet")
            if text:
                self.d["todos"][idx]["text"] = text
                self.todo_save()

    def todo_delete(self, idx):
        if 0 <= idx < len(self.d["todos"]):
            del self.d["todos"][idx]
            self.clamp_offset()
            self.todo_save()

    def todo_clear_done(self):
        self.d["todos"] = [t for t in self.d["todos"] if not t.get("done")]
        self.clamp_offset()
        self.todo_save()

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        acts = {}
        if self.d["kind"] == "todo":
            target = self.todo_target(QPointF(e.pos()))
            if target is not None and target[0] == "item":
                acts[menu.addAction("Görevi düzenle")] = lambda i=target[1]: self.todo_edit(i)
                acts[menu.addAction("Görevi sil")] = lambda i=target[1]: self.todo_delete(i)
                menu.addSeparator()
            acts[menu.addAction("Yeni görev ekle")] = self.todo_add
            acts[menu.addAction("Tamamlananları temizle")] = self.todo_clear_done
            menu.addSeparator()
        acts[menu.addAction("Gadget Oluşturucu'yu aç")] = self.controller.show_manager
        acts[menu.addAction("Masaüstünden kaldır")] = lambda: self.controller.close_gadget(self.d["id"])
        chosen = menu.exec(e.globalPos())
        if chosen is not None and chosen in acts:
            QTimer.singleShot(0, acts[chosen])      # menü kapandıktan sonra çalıştır


# ---------------------------------------------------------------- Denetleyici (tek süreç, tepsi simgesi)
class Controller(QObject):
    changed = Signal()

    def __init__(self, app, background):
        super().__init__()
        self.app = app
        self.windows = {}
        self.manager = None
        app.setQuitOnLastWindowClosed(False)

        icon_file = resource_path("assets/icon.ico")
        self.icon = QIcon(icon_file) if os.path.exists(icon_file) else QIcon()

        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("Masaüstü Gadget Oluşturucu")
        self.tray_menu = QMenu()
        self.tray_menu.addAction("Gadget Oluşturucu'yu aç").triggered.connect(self.show_manager)
        self.tray_menu.addAction("Gadget'ları öne getir (yerleştirmek için)").triggered.connect(self.raise_all)
        self.tray_menu.addSeparator()
        self.tray_menu.addAction("Çıkış").triggered.connect(self.quit)
        self.tray.setContextMenu(self.tray_menu)
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

        self.server = QLocalServer(self)
        QLocalServer.removeServer(SERVER_NAME)
        self.server.listen(SERVER_NAME)
        self.server.newConnection.connect(self.on_connection)

        for d in load_all():
            if d.get("active"):
                self.open_gadget(d, persist=False)

        if background:
            QTimer.singleShot(0, self.maybe_quit)
        else:
            self.show_manager()

    # --- tek kopya
    def on_connection(self):
        sock = self.server.nextPendingConnection()
        if sock is None:
            return

        def read(s=sock):
            if bytes(s.readAll()).startswith(b"show"):
                self.show_manager()

        sock.readyRead.connect(read)
        sock.disconnected.connect(sock.deleteLater)

    def on_tray(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_manager()

    # --- yönetim penceresi
    def show_manager(self):
        if self.manager is None:
            self.manager = MainWindow(self)
            self.manager.setWindowIcon(self.icon)
            self.manager.show()
        self.manager.showNormal()
        self.manager.raise_()
        self.manager.activateWindow()

    def manager_closing(self):
        self.manager = None
        QTimer.singleShot(0, self.after_manager_closed)

    def after_manager_closed(self):
        load_pix.cache_clear()          # belleği boşalt
        self.maybe_quit()

    def maybe_quit(self):
        if not self.windows and self.manager is None:
            self.quit()

    # --- gadget'lar
    def is_open(self, gid):
        return gid in self.windows

    def open_gadget(self, d, persist=True, bring_front=False):
        gid = d["id"]
        if gid in self.windows:
            return
        try:
            w = GadgetWindow(d, self)
        except Exception:
            traceback.print_exc()
            return
        self.windows[gid] = w
        w.show_gadget(bring_front)
        if persist:
            save_field(gid, "active", True)
        self.changed.emit()

    def close_gadget(self, gid, persist=True):
        w = self.windows.pop(gid, None)
        if w is not None:
            w.shutdown()
            w.close()
            w.deleteLater()
        if persist:
            save_field(gid, "active", False)
        self.changed.emit()
        QTimer.singleShot(0, self.maybe_quit)

    def toggle(self, gid):
        if gid in self.windows:
            self.close_gadget(gid)
        else:
            d = read_gadget(gid)
            if d:
                self.open_gadget(d, bring_front=True)

    def refresh_gadget(self, gid):
        """Düzenleme kaydedilince masaüstündeki gadget'ı yeni haliyle yeniden açar."""
        if gid not in self.windows:
            return
        old = self.windows.pop(gid)
        old.shutdown()
        old.close()
        old.deleteLater()
        d = read_gadget(gid)
        if d:
            self.open_gadget(d, persist=False, bring_front=True)

    def raise_all(self):
        for w in self.windows.values():
            w.bring_front()
        QTimer.singleShot(8000, self.lower_all)

    def lower_all(self):
        for w in self.windows.values():
            w.send_back()

    def quit(self):
        for w in list(self.windows.values()):
            w.shutdown()
        self.windows.clear()
        self.tray.hide()
        self.app.quit()


# ---------------------------------------------------------------- Giriş
def load_fonts():
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for f in list(FONT_DIR.glob("*.ttf")) + list(FONT_DIR.glob("*.otf")):
        QFontDatabase.addApplicationFont(str(f))


def notify_running(message):
    """Zaten çalışan bir kopya varsa ona haber verir ve True döndürür."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(message)
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("DesktopGadgetMaker.App")
        except Exception:
            pass
    background = "--background" in sys.argv
    app = QApplication(sys.argv)
    if notify_running(b"ping" if background else b"show"):
        return 0
    app.setApplicationName("Masaüstü Gadget Oluşturucu")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    load_fonts()
    FAMILIES.update(QFontDatabase.families())
    controller = Controller(app, background)
    code = app.exec()
    del controller
    return code


if __name__ == "__main__":
    sys.exit(main())
