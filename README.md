# GL KiCad MCP Lite

Let Claude, Cursor or any MCP client check your KiCad boards. Ask "run the DRC on my board and show me the
problems", and your assistant gets every error with its position in mm, plus a 3D render it can look at itself.

![USB-C LED board rendered by render_board](beispiel/usb_light_iso.png)

KiCad runs in the background through `kicad-cli`, so no KiCad window has to be open and no KiCad plugin is needed.
Lite reads your files and never changes a board.

## Tools

| Tool | What it does |
|---|---|
| `kicad_info` | KiCad version, footprint libraries found, workspace limit |
| `find_footprints` | Search KiCad's footprint libraries: `0805 resistor`, `usb c`, `sot-23` |
| `run_drc` | KiCad's design rule check: errors, warnings and unconnected items, each with its position |
| `render_board` | Photo-like 3D render (top, bottom, iso, iso_back), returned to the assistant as an image |
| `check_schematic` | ERC on a `.kicad_sch`: errors and warnings with type and message |

## Install

Needs KiCad 9 or 10 ([kicad.org](https://www.kicad.org/download/)) and Python 3.10 or newer.

```bash
git clone https://github.com/Sooonic008/gl-kicad-mcp-lite
cd gl-kicad-mcp-lite
pip install .
```

**Claude Code**

```bash
claude mcp add gl-kicad-lite -- gl-kicad-mcp-lite
```

**Claude Desktop / Cursor** (`claude_desktop_config.json` or `.cursor/mcp.json`)

```json
{
  "mcpServers": {
    "gl-kicad-lite": {
      "command": "gl-kicad-mcp-lite",
      "env": { "GL_KICAD_MCP_ROOT": "C:/Users/you/Projects/pcb" }
    }
  }
}
```

| Variable | Use |
|---|---|
| `GL_KICAD_BIN` | Folder that holds `kicad-cli` if KiCad is not in a standard place |
| `GL_KICAD_MCP_ROOT` | Optional workspace: every file the tools touch must be inside it |

## Your files stay safe

- Every check and render runs on a private copy, with its own KiCad settings folder. Your board, your project
  and your KiCad preferences stay exactly as they are.
- Network paths are refused; with `GL_KICAD_MCP_ROOT` set, nothing outside that folder is read or written.
- An existing PNG is only replaced when the call says `overwrite: true`.

## Tests

```bash
pip install ".[test]"
pytest
```

8 tests run against your real KiCad, including a clean DRC on the example board in `beispiel/` and a check that
the board file is byte-for-byte unchanged afterwards.

## Want your assistant to build the board too?

**[GL KiCad MCP Pro](https://gl-tools.itch.io/gl-kicad-mcp-pro?utm_source=github&utm_medium=lite)** adds 15 more
tools: new boards with outline and mounting holes, placing parts with their nets, pad-to-pad tracks, vias,
copper pours, and one call that writes the Gerber and drill zip plus `bom.csv` and `positions.csv` for JLCPCB
or PCBWay, after a DRC that must pass. The example board above was placed, routed and checked by Claude Code
with Pro, ending at 0 DRC errors and 0 unconnected items.

## License

MIT, see [LICENSE](LICENSE). Made by [GL Tools](https://www.gltools.de/en/?utm_source=github&utm_medium=lite).
