"""Native Qt console. All quota and approval data is rendered as plain text."""

import json
import math
import os
import re
import subprocess
import sys
import time

from pathlib import Path
from PySide6.QtCore import Qt, QSize, QTimer, QRectF
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QPainterPath,
    QIcon,
    QPixmap,
    QIntValidator,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QLineEdit,
    QComboBox,
    QStackedWidget,
    QMessageBox,
    QPlainTextEdit,
    QSizePolicy,
    QProgressBar,
)
import consent
import pastas
import control_center as center

INK = "#f4f5fa"
DIM = "#a2a7b8"
IRIS = "#b3a2ff"
MINT = "#57ddc1"
BLUE = "#73b5ff"
AMBER = "#ffc27a"
PATHS = {
    "mark": "M3 7L12 2L21 7L12 12Z M3 12L12 17L21 12 M3 17L12 22L21 17",
    "gallery": "M3 4h18v16H3z M3 16l6-6 5 5 3-3 4 4 M15 8h1",
    "home": "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    "chart": "M3 20h18 M5 16v-5 M12 16V4 M19 16V8",
    "sliders": "M3 6h4m4 0h10M3 12h11m4 0h3M3 18h6m4 0h8 M7 4h4v4H7zM14 10h4v4h-4zM9 16h4v4H9z",
    "folder": "M2 6q0-2 2-2h6l2 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z",
    "refresh": "M21 4v6h-6 M3 20v-6h6 M20 10a8.2 8.2 0 0 0-15-3M4 14a8.2 8.2 0 0 0 15 3",
    "guard": "M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6Z M8 12l3 3 5-6",
    "arrow": "M4 12h16m-6-6 6 6-6 6",
    "check": "M4 12l5 5L20 6",
    "edit": "M4 16L16 4Q18 2 20 4Q22 6 20 8L8 20L3 21Z M14 6L18 10",
    "clock": "M12 3a9 9 0 1 0 .01 0M12 7v5l4 2",
}
STYLE = """
QWidget {background:transparent;color:#f2f3f8;font-family:'Segoe UI';font-size:14px;}
#root {background:#101116;}
#rail {background:#16171f;border-right:1px solid #2a2b35;}
#block {background:#1b1d26;border:1px solid #2c2f3b;border-radius:15px;}
#rule {background:#2c2f39;}
QPushButton {background:#232530;border:1px solid #363948;border-radius:9px;padding:9px 16px;font-weight:600;}
QPushButton:hover {background:#303344;}
QPushButton:pressed {background:#3d4054;}
QPushButton:focus,QComboBox:focus,QLineEdit:focus {border:1px solid #ab99ff;}
QPushButton:disabled {color:#999aaa;background:#2c2d38;}
QPushButton#cta {background:#b8a6ff;color:#19122f;border:1px solid #c3b2ff;}
QPushButton#cta:hover {background:#cebeff;}
QPushButton#cta:pressed {background:#9d84f5;}
QPushButton#link {color:#bcaaff;background:transparent;border:none;padding:6px;}
QPushButton#link:hover {background:#342d48;}
QPushButton#nav {text-align:left;background:transparent;color:#b0b4c5;border:none;padding:12px 13px;font-weight:500;}
QPushButton#nav:hover {background:#232530;color:white;}
QPushButton#nav:checked {background:#312b48;color:#cabbff;font-weight:600;}
QLineEdit,QPlainTextEdit,QComboBox {background:#12141c;border:1px solid #373947;border-radius:8px;padding:8px 12px;selection-background-color:#55438d;}
QComboBox QAbstractItemView {background:#222430;color:white;selection-background-color:#4b3d76;outline:0;}

QScrollArea {border:none;}
QScrollBar:vertical {background:transparent;width:9px;}
QScrollBar::handle:vertical {background:#434656;min-height:26px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QMessageBox {background:#191b24;}
QToolTip {background:#262938;color:white;border:1px solid #494c5e;padding:5px;}
"""
DEFAULT_NAME = "olha eu aquikkkkk"
LEGACY = "Google Flow - Central de controle"
REPO = "https://github.com/hadukemvv-ux/skill-google-flow"


def valid_name(value):
    v = value.strip()
    if (
        not v
        or len(v) > 55
        or v.endswith(".")
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', v)
        or re.fullmatch(
            r"(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])", v.split(".")[0].strip()
        )
    ):
        raise ValueError("Escolha um nome válido no Windows, com até 55 caracteres.")
    return v


def preference():
    try:
        d = json.loads(
            consent.DB.with_name("central-prefs.json").read_text(encoding="utf8")
        )
        return valid_name(d["name"]), bool(d["linked"])
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        return DEFAULT_NAME, False


def remember(name, linked):
    path = consent.DB.with_name("central-prefs.json")
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(
        json.dumps(dict(name=valid_name(name), linked=linked)), encoding="utf8"
    )
    tmp.replace(path)


def star():
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtCore import QUrl

    QDesktopServices.openUrl(QUrl(REPO))


def shortcut_dialog(name):
    prompt = QMessageBox()
    prompt.setStyleSheet(STYLE)
    prompt.setWindowTitle("Flow MCP  •  Instalação concluída")
    prompt.setWindowIcon(icon("mark"))
    prompt.setIconPixmap(icon("mark").pixmap(64, 64))
    prompt.setTextFormat(Qt.PlainText)
    prompt.setText(f"Criar o atalho “{name}” na Área de Trabalho?")
    prompt.setInformativeText(
        "Você pode trocar o nome e a imagem clicando no nome ou na foto. Sem atalho, peça à LLM “Abra a central do Google Flow” ou use o comando panel do instalador."
    )
    yes = prompt.addButton("Criar atalho", QMessageBox.AcceptRole)
    no = prompt.addButton("Agora não", QMessageBox.RejectRole)
    prompt.setDefaultButton(no)
    prompt.exec()
    return prompt.clickedButton() == yes


def friendly(details):
    if not isinstance(details, dict):
        return json.dumps(details, ensure_ascii=False, default=str)
    parts = []
    for k, v in details.items():
        if k == "pedidos" and isinstance(v, list):
            parts.extend(
                f"Pedido {j}    /    " + friendly(item) for j, item in enumerate(v, 1)
            )
        elif isinstance(v, dict) and k == "pedido":
            parts.append(friendly(v))
        else:
            text = (
                v
                if isinstance(v, str)
                else json.dumps(v, ensure_ascii=False, default=str)
            )
            parts.append(k.replace("_", " ").capitalize() + "    " + text)
    return "\n".join(parts)


def avatar_icon(avatar):
    side = min(avatar.width(), avatar.height())
    square = avatar.copy(
        (avatar.width() - side) // 2, (avatar.height() - side) // 2, side, side
    )
    canvas = QPixmap(512, 512)
    canvas.fill(Qt.transparent)
    p = QPainter(canvas)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    mask = QPainterPath()
    mask.addEllipse(QRectF(1, 1, 510, 510))
    p.setClipPath(mask)
    p.drawPixmap(0, 0, 512, 512, square)
    p.end()
    return QIcon(canvas)


def icon(key, color=IRIS):
    if key == "mark":
        for filename in ["central-custom.png", "central-avatar.jpg"]:
            avatar = QPixmap()
            path = consent.DB.with_name(filename)
            if path.is_file():
                avatar.loadFromData(path.read_bytes())
            if not avatar.isNull():
                return avatar_icon(avatar)
    img = QPixmap(256, 256)
    img.fill(Qt.transparent)
    painter = QPainter(img)
    QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[key]}" stroke="{color}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round" fill="none"/></svg>'.encode()
    ).render(painter)
    painter.end()
    return QIcon(img)


def layout(parent, h=False, gap=10, pad=0):
    box = (QHBoxLayout if h else QVBoxLayout)(parent)
    box.setContentsMargins(*((pad,) * 4 if isinstance(pad, int) else pad))
    box.setSpacing(gap)
    return box


def group(box, h=False, gap=10, pad=0, kind="", stretch=0):
    frame = QFrame()
    frame.setObjectName(kind)
    box.addWidget(frame, stretch)
    return layout(frame, h, gap, pad)


def label(box, text, size=14, color=INK, weight=400, stretch=0, wrap=False):
    w = QLabel()
    w.setTextFormat(Qt.PlainText)
    w.setText(str(text))
    w.setStyleSheet(f"font-size:{size}px;color:{color};font-weight:{weight}")
    w.setWordWrap(wrap)
    if stretch:
        w.setMinimumWidth(0)
        w.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    box.addWidget(w, stretch)
    return w


def button(box, text, action, kind="", glyph=None):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(kind)
    if glyph:
        b.setIcon(icon(glyph, "#231943" if kind == "cta" else DIM))
        b.setIconSize(QSize(18, 18))
    b.clicked.connect(lambda: action())
    box.addWidget(b)
    return b


def rule(box):
    f = QFrame()
    f.setObjectName("rule")
    f.setFixedHeight(1)
    box.addWidget(f)


def scroll(box):
    s = QScrollArea()
    s.setWidgetResizable(True)
    w = QWidget()
    s.setWidget(w)
    box.addWidget(s, 1)
    return layout(w, pad=(0, 0, 8, 0))


def wipe(box):
    while box.count():
        child = box.takeAt(0)
        if child.widget():
            child.widget().hide()
            child.widget().deleteLater()


def meter(box, n, color=IRIS):
    bar = QProgressBar()
    bar.setRange(0, 10000)
    bar.setValue(round(min(100, max(0, n)) * 100))
    bar.setTextVisible(False)
    bar.setFixedHeight(7)
    bar.setStyleSheet(
        "QProgressBar{background:#343745;border:none;border-radius:3px} QProgressBar::chunk{background:"
        + color
        + ";border-radius:3px}"
    )
    box.addWidget(bar, 1)


def nice(key):
    return {
        "Labs flow_music": "Flow Music",
        "Labs stitch": "Stitch",
        "Labs pomelli": "Pomelli",
        "Labs notebooklm": "NotebookLM",
        "Studio": "AI Studio",
        "API gemini_tts": "API · Gemini TTS",
        "API video_watch": "API · Video Watch",
        "API gemini_transcribe": "API · Legendas",
        "YouTube": "YouTube · publicar",
        pastas.NO_PROJECT: "Sem projeto",
    }.get(key, key)


class Surface(QWidget):
    """Decorative linework, distinct from the labelled progress meters."""

    def __init__(self, index):
        super().__init__()
        self.i = index
        self.setMinimumHeight(146)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setBrush(QColor(["#27223d", "#182d30", "#1b283e"][self.i]))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(self.rect()), 16, 16)
        p.setBrush(Qt.NoBrush)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 16, 16)
        p.setClipPath(clip)
        for j in range(19):
            c = QColor([IRIS, MINT, BLUE][self.i])
            c.setAlpha(58 + j * 6)
            p.setPen(QPen(c, 1.1))
            path = QPainterPath()
            path.moveTo(w - 125 + j * 2, h + 6)
            if self.i == 0:
                path.cubicTo(
                    w - 36, h - 12 - j * 4, w - 100 + j * 4, 36, w + 10, 24 + j * 3
                )
            elif self.i == 1:
                path.cubicTo(w - 48, 154 - j * 8, w - 52, 58 + j * 6, w + 8, 12 + j * 3)
            else:
                path.cubicTo(
                    w - 57 - j,
                    129 - j * 5,
                    w - 36 + j * 3,
                    95 - j * 4,
                    w + 4,
                    75 - j * 4,
                )
            p.drawPath(path)
        p.end()


class GitHubStar(QPushButton):
    """Standalone link, separate from profile editing and all approvals."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(58, 58)
        self.setAccessibleName("Dar uma estrela no GitHub")
        self.setToolTip("Gostou? Dê uma estrela no GitHub")
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(star)
        self.phase = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)

    def showEvent(self, event):
        super().showEvent(event)
        self.timer.start(40)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def animate(self):
        self.phase = (self.phase + 1) % 75
        self.update()

    def paintEvent(self, event):
        from PySide6.QtGui import QRadialGradient

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pulse = (1 - math.cos(math.tau * self.phase / 75)) / 2
        if self.underMouse():
            pulse = 1
        p.translate(29, 29)
        p.scale(1.78, 1.78)
        halo = QRadialGradient(0, 0, 16)
        halo.setColorAt(0, QColor(255, 186, 36, int(75 + 105 * pulse)))
        halo.setColorAt(1, QColor(255, 170, 15, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QRectF(-20, -20, 40, 40))
        p.setPen(QPen(QColor("#ffec9a"), 1.1))
        p.setBrush(QColor(255, int(186 + 34 * pulse), 65))
        path = QPainterPath()
        for j in range(10):
            angle = j * math.pi / 5 - math.pi / 2
            r = (9 if self.isDown() else 11.5 + 1.2 * pulse) * (0.49 if j % 2 else 1)
            (path.lineTo if j else path.moveTo)(
                r * math.cos(angle), r * math.sin(angle)
            )
        path.closeSubpath()
        p.drawPath(path)
        p.setPen(
            QPen(
                QColor(255, 241, 182, int(60 + 190 * pulse)),
                1.3,
                Qt.SolidLine,
                Qt.RoundCap,
            )
        )
        p.drawLine(9, -11, 13, -11)
        p.drawLine(11, -13, 11, -9)
        if self.hasFocus():
            p.setPen(QPen(QColor(IRIS), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-15, -15, 30, 30), 9, 9)
        p.end()


class Console(QWidget):
    def __init__(self, data=None, project=None):
        super().__init__()
        self.setObjectName("root")
        self.setWindowTitle("Google Flow MCP • Central de controle")
        self.setWindowIcon(icon("mark"))
        self.setStyleSheet(STYLE)
        geo = QApplication.primaryScreen().availableGeometry()
        # Allow for the native title bar and respect logical pixels at any DPI.
        area = geo.width() * geo.height() * 0.294
        height = max(
            320 if data else 420,
            min(650, int((area / (2.4 if data else 1.9)) ** 0.5) - 16),
        )
        width = min(int(area / (height + 32)), int(geo.width() * 0.92))
        if data:
            width = round(width * 0.85)
            height = min(round((height + 32) * 1.20) - 32, geo.height() - 48)
        self.resize(width, height)
        self.data = data
        self.project = data["project"] if data else project or pastas.project()
        self.current = -1
        self.proc = None
        self.nav = []
        self.fields = []
        self.read_cache()
        main = layout(self, True, 0)
        rail = group(main, pad=(16, 10, 16, 10), kind="rail", gap=6)
        rail.parentWidget().setFixedWidth(234)
        header = group(rail, True, 2)
        self.profile = QPushButton()
        self.profile.setObjectName("profile")
        self.profile.setStyleSheet(
            "QPushButton#profile{background:transparent;border:none;padding:0px;} QPushButton#profile:hover,QPushButton#profile:focus,QPushButton#profile:checked{background:#312b48;}"
        )
        self.profile.setMinimumHeight(58)
        self.profile.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        header.addWidget(self.profile, 1)
        brand = layout(self.profile, True, 8, (4, 5, 3, 5))
        self.logo = label(brand, "")
        self.logo.setPixmap(icon("mark").pixmap(42, 42))
        self.brand = label(brand, preference()[0], 14, INK, 700, 1, True)
        for child in (self.brand, self.logo):
            child.setAttribute(Qt.WA_TransparentForMouseEvents)
        if not data:
            self.profile.setCheckable(True)
            self.profile.setCursor(Qt.PointingHandCursor)
            self.profile.setToolTip("Personalizar nome e imagem")
            self.profile.setAccessibleName("Personalizar nome e imagem")
            self.profile.clicked.connect(lambda: self.go(5))
            self.github = GitHubStar()
            header.addWidget(self.github)
        else:
            self.profile.setEnabled(False)
        self.setWindowTitle(preference()[0] + " • Central de controle")
        rail.addSpacing(6)
        label(rail, "   CENTRAL DE CONTROLE", 11, DIM, 600)
        rail.addSpacing(6)
        self.pages = (
            [
                ("Visão geral", "home"),
                ("Consumo real", "chart"),
                ("Limites locais", "sliders"),
                ("Projetos", "folder"),
                ("Minhas criações", "gallery"),
                ("Personalizar", "edit"),
            ]
            if not data
            else [
                ("Revisar lote" if data["batch"] else "Revisar envio", "guard"),
                ("Consumo real", "chart"),
            ]
        )
        for i, (name, key) in enumerate(self.pages[:5]):
            b = button(rail, "  " + name, lambda i=i: self.go(i), "nav", key)
            b.setCheckable(True)
            self.nav.append(b)
        rail.addStretch()
        rule(rail)
        rail.addSpacing(9)
        label(rail, "  PROJETO", 11, DIM, 600)
        self.project_label = label(
            rail, "  " + nice(self.project), 14, INK, 600, wrap=True
        )
        rail.addSpacing(2)

        if data:
            rail.parentWidget().hide()
        right = group(main, gap=6, pad=(16, 9, 16, 9), stretch=1)
        top = group(right, True)
        self.heading = label(top, "", 22, INK, 650, 1)
        self.stamp = label(top, "", 12, DIM)
        if not data:
            self.refresh_btn = button(top, "  Atualizar", self.refresh, "", "refresh")
        else:
            self.switch = button(top, "Consumo real", lambda: self.go(1 - self.current))
            self.seconds = consent.WINDOW_S
            self.deadline = time.monotonic() + consent.WINDOW_S
            self.warnings = [120, 30]
            # A request hidden behind other windows expires without being seen.
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            self.timer = QTimer(self)
            self.timer.timeout.connect(self.tick)
            self.timer.start(1000)
            self.tick()
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        self.pages_box = []
        for _ in self.pages:
            w = QWidget()
            self.stack.addWidget(w)
            self.pages_box.append(layout(w, gap=6 if data else 12))
        if not data:
            self.overview()
        self.remote()
        self.editor(0 if data else 2)
        if not data:
            self.editor(3)
            self.personal()
            from gallery import Gallery

            self.gallery = Gallery(self)
            self.pages_box[4].addWidget(self.gallery)
        self.go(0)

    def tick(self):
        # Clock based: a busy computer delays the timer, not the deadline.
        self.seconds = max(0, math.ceil(self.deadline - time.monotonic()))
        self.stamp.setText(f"Expira em {self.seconds // 60:02}:{self.seconds % 60:02}")
        if self.seconds == 0:
            self.timer.stop()
            print(json.dumps({"status": "expirou"}), flush=True)
            QApplication.closeAllWindows()
            QApplication.exit()
        elif self.warnings and self.seconds <= self.warnings[0]:
            self.warnings = [w for w in self.warnings if w < self.seconds]
            self.stamp.setStyleSheet("color:#ffb454;font-weight:700")
            self.call_attention()

    def call_attention(self):
        """Taskbar flash and sound. Does not take the keyboard from what the person is typing."""
        if self.isMinimized():
            self.setAttribute(Qt.WA_ShowWithoutActivating, True)
            self.showNormal()
        self.raise_()
        QApplication.alert(self, 0)
        QApplication.beep()

    def go(self, i):
        self.current = i
        if self.data:
            self.switch.setText("Voltar ao pedido" if i else "Consumo real")
        if not self.data:
            self.profile.setChecked(i == 5)
            if i == 4 and not self.gallery.loaded:
                self.gallery.reload()
        for n, b in enumerate(self.nav):
            b.setChecked(i == n)
            b.setIcon(icon(self.pages[n][1], IRIS if i == n else DIM))
        self.heading.setText(self.pages[i][0])
        self.stack.setCurrentIndex(i)
        if not self.data:
            self.stamp.setText(
                "Leitura de " + self.when if i <= 1 else "Salvo neste computador"
            )

    def read_cache(self):
        try:
            self.when, self.metrics = json.loads(
                center.cache_path().read_text(encoding="utf8")
            )
        except (ValueError, OSError):
            self.when, self.metrics = "data indisponível", []

    def overview(self):
        wipe(self.pages_box[0])
        page = scroll(self.pages_box[0])
        page.setSpacing(16)
        cards = group(page, True, 14)
        stats = dict((k, v) for k, v, n in self.metrics)
        rows = consent.listing(
            {("mes", k): 0 for k in [consent.TOTAL, *consent.SERVICES]}
        )
        for i, (title, val, sub) in enumerate(
            [
                ("Google Flow", stats.get("Flow • créditos"), "créditos disponíveis"),
                (
                    "Flow Music",
                    stats.get("Flow Music • créditos"),
                    "créditos disponíveis",
                ),
                (
                    "Envios no mês",
                    rows[0]["used"],
                    "de " + str(rows[0]["cap"]) + " permitidos"
                    if rows[0]["cap"] is not None
                    else "sem teto definido",
                ),
            ]
        ):
            bg = Surface(i)
            cards.addWidget(bg, 1)
            card = layout(bg, gap=0, pad=(20, 17, 0, 18))
            label(card, title, 15, [IRIS, MINT, BLUE][i], 600)
            card.addStretch()
            text = f"{int(val):,}".replace(",", ".") if str(val).isdigit() else "—"
            label(card, text, 35, INK, 650)
            label(card, sub, 13, "#c4c7d7")
        box = group(page, gap=12, pad=(22, 14, 22, 17), kind="block")
        line = group(box, True)
        label(line, "Uso nos serviços", 18, INK, 600, 1)
        button(line, "Ver consumo real   →", lambda: self.go(1), "link")
        rule(box)
        values = [(k, v, n) for k, v, n in self.metrics if isinstance(n, (float, int))]
        for name, v, n in values[:5]:
            row = group(box, True, 16)
            label(
                row,
                name.replace(" • uso ", "  /  ").replace(" • ", "  /  "),
                14,
                INK,
                500,
            ).setFixedWidth(195)
            color = (
                AMBER
                if n >= 80
                else BLUE
                if "Notebook" in name
                else MINT
                if "Stitch" in name
                else IRIS
            )
            meter(row, n, color)
            detail = re.sub("[░█]+", "", v).strip().split("  ")[0]
            if "/100" in detail:
                detail = f"{n:g}%"
            label(row, detail, 14, INK, 600).setFixedWidth(86)
            row.parentWidget().setToolTip(v)
        if not values:
            label(box, "Atualize para consultar as cotas disponíveis.", 14, DIM)
        local = group(page, gap=12, pad=(22, 13, 22, 16), kind="block")
        head = group(local, True)
        label(head, "Reservas mensais", 18, INK, 600, 1)
        button(head, "Editar limites   →", lambda: self.go(2), "link")
        rule(local)
        configured = [r for r in rows[1:] if r["cap"] is not None]
        for r in sorted(configured, key=lambda r: -r["used"])[:3]:
            row = group(local, True, 16)
            label(row, nice(r["key"]), 14, INK, 500).setFixedWidth(195)
            meter(row, 100 * r["used"] / r["cap"] if r["cap"] else 0, BLUE)
            label(row, f"{r['used']} / {r['cap']}", 14, INK, 600).setFixedWidth(86)
        if not configured:
            label(
                local,
                "Configure os limites de cada serviço em Limites locais.",
                14,
                DIM,
            )
        label(
            page,
            "As reservas registram tentativas no MCP. O consumo real vem de cada serviço.",
            13,
            DIM,
            wrap=True,
        )
        page.addStretch()

    def remote(self):
        page = self.pages_box[1]
        if self.data:
            label(page, "Leitura de " + self.when, 13, DIM)
        results = scroll(page)
        results.setSpacing(16)
        values = {key: (value, pct) for key, value, pct in self.metrics}
        balances = group(results, True, 14)
        for i, name in enumerate(("Flow", "Flow Music")):
            raw, _ = values.get(name + " • créditos", ("", None))
            value = f"{int(raw):,}".replace(",", ".") if raw.isdigit() else "—"
            bg = Surface(i)
            balances.addWidget(bg, 1)
            card = layout(bg, gap=0, pad=(22, 16, 0, 18))
            label(card, "Google Flow" if not i else name, 15, (IRIS, MINT)[i], 600)
            card.addStretch()
            label(card, value, 34, INK, 650)
            label(
                card,
                "créditos disponíveis" if raw.isdigit() else "saldo indisponível",
                13,
                DIM,
            )

        box = group(results, gap=16, pad=22, kind="block")
        label(box, "Uso da cota", 18, INK, 600)
        for service, color, windows in [
            ("Gemini", IRIS, [("uso 5h", "5 horas"), ("uso semana", "Semana")]),
            ("Stitch", MINT, [("uso diário", "Hoje")]),
            ("NotebookLM", BLUE, [("atual", "Atual"), ("semanal", "Semana")]),
        ]:
            rule(box)
            line = group(box, True, 14)
            label(line, service, 15, INK, 600).setFixedWidth(128)
            tracks = group(line, gap=12, stretch=1)
            for key, title in windows:
                raw, pct = values.get(service + " • " + key, ("", None))
                row = group(tracks, True, 14)
                label(row, title, 13, DIM).setFixedWidth(68)
                if not isinstance(pct, (int, float)):
                    label(row, "Indisponível", 13, DIM, 1)
                    continue
                meter(row, pct, AMBER if pct >= 80 else color)
                amount = (
                    re.sub("[░█]+", "", raw).strip()
                    if service == "Stitch"
                    else f"{pct:g}%"
                )
                label(row, amount, 14, INK, 600).setFixedWidth(76)
                row.parentWidget().setToolTip(raw)
        results.addStretch()

    def refresh(self):
        if self.current == 4:
            self.gallery.reload()
            return
        if self.proc:
            return
        self.refresh_btn.setDisabled(True)
        self.refresh_btn.setText("  Consultando…")
        self.proc = subprocess.Popen(
            [sys.executable, "-B", center.__file__, "--refresh"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        self.poll()

    def poll(self):
        if self.proc.poll() is None:
            QTimer.singleShot(500, self.poll)
            return
        if self.proc.returncode:
            self.alert(
                "Consulta indisponível",
                "Dados anteriores mantidos. Confira o acesso ao Edge.",
            )
        else:
            self.read_cache()
            self.overview()
            wipe(self.pages_box[1])
            self.remote()
            self.go(self.current)
        self.proc = None
        self.refresh_btn.setText("  Atualizar")
        self.refresh_btn.setEnabled(True)

    def personal(self):
        page = scroll(self.pages_box[5])
        box = group(page, gap=15, pad=22, kind="block")
        label(box, "Identidade da central", 18, INK, 600)
        label(box, "O nome e a imagem ficam neste computador.", 14, DIM)
        row = group(box, True, 16)
        preview = label(row, "")
        preview.setPixmap(icon("mark").pixmap(76, 76))
        name = QLineEdit(preference()[0])
        name.setMaxLength(55)
        row.addWidget(name, 1)
        chosen = []

        def pick():
            from PySide6.QtWidgets import QFileDialog

            path, _ = QFileDialog.getOpenFileName(
                self,
                "Escolher imagem",
                "",
                "Imagens (*.png *.jpg *.jpeg *.webp *.ico *.bmp)",
            )
            if not path:
                return
            img = QPixmap(path)
            if img.isNull():
                self.alert("Imagem inválida", "Escolha um arquivo de imagem válido.")
                return
            chosen[:] = [img]
            preview.setPixmap(avatar_icon(img).pixmap(76, 76))

        button(row, "Trocar imagem", pick)
        tip = label(
            box,
            "A foto aparece na central, na barra de tarefas e no atalho. Você pode adicionar o atalho mesmo após recusar na instalação.",
            13,
            DIM,
            wrap=True,
        )
        controls = group(box, True)
        controls.addStretch()

        def save(create=False):
            try:
                new = valid_name(name.text())
                old, linked = preference()
                if create and not shortcut_dialog(new):
                    return
                if create or linked:
                    install_shortcut(
                        "yes",
                        newname=new,
                        oldname=old,
                        custom=avatar_icon(chosen[0]) if chosen else None,
                        create=create,
                    )
                if chosen:
                    target = consent.DB.with_name("central-custom.png")
                    tmp = target.with_suffix(".tmp")
                    if not chosen[0].save(str(tmp), "PNG"):
                        raise OSError()
                    tmp.replace(target)
                remember(new, linked or create)
                self.logo.setPixmap(icon("mark").pixmap(42, 42))
                QApplication.instance().setWindowIcon(icon("mark"))
                self.setWindowIcon(icon("mark"))
                self.setWindowTitle(new + " • Central de controle")
                self.brand.setText(new)
                tip.setText(
                    "Atalho salvo na Área de Trabalho."
                    if create
                    else "Alterações salvas neste computador."
                )
            except ValueError as e:
                self.alert("Nome inválido", str(e))
            except (OSError, subprocess.SubprocessError):
                self.alert(
                    "Não foi possível salvar",
                    "Confira o nome, as permissões e se já existe outro atalho com esse nome.",
                )

        button(controls, "Adicionar à Área de Trabalho…", lambda: save(True))
        button(controls, "Salvar alterações", save, "cta", "check")
        page.addStretch()

    def alert(self, title, msg, confirm=False):
        dialog = QMessageBox(self)
        dialog.setTextFormat(Qt.PlainText)
        dialog.setWindowTitle(title)
        dialog.setText(msg)
        if confirm:
            ok = dialog.addButton("Confirmar", QMessageBox.AcceptRole)
            cancel = dialog.addButton("Cancelar", QMessageBox.RejectRole)
            dialog.setDefaultButton(cancel)
            dialog.exec()
            return dialog.clickedButton() == ok
        dialog.exec()

    def editor(self, index):
        data = self.data
        page = self.pages_box[index]
        project_mode = index == 3
        box = scroll(page)
        if data:
            label(
                box,
                f"{nice(data['pool'])}   /   {data['quantity']} envio(s)   /   {nice(self.project)}",
                16,
                IRIS,
                600,
                wrap=True,
            )
            details = QPlainTextEdit()
            details.setReadOnly(True)
            details.setPlainText(friendly(data["details"]))
            details.setMinimumHeight(92)
            details.setMaximumHeight(max(106, min(190, self.height() - 268)))
            box.addWidget(details)
        else:
            label(
                box,
                "O orçamento mensal reúne os envios de todos os serviços neste projeto."
                if project_mode
                else "Escolha um serviço para ajustar os limites diários e mensais de envios.",
                14,
                DIM,
                wrap=True,
            )
            picker = group(box, True, 14)
            select = QComboBox()
            select.setMinimumHeight(42)
            select.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            picker.addWidget(select, 1)
            if project_mode:
                select.setEditable(True)
                select.setInsertPolicy(QComboBox.NoInsert)
                with consent.closing(consent.connect()) as c:
                    known = [
                        key[len(consent.PROJECT) :]
                        for kind, key in consent.snapshot(c)
                        if key.startswith(consent.PROJECT)
                    ]
                select.addItems(sorted(set(known + pastas.projects() + [self.project])))
                select.setCurrentText(self.project)
                button(picker, "Carregar", lambda: load())
                select.lineEdit().returnPressed.connect(lambda: load())
            else:
                for k in [consent.TOTAL, *consent.SERVICES]:
                    select.addItem(nice(k), k)
        if data:
            limits = button(
                box,
                "Limites e orçamento",
                lambda: panel.parentWidget().setVisible(
                    not panel.parentWidget().isVisible()
                ),
            )
        panel = group(box, gap=0, pad=(14, 6, 14, 6), kind="block")
        if data:
            configured = all(
                r["cap"] is not None and r["used"] + r["qty"] <= r["cap"]
                for r in data["rows"]
            )
            panel.parentWidget().setVisible(not configured)
            if configured:
                left = min(
                    r["cap"] - r["used"]
                    for r in data["rows"]
                    if r["kind"] != "ciclo" and not r["key"].startswith(consent.CREDIT)
                )
                limits.setText(
                    f"Limites e orçamento   ·   até {left} envios disponíveis   ▾"
                )
            else:
                limits.setText("Confira os limites e o orçamento   ▾")
        fields = []
        rows = []
        loaded = {}
        label(
            box,
            "Autorizar salva os limites. Cada envio conta mesmo se falhar. O custo pode variar."
            if data
            else "Digite o nome do projeto e clique em Carregar. Créditos se aplicam apenas a vídeos Flow com preço confirmado."
            if project_mode
            else "Use zero para bloquear novos envios. Um campo vazio pede definição na primeira aprovação. Os limites se renovam pelo relógio local.",
            13,
            DIM,
            wrap=True,
        )
        if not data:
            info = group(box, gap=9, pad=(20, 18, 20, 18), kind="block")
            label(info, "Como funciona", 15, INK, 600)
            label(
                info,
                "Editar um orçamento não troca o projeto do chat. Para gerar, selecione o mesmo projeto com pasta_projeto."
                if project_mode
                else "O limite geral e o do serviço valem juntos. Salvar mantém as reservas anteriores. Para autorizar um lote, peça uma simulação no chat e revise a lista na janela de aprovação.",
                14,
                DIM,
                wrap=True,
            )
        box.addStretch()
        choice = None
        if data and data["batch"] is None and data["quantity"] == 1:
            hint = label(page, "", 13, DIM, wrap=True)
        foot = group(page, True, 10)
        if data and data["batch"] is None and data["quantity"] == 1:
            choice = QComboBox()
            choice.setAccessibleName("Alcance da autorização de envio")
            choice.setMinimumHeight(38)
            foot.addWidget(choice)
            choice.addItem("Aceitar este", "one")
            choice.addItem("Aceitar os próximos 10", "ten")
            choice.addItem("Aceitar todos", "all")
            choice.addItem("Aprovar pelo chat de agora em diante", "chat")

            def describe():
                prefix = {
                    "one": "Somente este envio. O próximo pedirá confirmação.",
                    "ten": "Este + 10 seguintes hoje.",
                    "all": "Todos até meia-noite.",
                    "chat": "Este envio, e a janela não abre mais. O que gasta crédito ou não tem preço pede seu ok no chat.",
                }[choice.currentData()]
                hint.setText(
                    prefix
                    + (
                        " Mesma operação e modelo em projetos com limite. Revogue em Limites locais."
                        if choice.currentData() in ("ten", "all")
                        else ""
                    )
                )

            choice.currentIndexChanged.connect(describe)
            describe()
        elif not data and not project_mode:

            def revoke():
                consent.revoke()
                msg.setText("Revogadas")
                revoke_btn.setText("Revogar aprovações (0)")

            revoke_btn = button(foot, f"Revogar aprovações ({consent.active_count()})", revoke)
            import celular

            def phone():
                if celular.ligado():
                    celular.desligar()
                elif self.alert(
                    "Aprovar pelo chat",
                    "A janela deixa de abrir. Imagem e vídeo inclusos no plano seguem com o seu pedido no chat, dentro dos "
                    "limites. O que gasta crédito ou não tem preço pede seu ok no chat, com o valor. O programa não consegue "
                    "conferir quem respondeu no chat. Ligar?",
                    True,
                ):
                    celular.ligar()
                phone_btn.setText(phone_text())

            def phone_text():
                return "Aprovação: pelo chat" if celular.ligado() else "Aprovação: janela no PC"

            phone_btn = button(foot, phone_text(), phone)
        msg = label(foot, "", 13, MINT, 500, 1, True)
        button(foot, "Cancelar" if data else "Fechar", self.close)
        button(
            foot,
            ("Autorizar lote" if data["batch"] else "Autorizar envio")
            if data
            else "Salvar limites",
            lambda: save(),
            "cta",
            "check",
        )

        def name():
            if not project_mode:
                return select.currentData()
            v = select.currentText().strip()
            return v if v == pastas.NO_PROJECT else pastas.slug(v)

        def load():
            if not data:
                if not name():
                    self.alert("Projeto", "Informe um nome para o projeto.")
                    return
                if any(
                    f.text() != ("" if r["cap"] is None else str(r["cap"]))
                    for f, r in zip(fields, rows)
                ):
                    if not self.alert(
                        "Alterações pendentes", "Descartar alterações não salvas?", True
                    ):
                        select.blockSignals(True)
                        if project_mode:
                            select.setCurrentText(loaded["key"])
                        else:
                            select.setCurrentIndex(select.findData(loaded["key"]))
                        select.blockSignals(False)
                        return
                loaded.update(day=consent.day(), key=name())
                if project_mode:
                    select.setCurrentText(name())
                    keys = {
                        ("mes", prefix + name()): 0
                        for prefix in [consent.PROJECT, consent.CREDIT]
                    }
                else:
                    keys = {(k, name()): 0 for k in ("dia", "mes")}
                    if name() in (consent.TOTAL, "Flow"):
                        with consent.closing(consent.connect()) as c:
                            keys.update(
                                {k: 0 for k in consent.snapshot(c) if k[0] == "ciclo"}
                            )
                rows[:] = consent.listing(keys)
            else:
                rows[:] = data["rows"]
            wipe(panel)
            fields.clear()
            msg.clear()
            head = group(panel, True, 16, (0, 8, 0, 12))
            label(head, "PERÍODO E ESCOPO", 11, DIM, 600, 5)
            label(head, "RESERVADO", 11, DIM, 600, 4)
            if data:
                label(head, "PEDIDO", 11, DIM, 600).setFixedWidth(64)
            label(head, "LIMITE", 11, DIM, 600).setFixedWidth(100)
            for row in rows:
                rule(panel)
                line = group(panel, True, 16, (0, 4, 0, 4))
                n, cap = row["used"], row["cap"]
                scope = nice(row["key"])
                period = {"dia": "Diário", "mes": "Mensal", "ciclo": "Ciclo"}[
                    row["kind"]
                ]
                label(line, period + "   /   " + scope, 14, INK, 500, 5, True)
                rail = group(line, gap=6, stretch=4)
                label(
                    rail,
                    f"{n} de {cap}"
                    if cap
                    else (
                        f"{n} · bloqueado" if cap == 0 else f"{n} · sem limite definido"
                    ),
                    13,
                    DIM,
                    wrap=True,
                )
                meter(
                    rail,
                    100 * n / cap if cap else 0,
                    AMBER if cap is not None and n >= cap else IRIS,
                )
                if data:
                    label(line, "+" + str(row["qty"]), 14, MINT, 600).setFixedWidth(64)
                edit = QLineEdit()
                edit.setAccessibleName(period + " " + scope)
                edit.setFixedWidth(100)
                edit.setValidator(QIntValidator(0, 1000000, edit))
                edit.setPlaceholderText("Definir")
                if cap is not None:
                    edit.setText(str(cap))
                line.addWidget(edit)
                fields.append(edit)

        if not data:
            select.activated.connect(lambda: load())
        load()

        def save():
            try:
                if not data and name() != loaded["key"]:
                    raise ValueError("Carregue o projeto antes de salvar.")
                vals = [int(f.text()) if f.text() else None for f in fields]
                raises = []
                for r, v in zip(rows, vals):
                    if (
                        v is None
                        and (data or r["cap"] is not None)
                        or v is not None
                        and not 0 <= v <= 1000000
                    ):
                        raise ValueError("Informe limites inteiros de 0 a 1.000.000.")
                    if data and v < r["used"] + r["qty"]:
                        raise ValueError("Limite insuficiente em " + r["key"])
                    if r["cap"] is not None and v > r["cap"]:
                        raises.append(f"{r['key']} ({r['kind']})    {r['cap']} → {v}")
                if raises and not self.alert(
                    "Aumentar limites",
                    "Confirmar aumento?\\n\\n" + "\\n".join(raises),
                    True,
                ):
                    return
                if data:
                    if data["batch"] and not self.alert(
                        "Confirmar lote",
                        f"Reservar {data['quantity']} envios para {self.project}? O custo pode variar.",
                        True,
                    ):
                        return
                    result = vals
                    if choice and choice.currentIndex():
                        result = dict(caps=vals, mode=choice.currentData())
                    print(json.dumps(result), flush=True)
                    self.close()
                else:
                    consent.update(rows, vals, loaded["day"])
                    fields.clear()
                    load()
                    self.overview()
                    msg.setText("Limites salvos")
            except ValueError as e:
                self.alert("Confira os limites", str(e))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


def windows_identity():
    # Use the window's own icon instead of grouping it under pythonw.exe.
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            ctypes.c_wchar_p("Hadukem.FlowMCP.Central.1")
        )


def show(data=None, project=None):
    windows_identity()
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    app.setWindowIcon(icon("mark"))
    window = Console(data, project)
    window.show()
    window.raise_()
    window.activateWindow()
    if data:
        window.call_attention()
    app.exec()


def install_shortcut(
    mode, desktop=None, newname=None, oldname=None, custom=None, create=True
):
    """Run only from an explicit installation. Never overwrite an unrelated link."""
    import struct
    from PySide6.QtCore import QStandardPaths, QBuffer, QIODevice

    windows_identity()
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    logo = custom or icon("mark")
    app.setWindowIcon(logo)
    name = valid_name(newname or preference()[0])
    previous = valid_name(oldname or preference()[0])
    if mode == "ask" and not shortcut_dialog(name):
        return
    folder = desktop or QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
    if not folder:
        raise OSError("Área de Trabalho indisponível.")
    if not preference()[1] and (Path(folder) / (LEGACY + ".lnk")).is_file():
        previous = LEGACY
    import uuid

    dest = consent.DB.with_name("flow-central-" + uuid.uuid4().hex + ".ico")
    images = []
    for size in [16, 24, 32, 48, 64, 128, 256]:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        if not logo.pixmap(size, size).save(buf, "PNG"):
            raise OSError("Ícone indisponível.")
        images.append((size, bytes(buf.data())))
    offset = 6 + 16 * len(images)
    with dest.open("wb") as out:
        out.write(struct.pack("<HHH", 0, 1, len(images)))
        for size, blob in images:
            out.write(
                struct.pack(
                    "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(blob), offset
                )
            )
            offset += len(blob)
        for size, blob in images:
            out.write(blob)
    server = consent.DB.parent / "mcp_server"
    exe = Path(sys.executable).with_name("pythonw.exe")
    if not exe.is_file():
        raise OSError("pythonw indisponível")
    env = dict(
        os.environ,
        FLOW_LINK=str(Path(folder) / (name + ".lnk")),
        FLOW_OLD=str(Path(folder) / (previous + ".lnk")),
        FLOW_CREATE="1" if create else "0",
        FLOW_PY=str(exe),
        FLOW_ICON=str(dest),
        FLOW_SCRIPT=str(server / "control_center.py"),
    )
    cmd = """$ErrorActionPreference='Stop'
$w=New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $env:FLOW_OLD) {
    $prev=$w.CreateShortcut($env:FLOW_OLD)
    if ($prev.Arguments.Replace('/',[char]92) -ne ('-B "'+$env:FLOW_SCRIPT+'"')) {exit 3}
    if ($env:FLOW_OLD -ne $env:FLOW_LINK) {
        if (Test-Path -LiteralPath $env:FLOW_LINK) {exit 3}
        Move-Item -LiteralPath $env:FLOW_OLD -Destination $env:FLOW_LINK -ErrorAction Stop
    }
} elseif ($env:FLOW_CREATE -ne '1') {exit 0}
$s=$w.CreateShortcut($env:FLOW_LINK)
if ((Test-Path -LiteralPath $env:FLOW_LINK) -and ($s.Arguments.Replace('/',[char]92) -ne ('-B "'+$env:FLOW_SCRIPT+'"'))) {exit 3}
$s.TargetPath=$env:FLOW_PY
$s.Arguments='-B "'+$env:FLOW_SCRIPT+'"'
$s.WorkingDirectory=Split-Path -Parent $env:FLOW_SCRIPT
$s.Description='Google Flow MCP'
$s.IconLocation=$env:FLOW_ICON+',0'
$s.Save()
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", cmd],
        env=env,
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )

    if mode == "ask":
        remember(name, True)


if __name__ == "__main__" and sys.argv[1:] == ["--shortcut", "ask"]:
    install_shortcut(sys.argv[2])
