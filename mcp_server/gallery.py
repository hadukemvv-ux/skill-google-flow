"""Local gallery. No remote content or model calls."""

from collections import Counter
import re
from pathlib import Path
import shutil

from PySide6.QtCore import Qt, QUrl, QProcess, QSize, QTimer
from PySide6.QtGui import QPixmap, QImageReader, QDesktopServices
from PySide6.QtWidgets import (
    QSizePolicy,
    QWidget,
    QLineEdit,
    QComboBox,
    QApplication,
    QDialog,
    QGridLayout,
    QFrame,
    QPlainTextEdit,
    QLabel,
    QPushButton,
)
import creations as lib
import pastas
from control_ui import (
    layout,
    label,
    button,
    group,
    scroll,
    wipe,
    INK,
    DIM,
    IRIS,
    MINT,
    AMBER,
    nice,
)


def name_short(title):
    return title if len(title) <= 25 else title[:18] + "…" + title[-6:]


def photo(pix, dest):
    if pix.isNull():
        return
    size = dest.size() * dest.devicePixelRatioF()
    pic = pix.scaled(size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    pic = pic.copy(
        (pic.width() - size.width()) // 2,
        (pic.height() - size.height()) // 2,
        size.width(),
        size.height(),
    )
    pic.setDevicePixelRatio(dest.devicePixelRatioF())
    dest.setPixmap(pic)


class Gallery(QWidget):
    def __init__(self, hub):
        super().__init__()
        self.hub = hub
        self.rows = []
        self.tasks = []
        self.loaded = False
        self.index = 0
        self.ffmpeg = shutil.which("ffmpeg")
        self.process = QProcess(self)
        self.process.finished.connect(self.next_frame)
        self.generation = 0
        page = layout(self, gap=12)
        tools = group(page, True, 8)
        self.query = QLineEdit()
        self.query.setPlaceholderText("Buscar por nome, cliente ou prompt")
        self.query.setClearButtonEnabled(True)
        tools.addWidget(self.query, 1)
        self.fav = button(tools, "☆  Favoritos", self.reset)
        self.fav.setCheckable(True)
        self.fav.setStyleSheet("QPushButton:checked{color:#ffce60;background:#493822;}")
        self.support = button(tools, "Apoio", self.reset)
        self.support.setCheckable(True)
        self.support.setStyleSheet(
            "QPushButton:checked{color:#cabbff;background:#312b48;}"
        )
        self.support.setToolTip("Incluir quadros, conferências e versões antigas")
        filters = group(page, True, 8)
        self.source, self.project, self.kind = [QComboBox() for _ in range(3)]
        for drop in (self.source, self.project, self.kind):
            drop.setMinimumWidth(0)
            drop.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            drop.setMinimumContentsLength(8)
            filters.addWidget(drop, 1)
            drop.activated.connect(self.reset)
        self.source.setToolTip(
            "O asterisco indica uma origem provável pelo nome ou pasta. Corrija em Detalhes."
        )
        self.body = scroll(page)
        footer = group(page, True)
        self.info = label(footer, "", 13, DIM, 500, 1)
        self.prev = button(footer, "Anterior", lambda: self.draw(-1))
        self.next = button(footer, "Próxima", lambda: self.draw(1))
        self.query.textChanged.connect(self.reset)

    def reload(self):
        lib.scan()
        self.rows = lib.records()
        self.loaded = True
        for drop, key, first, options in [
            (self.source, "origem", "Todas as origens", lib.SOURCES),
            (
                self.project,
                "projeto",
                "Todos os projetos",
                sorted(set(r["projeto"] for r in self.rows)),
            ),
            (self.kind, "tipo", "Todos os formatos", sorted(set(lib.KINDS.values()))),
        ]:
            old = drop.currentData()
            drop.clear()
            drop.addItem(first, "")
            for x in options:
                drop.addItem(nice(x), x)
            drop.setCurrentIndex(max(0, drop.findData(old)))
        self.reset()

    def reset(self, *_):
        self.index = 0
        self.draw()

    def draw(self, offset=0):
        if not self.loaded:
            return
        query = self.query.text().casefold().strip()
        records = [
            r
            for r in self.rows
            if (not r["apoio"] or self.support.isChecked())
            and (not self.fav.isChecked() or r["favorito"])
            and all(
                not d.currentData() or d.currentData() == r[k]
                for d, k in [
                    (self.source, "origem"),
                    (self.project, "projeto"),
                    (self.kind, "tipo"),
                ]
            )
            and query
            in " ".join(
                [r["nome"], r["projeto"], r["origem"], r["prompt"] or ""]
            ).casefold()
        ]
        self.generation += 1
        self.tasks.clear()
        self.index = max(0, min(self.index + offset, (len(records) - 1) // 6))
        self.prev.setEnabled(self.index > 0)
        self.next.setEnabled((self.index + 1) * 6 < len(records))
        self.info.setText(
            f"{len(records)} arquivos  ·  Página {self.index + 1} de {max(1, (len(records) + 5) // 6)}   ·   * Origem provável"
        )
        wipe(self.body)
        if not records:
            label(self.body, "Nenhum arquivo encontrado com esses filtros.", 15, DIM)
        container = QWidget()
        self.body.addWidget(container)
        grid = QGridLayout(container)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        for j in range(3):
            grid.setColumnStretch(j, 1)
        for j, r in enumerate(records[self.index * 6 : self.index * 6 + 6]):
            card = QFrame()
            card.setObjectName("block")
            grid.addWidget(card, j // 3, j % 3)
            block = layout(card, gap=6, pad=10)
            thumb = label(
                block,
                r["tipo"] + "  ·  " + Path(r["nome"]).suffix[1:].upper(),
                15,
                IRIS,
                600,
            )
            thumb.setAlignment(Qt.AlignCenter)
            thumb.setFixedHeight(112)
            thumb.setMinimumWidth(0)

            thumb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            thumb.setStyleSheet("background:#11131b;color:#b9acff;border-radius:7px")
            thumb.setCursor(Qt.PointingHandCursor)
            thumb.mousePressEvent = lambda e, r=r: self.detail(r)
            thumb.setToolTip(r["arquivo"])
            if r["tipo"] == "Documento":
                ext = Path(r["arquivo"]).suffix.lower()
                if ext in (".txt", ".md", ".srt", ".vtt"):
                    try:
                        with open(
                            r["arquivo"], encoding="utf-8-sig", errors="replace"
                        ) as f:
                            excerpt = " ".join(f.read(360).replace("#", "").split())
                        thumb.setWordWrap(True)
                        thumb.setText(excerpt[:95] + ("…" if len(excerpt) > 95 else ""))
                        thumb.setStyleSheet(
                            "background:#25243a; color:#d9d4ff;padding:10px;border-radius:8px;font-size:13px"
                        )
                    except OSError:
                        pass
                else:
                    thumb.setText(
                        {
                            ".zip": "▤   Pacote ZIP",
                            ".html": "‹ / ›   HTML",
                            ".pdf": "▤   PDF",
                        }.get(ext, ext)
                    )
                    thumb.setStyleSheet(
                        "background:#192e35;color:#7be4cd;border-radius:8px;font-size:20px;font-weight:600"
                    )
            if r["tipo"] in ("Imagem", "Vídeo", "Áudio"):
                self.tasks.append((self.generation, thumb, r))
            row = group(block, True, 4)
            title = re.sub(r"^\d{8}-\d{6}_|_\d{18,20}(?=\.)", "", r["nome"]).replace(
                "_", " "
            )
            name = label(row, name_short(title), 13, INK, 600, 1)
            name.setToolTip(r["nome"])
            flag = button(
                row, "★" if r["favorito"] else "☆", lambda r=r: self.toggle(r), "link"
            )
            flag.setToolTip("Alternar favorito")
            flag.setFixedSize(27, 25)
            flag.setStyleSheet("font-size:18px;padding:0;color:#ffce60;")
            line = group(block, True, 4)
            src = label(
                line,
                r["origem"] + (" *" if r["evidencia"] == "nome ou pasta" else ""),
                12,
                MINT,
                600,
                1,
            )
            src.setToolTip("Filtrar por origem • " + r["evidencia"])
            src.setCursor(Qt.PointingHandCursor)
            src.mousePressEvent = lambda e, x=r["origem"]: self.filter_by_source(x)
            label(
                line,
                "/".join(reversed(r["data"][5:10].split("-")))
                + "  "
                + r["data"][11:16],
                11,
                DIM,
            )
            line = group(block, True, 4)
            label(line, nice(r["projeto"]), 12, DIM, 400, 1).setToolTip(r["projeto"])
            button(line, "Detalhes  →", lambda r=r: self.detail(r), "link")
        self.body.addStretch()
        QTimer.singleShot(0, self.pump)

    def filter_by_source(self, x):
        self.source.setCurrentIndex(self.source.findData(x))
        self.reset()

    def toggle(self, r):
        r["favorito"] = not r["favorito"]
        lib.update(r["id"], favorite=r["favorito"])
        self.draw()

    def pump(self):
        if self.process.state() != QProcess.NotRunning:
            return
        while self.tasks:
            self.job = self.tasks.pop(0)
            generation, thumb, r = self.job
            if generation != self.generation:
                continue
            if r["tipo"] == "Imagem":
                reader = QImageReader(r["arquivo"])
                reader.setAutoTransform(True)
                if reader.size().isValid():
                    reader.setScaledSize(
                        reader.size().scaled(QSize(640, 480), Qt.KeepAspectRatio)
                    )
                photo(QPixmap.fromImage(reader.read()), thumb)
            elif self.ffmpeg:
                if r["tipo"] == "Áudio":
                    self.process.start(
                        self.ffmpeg,
                        [
                            "-nostdin",
                            "-loglevel",
                            "error",
                            "-threads",
                            "2",
                            "-protocol_whitelist",
                            "file",
                            "-t",
                            "30",
                            "-i",
                            r["arquivo"],
                            "-filter_complex",
                            "showwavespic=s=480x204:colors=0xB7A3FF:scale=sqrt",
                            "-frames:v",
                            "1",
                            "-f",
                            "image2pipe",
                            "-c:v",
                            "png",
                            "pipe:1",
                        ],
                    )
                    return
                self.process.start(
                    self.ffmpeg,
                    [
                        "-nostdin",
                        "-loglevel",
                        "error",
                        "-threads",
                        "2",
                        "-protocol_whitelist",
                        "file",
                        "-ss",
                        "0",
                        "-i",
                        r["arquivo"],
                        "-frames:v",
                        "1",
                        "-vf",
                        "fps=1:round=up,scale=480:-2,thumbnail=5",
                        "-f",
                        "image2pipe",
                        "-c:v",
                        "mjpeg",
                        "pipe:1",
                    ],
                )
                return

    def next_frame(self, *_):
        generation, thumb, r = self.job
        raw = self.process.readAllStandardOutput()
        self.process.readAllStandardError()
        if generation == self.generation:
            pix = QPixmap()
            pix.loadFromData(raw)
            photo(pix, thumb)
        QTimer.singleShot(0, self.pump)

    def detail(self, r):
        path = Path(r["arquivo"])
        if not lib.eligible(path):
            self.hub.alert(
                "Arquivo ausente", "Atualize o acervo para conferir o caminho."
            )
            return
        dlg = QDialog(self)
        dlg.setObjectName("root")
        dlg.setWindowTitle("Detalhes da criação")
        dlg.resize(740, 565)
        box = layout(dlg, pad=24, gap=12)
        label(box, path.name, 18, INK, 600, wrap=True)
        label(
            box,
            f"{nice(r['projeto'])}   /   {r['tipo']}   /   {r['bytes']:,} bytes   /   Modificado em {r['data'].replace('T', ' ')}",
            13,
            DIM,
            wrap=True,
        )
        link = label(box, str(path), 14, MINT, wrap=True)
        link.setTextInteractionFlags(Qt.TextSelectableByMouse)
        clip = QApplication.clipboard()
        actions = group(box, True)
        if r["tipo"] != "Documento":
            button(
                actions,
                "Visualizar",
                lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))),
                "cta",
            )
        button(
            actions,
            "Abrir pasta",
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent))),
        )
        button(actions, "Copiar caminho", lambda: clip.setText(str(path)))
        url = lib.original(r["original"])
        if url:
            button(
                actions, "Abrir original", lambda: QDesktopServices.openUrl(QUrl(url))
            )
        line = group(box, True)
        label(line, "Origem", 14, DIM)
        origin = QComboBox()
        origin.addItems(lib.SOURCES)
        origin.setCurrentText(r["origem"])
        line.addWidget(origin, 1)
        evidence = label(line, r["evidencia"], 12, DIM)

        def save():
            lib.update(r["id"], source=origin.currentText())
            r.update(origem=origin.currentText(), evidencia="manual")
            evidence.setText("manual")
            self.draw()

        button(line, "Salvar origem", save)
        cost = r["creditos"] if r["creditos"] is not None else "desconhecidos"
        label(
            box,
            f"Modelo   {r['modelo'] or 'não registrado'}      /      Créditos do pedido   {cost}",
            14,
            DIM,
            wrap=True,
        )
        label(box, "Prompt original", 14, INK, 600)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(r["prompt"] or "Sem prompt registrado para este arquivo.")
        box.addWidget(text, 1)
        footer = group(box, True)
        if r["prompt"]:
            button(footer, "Copiar prompt", lambda: clip.setText(r["prompt"]))

        def resume():
            clip.setText(
                f'Use google_criacao com id "{r["id"]}" para retomar este arquivo. Mostre o caminho e pergunte o que editar antes de alterar ou gerar.'
            )
            status.setText("Pedido copiado. Cole na conversa com sua LLM.")

        button(footer, "Continuar edição", resume, "cta")
        button(footer, "Fechar", dlg.close)
        status = label(
            box,
            "Continuar edição copia um pedido para a LLM. Nenhuma geração automática.",
            12,
            DIM,
            wrap=True,
        )
        dlg.exec()
