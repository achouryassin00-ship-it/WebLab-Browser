"""Construction fidèle des diagrammes de séquence réseau et exportateur SVG vectoriel autonome."""

from __future__ import annotations

from dataclasses import dataclass
import html
from pathlib import Path

from weblab.models.network_models import ExchangeTrace, SequenceEvent

ALL_PARTICIPANTS: list[str] = ["Client", "Cache", "Proxy", "Serveur Web"]


@dataclass
class DiagramStep:
    index: int
    source: str
    target: str
    event_type: str
    label: str
    sublabel: str
    details: str
    color_hex: str
    dashed: bool
    is_self_note: bool
    status_code: int | None
    timestamp_ms: float


@dataclass
class SequenceDiagramModel:
    title: str
    subtitle: str
    participants: list[str]
    steps: list[DiagramStep]


def resolve_event_style(ev: SequenceEvent, dark_mode: bool = True) -> tuple[str, bool]:
    """Associe chaque événement réseau réel à une couleur sémantique fidèle aux schémas du cours."""
    et = ev.event_type
    code = ev.status_code

    # Établissement et Libération TCP en rouge vif comme dans CorrectionExerciceRS.pdf !
    if et in ("tcp_open", "tcp_close"):
        return ("#EF4444" if not dark_mode else "#F87171"), False
    if et == "tcp_reuse":
        return ("#0891B2" if not dark_mode else "#22D3EE"), True
    if et == "tls_handshake":
        return ("#7C3AED" if not dark_mode else "#A78BFA"), False
    if et == "cache_hit":
        return ("#059669" if not dark_mode else "#34D399"), False
    if et == "cache_miss":
        return ("#D97706" if not dark_mode else "#FBBF24"), True
    if et == "cache_revalidate":
        return ("#2563EB" if not dark_mode else "#60A5FA"), True
    if et == "http_request":
        return ("#1D4ED8" if not dark_mode else "#38BDF8"), False
    if et == "http_response":
        if code == 304:
            return ("#D97706" if not dark_mode else "#FBBF24"), False
        if code is not None and 200 <= code < 300:
            return ("#059669" if not dark_mode else "#34D399"), False
        if code is not None and 300 <= code < 400:
            return ("#EA580C" if not dark_mode else "#FB923C"), False
        if code is not None and code >= 400:
            return ("#DC2626" if not dark_mode else "#FB7185"), False
        return ("#475569" if not dark_mode else "#94A3B8"), False
    return ("#64748B" if not dark_mode else "#94A3B8"), True


def build_diagram_model(
    trace: ExchangeTrace | None,
    show_all_participants: bool = True,
    dark_mode: bool = True,
) -> SequenceDiagramModel:
    """Construit le modèle de diagramme exclusivement à partir des événements réellement capturés."""
    if trace is None:
        return SequenceDiagramModel(
            title="Aucun échange sélectionné",
            subtitle="Exécutez une requête HTTP, un scénario pédagogique ou naviguez sur une page pour générer le diagramme.",
            participants=list(ALL_PARTICIPANTS),
            steps=[],
        )

    if show_all_participants:
        participants = list(ALL_PARTICIPANTS)
    else:
        used: set[str] = {"Client", "Serveur Web"}
        for ev in trace.events:
            if ev.source in ALL_PARTICIPANTS:
                used.add(ev.source)
            if ev.target in ALL_PARTICIPANTS:
                used.add(ev.target)
        participants = [p for p in ALL_PARTICIPANTS if p in used]

    steps: list[DiagramStep] = []
    for idx, ev in enumerate(trace.events, start=1):
        src = ev.source if ev.source in participants else "Client"
        dst = ev.target if ev.target in participants else "Serveur Web"
        color, dashed = resolve_event_style(ev, dark_mode=dark_mode)
        is_note = ev.event_type == "note" or src == dst
        steps.append(
            DiagramStep(
                index=idx,
                source=src,
                target=dst,
                event_type=ev.event_type,
                label=ev.label,
                sublabel=ev.sublabel,
                details=ev.details,
                color_hex=color,
                dashed=dashed,
                is_self_note=is_note,
                status_code=ev.status_code,
                timestamp_ms=ev.timestamp_ms,
            )
        )

    subtitle = (
        f"Source : {trace.source_module} • Durée totale : {trace.total_elapsed_ms:.1f} ms • "
        f"TCP ouvertes : {trace.tcp_connections_opened} • TCP réutilisées : {trace.tcp_connections_reused} • "
        f"{len(steps)} événement(s) observé(s)"
    )
    return SequenceDiagramModel(
        title=trace.title or "Échange HTTP observé",
        subtitle=subtitle,
        participants=participants,
        steps=steps,
    )


def render_diagram_to_svg(
    trace: ExchangeTrace,
    show_all_participants: bool = True,
    dark_mode: bool = False,
) -> str:
    """Génère un document SVG vectoriel haute qualité fidèle aux schémas du cours de M. Mohamed Hadj Kacem."""
    model = build_diagram_model(trace, show_all_participants=show_all_participants, dark_mode=dark_mode)

    bg = "#0B1120" if dark_mode else "#FFFFFF"
    card_bg = "#131C31" if dark_mode else "#F8FAFC"
    border_col = "#334155" if dark_mode else "#CBD5E1"
    text_main = "#F8FAFC" if dark_mode else "#0F172A"
    text_muted = "#94A3B8" if dark_mode else "#475569"
    lifeline_col = "#334155" if dark_mode else "#CBD5E1"

    col_spacing = 250
    margin_x = 130
    header_y = 92
    first_step_y = 178
    row_height = 68

    num_cols = max(2, len(model.participants))
    width = max(920, margin_x * 2 + (num_cols - 1) * col_spacing)
    height = max(360, first_step_y + len(model.steps) * row_height + 90)

    col_x: dict[str, int] = {}
    for i, name in enumerate(model.participants):
        col_x[name] = margin_x + i * col_spacing

    svg_lines: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<defs>",
        '  <style type="text/css">',
        '    .title { font-family: "Segoe UI", system-ui, sans-serif; font-size: 18px; font-weight: 700; }',
        '    .subtitle { font-family: "Segoe UI", system-ui, sans-serif; font-size: 12px; }',
        '    .actor { font-family: "Segoe UI", system-ui, sans-serif; font-size: 14px; font-weight: 700; }',
        '    .msg { font-family: Consolas, "Courier New", monospace; font-size: 12.5px; font-weight: 700; }',
        '    .sub { font-family: "Segoe UI", system-ui, sans-serif; font-size: 11px; }',
        "  </style>",
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="{bg}" rx="12"/>',
        f'<text x="32" y="36" class="title" fill="{text_main}">{html.escape(model.title)}</text>',
        f'<text x="32" y="56" class="subtitle" fill="{text_muted}">{html.escape(model.subtitle)}</text>',
    ]

    # Dessiner les colonnes des participants et leurs lignes de vie
    bottom_y = height - 48
    for actor in model.participants:
        cx = col_x[actor]
        svg_lines.append(
            f'<line x1="{cx}" y1="{header_y + 42}" x2="{cx}" y2="{bottom_y}" '
            f'stroke="{lifeline_col}" stroke-width="2" stroke-dasharray="6,6"/>'
        )
        svg_lines.append(
            f'<rect x="{cx - 78}" y="{header_y}" width="156" height="42" rx="10" '
            f'fill="{card_bg}" stroke="{border_col}" stroke-width="1.8"/>'
        )
        svg_lines.append(
            f'<text x="{cx}" y="{header_y + 26}" text-anchor="middle" class="actor" fill="{text_main}">'
            f"{html.escape(actor)}</text>"
        )

    # Dessiner chaque étape réseau réelle
    for i, step in enumerate(model.steps):
        y = first_step_y + i * row_height
        col = step.color_hex
        dash_attr = ' stroke-dasharray="6,4"' if step.dashed else ""

        if step.is_self_note and step.source == step.target:
            cx = col_x[step.source]
            box_w = 340
            svg_lines.append(
                f'<rect x="{cx - box_w // 2}" y="{y - 18}" width="{box_w}" height="40" rx="8" '
                f'fill="{card_bg}" stroke="{col}" stroke-width="1.6"{dash_attr}/>'
            )
            svg_lines.append(
                f'<text x="{cx}" y="{y - 1}" text-anchor="middle" class="msg" fill="{col}">'
                f"{html.escape(step.label[:64])}</text>"
            )
            if step.sublabel:
                svg_lines.append(
                    f'<text x="{cx}" y="{y + 15}" text-anchor="middle" class="sub" fill="{text_muted}">'
                    f"{html.escape(step.sublabel[:72])}</text>"
                )
            continue

        if step.event_type == "note":
            # Bannière séparatrice pleine largeur (ex: Phase HTTP/1.0 vs Phase HTTP/1.1)
            x1 = margin_x - 40
            x2 = width - margin_x + 40
            mid = (x1 + x2) // 2
            svg_lines.append(
                f'<rect x="{x1}" y="{y - 16}" width="{x2 - x1}" height="32" rx="6" '
                f'fill="{card_bg}" stroke="{border_col}" stroke-width="1.2"/>'
            )
            svg_lines.append(
                f'<text x="{mid}" y="{y + 4}" text-anchor="middle" class="msg" fill="{text_main}">'
                f"{html.escape(step.label)}</text>"
            )
            continue

        x1 = col_x[step.source]
        x2 = col_x[step.target]
        going_right = x2 >= x1
        tip_x = x2 - 8 if going_right else x2 + 8
        arrow_pts = (
            f"{x2},{y} {x2 - 10},{y - 5} {x2 - 10},{y + 5}"
            if going_right
            else f"{x2},{y} {x2 + 10},{y - 5} {x2 + 10},{y + 5}"
        )

        svg_lines.append(
            f'<line x1="{x1}" y1="{y}" x2="{tip_x}" y2="{y}" stroke="{col}" stroke-width="2.4"{dash_attr}/>'
        )
        svg_lines.append(f'<polygon points="{arrow_pts}" fill="{col}"/>')

        mid_x = (x1 + x2) // 2
        label_txt = f"[{step.index}] {step.label}"
        if len(label_txt) > 78:
            label_txt = label_txt[:75] + "..."
        svg_lines.append(
            f'<text x="{mid_x}" y="{y - 9}" text-anchor="middle" class="msg" fill="{col}">'
            f"{html.escape(label_txt)}</text>"
        )
        if step.sublabel:
            sub_txt = step.sublabel if len(step.sublabel) <= 86 else step.sublabel[:83] + "..."
            svg_lines.append(
                f'<text x="{mid_x}" y="{y + 16}" text-anchor="middle" class="sub" fill="{text_muted}">'
                f"{html.escape(sub_txt)}</text>"
            )

    svg_lines.append(
        f'<text x="{width - 24}" y="{height - 14}" text-anchor="end" class="sub" fill="{text_muted}">'
        "Généré automatiquement par WebLab Browser (événements réseau réels)</text>"
    )
    svg_lines.append("</svg>")
    return "\n".join(svg_lines)


def save_diagram_svg(
    trace: ExchangeTrace,
    file_path: Path | str,
    show_all_participants: bool = True,
    dark_mode: bool = False,
) -> Path:
    out = Path(file_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    svg_content = render_diagram_to_svg(
        trace, show_all_participants=show_all_participants, dark_mode=dark_mode
    )
    out.write_text(svg_content, encoding="utf-8")
    return out
