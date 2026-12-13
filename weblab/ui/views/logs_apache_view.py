"""Journaux Réseau (Format Apache Combined Log) & Explorateur de Configuration Apache 2.4."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtCore import Qt

from weblab.config import APACHE_DIR, EXPORT_DIR
from weblab.storage.database import DatabaseManager


class LogsAndApacheView(QWidget):
    """Consulteur de journaux HTTP au format Apache Combined Log et explorateur pédagogique Apache 2.4."""

    def __init__(self, db: DatabaseManager, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.db = db
        self._build_ui()
        self.refresh_logs()
        self._load_apache_file(0)

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        lbl_t = QLabel("Journalisation Réseau (AccessLog) & Administration Apache 2.4")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Analysez les logs chronologiques au format Apache Combined (Chapitre I) et explorez les directives Apache 2.4 du Chapitre III."
        )
        lbl_s.setObjectName("SectionSubtitle")
        root.addWidget(lbl_t)
        root.addWidget(lbl_s)

        tabs = QTabWidget()
        tabs.addTab(self._build_logs_tab(), "📜 Journaux d'Accès (Format Apache Combined)")
        tabs.addTab(self._build_apache_tab(), "🪶 Configuration Apache 2.4 (VirtualHost && .htaccess)")
        root.addWidget(tabs, 1)

    def _build_logs_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QFrame()
        bar.setObjectName("CardFrame")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 8, 12, 8)

        b_lay.addWidget(QLabel("Filtrer par composant :"))
        self.combo_filter = QComboBox()
        self.combo_filter.addItems(["Tous", "Serveur Démo", "Moteur HTTP", "Cache HTTP", "Proxy", "Chromium"])
        self.combo_filter.currentIndexChanged.connect(self.refresh_logs)
        b_lay.addWidget(self.combo_filter)
        b_lay.addStretch(1)

        btn_export = QPushButton("Exporter access.log")
        btn_export.clicked.connect(self._export_access_log)
        btn_clear = QPushButton("Effacer les journaux")
        btn_clear.setObjectName("DangerButton")
        btn_clear.clicked.connect(self._clear_logs)
        btn_ref = QPushButton("Actualiser")
        btn_ref.setObjectName("PrimaryButton")
        btn_ref.clicked.connect(self.refresh_logs)

        b_lay.addWidget(btn_export)
        b_lay.addWidget(btn_clear)
        b_lay.addWidget(btn_ref)
        lay.addWidget(bar)

        splitter = QSplitter(Qt.Orientation.Vertical)

        self.tbl_logs = QTableWidget(0, 7)
        self.tbl_logs.setHorizontalHeaderLabels(
            ["Date & Heure", "Composant", "Méthode", "URL / Chemin", "Statut", "Durée (ms)", "Octets / Détails"]
        )
        self.tbl_logs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_logs.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl_logs.verticalHeader().setVisible(False)
        self.tbl_logs.setAlternatingRowColors(True)
        for col in (0, 1, 2, 4, 5):
            self.tbl_logs.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tbl_logs.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)

        self.txt_apache_lines = QTextEdit()
        self.txt_apache_lines.setReadOnly(True)
        self.txt_apache_lines.setMaximumHeight(175)
        self.txt_apache_lines.setPlaceholderText("Sortie brute au format standard Apache Combined Log...")

        splitter.addWidget(self.tbl_logs)
        splitter.addWidget(self.txt_apache_lines)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        lay.addWidget(splitter, 1)
        return page

    def _build_apache_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)

        bar = QFrame()
        bar.setObjectName("CardFrame")
        b_lay = QHBoxLayout(bar)
        b_lay.setContentsMargins(12, 8, 12, 8)
        b_lay.addWidget(QLabel("Fichier de configuration Apache 2.4 du projet :"))

        self.combo_apache_files = QComboBox()
        self._apache_files = [
            ("httpd-weblab-vhost.conf (VirtualHost, DocumentRoot, Logs, Directory, Auth)", APACHE_DIR / "httpd-weblab-vhost.conf"),
            (".htaccess (AuthType Basic, Limit, Redirect 301/302, Cache-Control)", APACHE_DIR / ".htaccess"),
            ("htpasswd.example (Comptes utilisateurs chiffrés)", APACHE_DIR / "htpasswd.example"),
            ("htgroup.example (Groupes Chef, Emp, Ens, Etu, isims)", APACHE_DIR / "htgroup.example"),
            ("README_APACHE.md (Guide de démonstration Apache 2.4)", APACHE_DIR / "README_APACHE.md"),
        ]
        for label, _p in self._apache_files:
            self.combo_apache_files.addItem(label)
        self.combo_apache_files.currentIndexChanged.connect(self._load_apache_file)
        b_lay.addWidget(self.combo_apache_files, 1)
        lay.addWidget(bar)

        self.txt_apache_viewer = QTextEdit()
        self.txt_apache_viewer.setReadOnly(True)
        lay.addWidget(self.txt_apache_viewer, 1)
        return page

    def refresh_logs(self) -> None:
        comp = self.combo_filter.currentText()
        rows = self.db.list_logs(component=comp, limit=250)
        self.tbl_logs.setRowCount(len(rows))
        apache_lines: list[str] = []

        for r, item in enumerate(rows):
            dt = datetime.fromtimestamp(item["timestamp"]).strftime("%H:%M:%S")
            code = item["status_code"]
            col = "#10B981" if 200 <= code < 300 else ("#F59E0B" if 300 <= code < 400 else "#FB7185")

            self.tbl_logs.setItem(r, 0, QTableWidgetItem(dt))
            self.tbl_logs.setItem(r, 1, QTableWidgetItem(item["component"]))
            self.tbl_logs.setItem(r, 2, QTableWidgetItem(item["method"]))
            self.tbl_logs.setItem(r, 3, QTableWidgetItem(item["url"]))
            it_c = QTableWidgetItem(str(code))
            it_c.setForeground(QColor(col))
            self.tbl_logs.setItem(r, 4, it_c)
            self.tbl_logs.setItem(r, 5, QTableWidgetItem(f"{item['elapsed_ms']:.1f}"))
            self.tbl_logs.setItem(r, 6, QTableWidgetItem(f"{item['bytes_transferred']} o • {item['details']}"))
            if item["apache_line"]:
                apache_lines.append(item["apache_line"])

        self.txt_apache_lines.setPlainText("\n".join(apache_lines[:120]))

    def _clear_logs(self) -> None:
        self.db.clear_logs()
        self.refresh_logs()

    def _export_access_log(self) -> None:
        rows = self.db.list_logs(limit=2000)
        lines = [r["apache_line"] for r in reversed(rows) if r.get("apache_line")]
        default_path = str(EXPORT_DIR / "weblab_access.log")
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le journal Apache Combined Log", default_path, "Fichier Log (*.log *.txt)"
        )
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            QMessageBox.information(self, "Export terminé", f"{len(lines)} ligne(s) exportée(s) vers :\n{path}")

    def _load_apache_file(self, idx: int) -> None:
        if 0 <= idx < len(self._apache_files):
            _lbl, path = self._apache_files[idx]
            if path.exists():
                self.txt_apache_viewer.setPlainText(path.read_text(encoding="utf-8"))
            else:
                self.txt_apache_viewer.setPlainText(f"Fichier introuvable : {path}")
