import asyncio
import hashlib
import os
from pathlib import Path

import pytest

from gl_kicad_mcp_lite import core, server


def test_relative_and_outside_root_paths_are_refused(tmp_path, monkeypatch):
    with pytest.raises(core.ToolInputError):
        core.run_drc("board.kicad_pcb")
    monkeypatch.setenv("GL_KICAD_MCP_ROOT", str(tmp_path / "ws"))
    (tmp_path / "ws").mkdir()
    with pytest.raises(core.ToolInputError):
        core.run_drc(str(tmp_path / "other.kicad_pcb"))


def test_network_paths_are_refused():
    with pytest.raises(core.ToolInputError, match="network"):
        core.run_drc("\\\\server\\share\\b.kicad_pcb")


def test_kicad_info_names_the_edition(kicad):
    i = core.kicad_info()
    assert i["footprint_libraries"] > 50 and "Lite" in i["edition"] and "itch.io" in i["pro"]


def test_find_footprints(kicad):
    r = core.find_footprints("0805 resistor")
    assert "Resistor_SMD:R_0805_2012Metric" in r["footprints"]
    with pytest.raises(core.ToolInputError):
        core.find_footprints("  ")


def test_drc_on_the_example_board_is_clean_and_board_unchanged(board):
    before = hashlib.sha256(Path(board).read_bytes()).hexdigest()
    d = core.run_drc(board)
    assert (d["errors"], d["unconnected"]) == (0, 0)
    assert hashlib.sha256(Path(board).read_bytes()).hexdigest() == before
    assert sorted(os.listdir(Path(board).parent)) == ["usb_light.kicad_pcb"]


def test_render_writes_png_and_respects_overwrite(board, tmp_path):
    out = tmp_path / "r.png"
    r = core.render_board(board, str(out), view="iso", width=600)
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and r["png_bytes"]
    with pytest.raises(core.ToolInputError):
        core.render_board(board, str(out))
    with pytest.raises(core.ToolInputError, match="view"):
        core.render_board(board, str(tmp_path / "x.png"), view="sideways")


def test_erc_on_a_kicad_demo(kicad, tmp_path):
    demos = core._share_dir() / "demos"
    sch = next(iter(sorted(demos.rglob("*.kicad_sch"))), None) if demos.is_dir() else None
    if sch is None:
        pytest.skip("KiCad demos not installed")
    import shutil
    shutil.copytree(sch.parent, tmp_path / "p")
    r = core.check_schematic(str(tmp_path / "p" / sch.name))
    assert set(r) >= {"errors", "warnings", "problems"}


def test_server_offers_exactly_the_five_read_only_tools():
    names = sorted(t.name for t in asyncio.run(server.mcp.list_tools()))
    assert names == ["check_schematic", "find_footprints", "kicad_info", "render_board", "run_drc"]
    assert "itch.io" in server.INSTRUCTIONS
