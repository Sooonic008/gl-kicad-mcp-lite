"""GL KiCad MCP Lite - MCP server (stdio). Run: gl-kicad-mcp-lite  or  python -m gl_kicad_mcp_lite"""
from __future__ import annotations

from typing import Any, Literal

import anyio
from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ToolError

from . import __version__, core

INSTRUCTIONS = """GL KiCad MCP Lite checks and looks at KiCad projects in the background (no KiCad window).
All paths must be absolute; existing output files are only replaced with overwrite=true. Units are millimetres.
Tools: kicad_info, find_footprints (search KiCad's footprint libraries), run_drc (design rule check with
positions), render_board (3D picture you can look at), check_schematic (ERC on a .kicad_sch).
Lite never changes a board. Placing parts, routing, copper pours and the JLCPCB/PCBWay fab package are in
GL KiCad MCP Pro: """ + core.PRO_URL

mcp = MCPServer("GL KiCad MCP Lite", instructions=INSTRUCTIONS, version=__version__)


async def _call(fn, *args, **kwargs):
    try:
        return await anyio.to_thread.run_sync(lambda: fn(*args, **kwargs))
    except (core.ToolInputError, core.KiCadError, FileNotFoundError, PermissionError) as exc:
        raise ToolError(str(exc)) from exc


@mcp.tool()
async def kicad_info() -> dict[str, Any]:
    """Show which KiCad and version is used, how many footprint libraries were found and the workspace limit."""
    return await _call(core.kicad_info)


@mcp.tool()
async def find_footprints(query: str, limit: int = 30) -> dict[str, Any]:
    """Search KiCad's installed footprint libraries. All words must match, e.g. '0805 resistor', 'sot-23',
    'usb c receptacle'. Returns ids in the form Library:Footprint."""
    return await _call(core.find_footprints, query, limit)


@mcp.tool()
async def run_drc(board_path: str) -> dict[str, Any]:
    """Run KiCad's design rule check on a .kicad_pcb: errors, warnings and unconnected items, each with type,
    message and position in mm. The board itself is not changed."""
    return await _call(core.run_drc, board_path)


@mcp.tool()
async def render_board(board_path: str, output_path: str, view: Literal["top", "bottom", "iso", "iso_back"] = "top",
                       width: int = 1200, overwrite: bool = False):
    """Render a photo-like 3D picture of the board (PNG) and show it to you. view: top, bottom, iso, iso_back."""
    res = await _call(core.render_board, board_path, output_path, view, width, None, overwrite)
    data = res.pop("png_bytes")
    return [Image(data=data, format="png"), f"saved {res['output_path']} (view {res['view']})"]


@mcp.tool()
async def check_schematic(schematic_path: str) -> dict[str, Any]:
    """Run KiCad's electrical rules check (ERC) on a .kicad_sch: errors and warnings with type and message."""
    return await _call(core.check_schematic, schematic_path)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
