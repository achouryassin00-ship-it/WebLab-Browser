"""Tests des 17 scénarios pédagogiques hors-ligne et du générateur de diagrammes de séquence (SVG + PNG)."""

from __future__ import annotations

from pathlib import Path

from weblab.demo_server.scenarios import SCENARIOS_CATALOG
from weblab.diagrams.diagram_widget import SequenceCanvas
from weblab.diagrams.sequence_builder import build_diagram_model, save_diagram_svg


def test_all_17_pedagogical_scenarios_succeed_offline(lab_env) -> None:
    runner = lab_env["runner"]
    assert len(SCENARIOS_CATALOG) == 17

    for sc in SCENARIOS_CATALOG:
        result = runner.run(sc.scenario_id)
        assert result.primary_trace is not None, f"Trace manquante pour {sc.scenario_id}"
        assert result.primary_trace.error == "", f"Erreur dans {sc.scenario_id}: {result.primary_trace.error}"
        assert len(result.primary_trace.events) >= 2, f"Événements insuffisants pour {sc.scenario_id}"
        assert len(result.summary_markdown) > 30


def test_sequence_diagram_builder_svg_and_png_exports(lab_env, tmp_path: Path, qtbot) -> None:
    runner = lab_env["runner"]
    res = runner.run("proxy_407")
    trace = res.primary_trace

    model = build_diagram_model(trace, show_all_participants=True, dark_mode=True)
    assert model.participants == ["Client", "Cache", "Proxy", "Serveur Web"]
    assert len(model.steps) >= 5

    # Export SVG
    svg_file = save_diagram_svg(trace, tmp_path / "diag_407.svg", dark_mode=False)
    assert svg_file.exists()
    svg_txt = svg_file.read_text(encoding="utf-8")
    assert "<svg" in svg_txt
    assert "407" in svg_txt
    assert "Serveur Web" in svg_txt

    # Export PNG via SequenceCanvas
    canvas = SequenceCanvas()
    qtbot.addWidget(canvas)
    canvas.set_model(model)
    png_file = canvas.render_to_png(tmp_path / "diag_407.png")
    assert png_file.exists()
    assert png_file.stat().st_size > 5000
