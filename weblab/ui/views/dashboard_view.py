"""Tableau de bord analytique temps réel (100 % basé sur les statistiques réseau réelles)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from weblab.core.cache_manager import HttpCacheManager
from weblab.core.dns_resolver import DnsResolver
from weblab.core.http_engine import HttpEngine
from weblab.core.tcp_pool import TcpConnectionPool
from weblab.proxy.forward_proxy import ForwardProxyServer
from weblab.storage.database import DatabaseManager


class HorizontalBarChartWidget(QWidget):
    """Graphique en barres horizontales dessiné via QPainter à partir de compteurs réels."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.chart_title = title
        self.dark_mode = True
        self.series: list[tuple[str, int, str]] = []
        self.setMinimumHeight(230)

    def set_data(self, series: list[tuple[str, int, str]]) -> None:
        self.series = series
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        w, h = self.width(), self.height()
        text_main = QColor("#F8FAFC" if self.dark_mode else "#0F172A")
        text_muted = QColor("#94A3B8" if self.dark_mode else "#475569")
        track_col = QColor("#1E293B" if self.dark_mode else "#E2E8F0")

        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.setPen(text_main)
        painter.drawText(QRectF(14, 10, w - 28, 24), Qt.AlignmentFlag.AlignLeft, self.chart_title)

        if not self.series:
            return

        max_val = max(1, max(v for _lbl, v, _c in self.series))
        top_y = 46.0
        row_h = min(38.0, (h - 56.0) / max(1, len(self.series)))
        label_w = 212.0
        bar_max_w = max(80.0, w - label_w - 75.0)

        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        for idx, (label, val, color_hex) in enumerate(self.series):
            y = top_y + idx * row_h
            painter.setPen(text_muted)
            painter.drawText(
                QRectF(14, y, label_w - 8, 22),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                label,
            )

            track_rect = QRectF(14 + label_w, y + 4, bar_max_w, 14)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(track_col))
            painter.drawRoundedRect(track_rect, 6, 6)

            if val > 0:
                fill_w = max(8.0, (val / max_val) * bar_max_w)
                fill_rect = QRectF(14 + label_w, y + 4, fill_w, 14)
                painter.setBrush(QBrush(QColor(color_hex)))
                painter.drawRoundedRect(fill_rect, 6, 6)

            painter.setPen(text_main)
            painter.drawText(
                QRectF(22 + label_w + bar_max_w, y, 56, 22),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                str(val),
            )
        painter.end()


class DashboardView(QWidget):
    """Tableau de bord exécutif présentant exclusivement les statistiques réelles de la session et de SQLite."""

    def __init__(
        self,
        db: DatabaseManager,
        engine: HttpEngine,
        cache: HttpCacheManager,
        tcp_pool: TcpConnectionPool,
        proxy: ForwardProxyServer,
        dns: DnsResolver,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.engine = engine
        self.cache = cache
        self.tcp_pool = tcp_pool
        self.proxy = proxy
        self.dns = dns
        self._cards: dict[str, QLabel] = {}
        self._build_ui()
        self.refresh_dashboard()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        top = QHBoxLayout()
        t_col = QVBoxLayout()
        lbl_t = QLabel("Tableau de Bord & Télémétrie Réseau Temps Réel")
        lbl_t.setObjectName("PageTitle")
        lbl_s = QLabel(
            "Toutes les métriques affichées ci-dessous proviennent des véritables sockets TCP/TLS, du cache HTTP, du proxy local et de la base SQLite."
        )
        lbl_s.setObjectName("SectionSubtitle")
        t_col.addWidget(lbl_t)
        t_col.addWidget(lbl_s)
        top.addLayout(t_col, 1)

        btn_refresh = QPushButton("Actualiser les statistiques")
        btn_refresh.setObjectName("PrimaryButton")
        btn_refresh.clicked.connect(self.refresh_dashboard)
        top.addWidget(btn_refresh)
        root.addLayout(top)

        # Grille de 8 cartes KPI
        grid = QGridLayout()
        grid.setSpacing(10)
        kpi_defs = [
            ("total_logs", "Événements HTTP journalisés"),
            ("history_pages", "Pages Web visitées (Navigateur)"),
            ("cache_hit_rate", "Taux d'efficacité du Cache HTTP"),
            ("bytes_saved", "Bande passante économisée"),
            ("tcp_opened", "Connexions TCP établies"),
            ("tcp_reused", "Réutilisations TCP (Keep-Alive)"),
            ("proxy_reqs", "Requêtes traitées par le Proxy"),
            ("dns_avg", "Temps moyen de résolution DNS"),
        ]
        for idx, (key, label) in enumerate(kpi_defs):
            card = QFrame()
            card.setObjectName("StatCard")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(16, 12, 16, 12)
            val_lbl = QLabel("0")
            val_lbl.setObjectName("StatValue")
            txt_lbl = QLabel(label)
            txt_lbl.setObjectName("StatLabel")
            c_lay.addWidget(val_lbl)
            c_lay.addWidget(txt_lbl)
            self._cards[key] = val_lbl
            grid.addWidget(card, idx // 4, idx % 4)
        root.addLayout(grid)

        # Graphiques visuels QPainter
        charts_row = QHBoxLayout()
        charts_row.setSpacing(12)

        c_left = QFrame()
        c_left.setObjectName("CardFrame")
        cl_lay = QVBoxLayout(c_left)
        self.chart_status = HorizontalBarChartWidget("Répartition des réponses HTTP par famille de code")
        cl_lay.addWidget(self.chart_status)

        c_right = QFrame()
        c_right.setObjectName("CardFrame")
        cr_lay = QVBoxLayout(c_right)
        self.chart_perf = HorizontalBarChartWidget("Efficacité Cache HTTP & Persistance TCP")
        cr_lay.addWidget(self.chart_perf)

        charts_row.addWidget(c_left, 1)
        charts_row.addWidget(c_right, 1)
        root.addLayout(charts_row, 1)

    @staticmethod
    def _fmt_bytes(num: int) -> str:
        if num < 1024:
            return f"{num} o"
        if num < 1024 * 1024:
            return f"{num / 1024:.1f} Ko"
        return f"{num / (1024 * 1024):.2f} Mo"

    def refresh_dashboard(self) -> None:
        logs = self.db.list_logs(limit=1000)
        hist = self.db.list_history(limit=500)
        c_stats = self.cache.get_stats()
        t_stats = self.tcp_pool.get_stats()
        p_stats = self.proxy.get_stats()

        self._cards["total_logs"].setText(str(len(logs)))
        self._cards["history_pages"].setText(str(len(hist)))
        self._cards["cache_hit_rate"].setText(f"{c_stats['hit_rate_percent']} %")
        self._cards["bytes_saved"].setText(self._fmt_bytes(c_stats["total_bytes_saved"]))
        self._cards["tcp_opened"].setText(str(t_stats["connections_established"]))
        self._cards["tcp_reused"].setText(str(t_stats["connections_reused"]))
        self._cards["proxy_reqs"].setText(str(p_stats["total_requests"]))
        self._cards["dns_avg"].setText(f"{self.dns.average_ms:.2f} ms")

        # Calcul réel de la distribution des codes HTTP
        c2xx = sum(1 for r in logs if 200 <= r["status_code"] < 300)
        c304 = sum(1 for r in logs if r["status_code"] == 304)
        c3xx = sum(1 for r in logs if 300 <= r["status_code"] < 400 and r["status_code"] != 304)
        c4xx = sum(1 for r in logs if 400 <= r["status_code"] < 500)
        c5xx = sum(1 for r in logs if r["status_code"] >= 500)

        self.chart_status.set_data(
            [
                ("2xx Succès (200/201/204)", c2xx, "#10B981"),
                ("304 Non modifié (Cache)", c304, "#F59E0B"),
                ("3xx Redirections (301/302)", c3xx, "#FB923C"),
                ("4xx Client / Auth (401/404/407)", c4xx, "#FB7185"),
                ("5xx Erreurs Serveur (500..504)", c5xx, "#EF4444"),
            ]
        )

        self.chart_perf.set_data(
            [
                ("Cache HIT directs", c_stats["hits"], "#34D399"),
                ("Revalidations 304", c_stats["revalidations_304"], "#FBBF24"),
                ("Cache MISS", c_stats["misses"], "#60A5FA"),
                ("TCP Établies", t_stats["connections_established"], "#F87171"),
                ("TCP Réutilisées (Keep-Alive)", t_stats["connections_reused"], "#22D3EE"),
            ]
        )

    def set_theme_mode(self, dark_mode: bool) -> None:
        self.chart_status.dark_mode = dark_mode
        self.chart_perf.dark_mode = dark_mode
        self.chart_status.update()
        self.chart_perf.update()
