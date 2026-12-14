import os
import shutil
from pathlib import Path

import pytest

from gl_kicad_mcp_lite import core

HERE = Path(__file__).resolve().parent.parent


@pytest.fixture
def kicad():
    try:
        return core.find_kicad()
    except core.KiCadError:
        pytest.skip("KiCad not installed - set GL_KICAD_BIN")


@pytest.fixture
def board(kicad, tmp_path, monkeypatch):
    monkeypatch.delenv("GL_KICAD_MCP_ROOT", raising=False)
    dst = tmp_path / "usb_light.kicad_pcb"
    shutil.copyfile(HERE / "beispiel" / "usb_light.kicad_pcb", dst)
    return str(dst)
