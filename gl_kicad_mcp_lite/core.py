"""GL KiCad MCP Lite - free, read-only KiCad tools for AI assistants (MIT).
Checks every input, then runs kicad-cli on a private copy of your file. No KiCad window, no plugin.

Lite checks and looks: find_footprints, run_drc, render_board, check_schematic.
Building and routing boards and the one-call JLCPCB package are in GL KiCad MCP Pro:
https://gl-tools.itch.io/gl-kicad-mcp-pro?utm_source=github&utm_medium=lite
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PRO_URL = "https://gl-tools.itch.io/gl-kicad-mcp-pro?utm_source=github&utm_medium=lite"

BOARD_EXT = {".kicad_pcb"}


SCH_EXT = {".kicad_sch"}


VIEWS = {"top": ("top", None), "bottom": ("bottom", None), "iso": ("top", "-50,0,35"),
         "iso_back": ("top", "-50,0,215")}


_CANDIDATES = [r"C:\Program Files\KiCad\10.0\bin", r"C:\Program Files\KiCad\9.0\bin",
               "/Applications/KiCad/KiCad.app/Contents/MacOS", "/usr/bin", "/usr/local/bin"]


class ToolInputError(ValueError):
    """The request itself is wrong (path, size, name) - the message says how to fix it."""


class KiCadError(RuntimeError):
    """KiCad is missing or failed."""


def _workspace_root() -> Path | None:
    root = os.environ.get("GL_KICAD_MCP_ROOT", "").strip()
    return Path(root).resolve() if root else None


def _check_path(path: str, *, exts: set[str] | None = None, must_exist: bool = False,
                label: str = "path") -> Path:
    if not isinstance(path, str) or not path.strip():
        raise ToolInputError(f"{label} is empty - pass an absolute file path")
    if path.strip().startswith(("\\\\", "//")):
        raise ToolInputError(f"{label} '{path}' is a network path - use a local folder")
    raw = Path(path.strip())
    if not raw.is_absolute():
        raise ToolInputError(f"{label} must be an absolute path, got '{path}'")
    p = raw.resolve()
    root = _workspace_root()
    if root is not None and p != root and root not in p.parents:
        raise ToolInputError(f"{label} '{p}' is outside the allowed workspace '{root}' (GL_KICAD_MCP_ROOT)")
    if exts is not None and p.suffix.lower() not in exts:
        raise ToolInputError(f"{label} must end with {' or '.join(sorted(exts))}, got '{p.name}'")
    if must_exist and not p.is_file():
        raise ToolInputError(f"{label}: file not found: {p}")
    return p


def _check_output(path: str, exts: set[str], overwrite: bool, label: str = "output_path") -> Path:
    p = _check_path(path, exts=exts, label=label)
    if p.exists() and p.is_dir():
        raise ToolInputError(f"{label} '{p}' is a folder")
    if p.exists() and not overwrite:
        raise ToolInputError(f"{label} '{p}' already exists - pass overwrite=true to replace it")
    return p


def _board(path: str) -> Path:
    return _check_path(path, exts=BOARD_EXT, must_exist=True, label="board_path")


def _place(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.name}.gl-tmp")
    shutil.copyfile(src, tmp)
    os.replace(tmp, dst)


def find_kicad() -> dict[str, str]:
    """Returns {"cli": kicad-cli, "python": KiCad's Python with pcbnew, "bin": folder}."""
    env = os.environ.get("GL_KICAD_BIN", "").strip()
    dirs = [Path(env)] if env else []
    found = shutil.which("kicad-cli")
    if found:
        dirs.append(Path(found).parent)
    if os.name == "nt":
        for base in (Path(r"C:\Program Files\KiCad"), Path.home() / "AppData" / "Local" / "Programs" / "KiCad"):
            if base.is_dir():
                dirs += [p / "bin" for p in sorted(base.iterdir(), reverse=True)]
    dirs += [Path(c) for c in _CANDIDATES]
    for d in dirs:
        cli = d / ("kicad-cli.exe" if os.name == "nt" else "kicad-cli")
        if not cli.is_file():
            continue
        py = d / ("python.exe" if os.name == "nt" else "python3")
        if not py.is_file():
            mac = d.parent / "Frameworks" / "Python.framework" / "Versions" / "Current" / "bin" / "python3"
            py = mac if mac.is_file() else Path(shutil.which("python3") or "")
        return {"cli": str(cli), "python": str(py), "bin": str(d)}
    raise KiCadError("KiCad not found. Install KiCad 9 or 10 from kicad.org, or set GL_KICAD_BIN to the folder "
                     "that holds kicad-cli(.exe)")


def _share_dir() -> Path:
    k = find_kicad()
    for cand in (Path(k["bin"]).parent / "share" / "kicad", Path(k["bin"]).parent / "SharedSupport",
                 Path("/usr/share/kicad")):
        if (cand / "footprints").is_dir():
            return cand
    raise KiCadError("KiCad's footprint libraries were not found next to kicad-cli")


def _footprint_dirs() -> list[Path]:
    dirs = [_share_dir() / "footprints"]
    extra = os.environ.get("GL_KICAD_MCP_FOOTPRINTS", "").strip()
    dirs += [Path(x) for x in extra.split(os.pathsep) if x]
    return [d for d in dirs if d.is_dir()]


def _private_home() -> Path:
    base = os.environ.get("GL_KICAD_MCP_PROFILE", "").strip()
    if base:
        home = Path(base)
    else:                                  # one folder per user: /tmp is shared on Linux and macOS
        import getpass
        try:
            user = "".join(ch for ch in getpass.getuser() if ch.isalnum() or ch in "-_") or "user"
        except Exception:
            user = "user"
        home = Path(tempfile.gettempdir()) / f"gl_kicad_mcp_profile_{user}"
    for sub in ("config", "documents", "jobs"):
        (home / sub).mkdir(parents=True, exist_ok=True)
    return home


def _env(home: Path) -> dict[str, str]:
    env = dict(os.environ)
    env.update({"KICAD_CONFIG_HOME": str(home / "config"), "KICAD_DOCUMENTS_HOME": str(home / "documents"),
                "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    for k in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV"):     # our venv must not leak into KiCad's Python
        env.pop(k, None)
    return env


_FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def _cli(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    k = find_kicad()
    try:
        r = subprocess.run([k["cli"], *args], capture_output=True, timeout=timeout, env=_env(_private_home()),
                           stdin=subprocess.DEVNULL, creationflags=_FLAGS)
    except subprocess.TimeoutExpired:
        raise KiCadError(f"kicad-cli {args[0]} {args[1] if len(args) > 1 else ''} did not finish in {timeout} s") \
            from None
    if r.returncode not in (0, 5):          # 5 = DRC/ERC found violations and --exit-code-violations is off
        tail = (r.stderr or r.stdout or b"").decode("utf-8", "replace").strip().splitlines()[-5:]
        raise KiCadError(f"kicad-cli failed (exit {r.returncode}): " + " | ".join(tail))
    return r


def _readonly_copy(board: Path, work: Path) -> Path:
    """kicad-cli gets its own copy, so it never writes next to the user's file."""
    dst = work / board.name
    shutil.copyfile(board, dst)
    for ext in (".kicad_pro", ".kicad_dru"):
        if board.with_suffix(ext).is_file():
            shutil.copyfile(board.with_suffix(ext), dst.with_suffix(ext))
    return dst


def _workdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="glkc_cli_", dir=_private_home() / "jobs"))


# --------------------------------------------------------------------------- tools

def kicad_info() -> dict[str, Any]:
    k = find_kicad()
    ver = _cli("version").stdout.decode().strip()
    libs = sum(1 for d in _footprint_dirs() for _ in d.glob("*.pretty"))
    root = _workspace_root()
    return {"kicad_version": ver, "kicad_cli": k["cli"], "footprint_libraries": libs,
            "workspace_root": str(root) if root else None, "edition": "Lite (read-only)", "pro": PRO_URL}


def find_footprints(query: str, limit: int = 30) -> dict[str, Any]:
    words = [w.lower() for w in re.split(r"\s+", query or "") if w]
    if not words:
        raise ToolInputError("query is empty - try '0805 resistor', 'usb c', 'sot-23' or 'pin header 1x04'")
    syn = {"resistor": "r_", "capacitor": "c_", "led": "led", "header": "pinheader", "usb": "usb", "button": "sw"}
    hits: list[str] = []
    for d in _footprint_dirs():
        for lib in sorted(d.glob("*.pretty")):
            for f in sorted(lib.glob("*.kicad_mod")):
                hay = f"{lib.stem}:{f.stem}".lower().replace(" ", "")
                if all((w in hay) or (syn.get(w, "\0") in hay) for w in words):
                    hits.append(f"{lib.stem}:{f.stem}")
    limit = max(1, min(int(limit), 200))
    return {"footprints": hits[:limit], "total": len(hits)}


def run_drc(board_path: str) -> dict[str, Any]:
    p = _board(board_path)
    work = _workdir()
    try:
        b = _readonly_copy(p, work)
        rep = work / "drc.json"
        _cli("pcb", "drc", "--format", "json", "--units", "mm", "--severity-all", "-o", str(rep), str(b))
        d = json.loads(rep.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    problems = []
    for v in d.get("violations", []):
        items = v.get("items") or []
        at = items[0].get("pos") if items else None
        problems.append({"type": v.get("type"), "severity": v.get("severity"), "message": v.get("description"),
                         "at_mm": [round(at["x"], 3), round(at["y"], 3)] if at else None,
                         "items": [i.get("description") for i in items][:3]})
    problems.sort(key=lambda x: (x["severity"] != "error", x["type"] or ""))
    unconnected = d.get("unconnected_items", [])
    return {"errors": sum(1 for x in problems if x["severity"] == "error"),
            "warnings": sum(1 for x in problems if x["severity"] == "warning"),
            "unconnected": len(unconnected),
            "unconnected_items": [[i.get("description") for i in (u.get("items") or [])] for u in unconnected][:20],
            "problems": problems[:60]}


def render_board(board_path: str, output_path: str, view: str = "top", width: int = 1200, height: int | None = None,
                 overwrite: bool = False) -> dict[str, Any]:
    if view not in VIEWS:
        raise ToolInputError(f"view must be one of {', '.join(VIEWS)}")
    out = _check_output(output_path, {".png"}, overwrite)
    p = _board(board_path)
    w = int(width)
    if not 200 <= w <= 4000:
        raise ToolInputError("width must be between 200 and 4000 pixels")
    h = int(height) if height else int(w * 0.7)
    side, rot = VIEWS[view]
    work = _workdir()
    try:
        b = _readonly_copy(p, work)
        img = work / "render.png"
        args = ["pcb", "render", "-o", str(img), "--width", str(w), "--height", str(h), "--side", side,
                "--quality", "high", "--background", "opaque"]
        if rot:
            args += ["--rotate", rot, "--perspective", "--zoom", "0.85"]
        _cli(*args, str(b))
        _place(img, out)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    data = out.read_bytes()
    return {"output_path": str(out), "view": view, "png_bytes": data}


def check_schematic(schematic_path: str) -> dict[str, Any]:
    s = _check_path(schematic_path, exts=SCH_EXT, must_exist=True, label="schematic_path")
    work = _workdir()
    try:
        dst = work / s.name
        shutil.copytree(s.parent, work / "proj", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("*.zip", "*-backups", ".git"))
        dst = work / "proj" / s.name
        rep = work / "erc.json"
        _cli("sch", "erc", "--format", "json", "--units", "mm", "--severity-all", "-o", str(rep), str(dst))
        d = json.loads(rep.read_text(encoding="utf-8"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    problems = []
    for sheet in d.get("sheets", []):
        for v in sheet.get("violations", []):
            items = v.get("items") or []
            problems.append({"type": v.get("type"), "severity": v.get("severity"), "message": v.get("description"),
                             "sheet": sheet.get("path"), "items": [i.get("description") for i in items][:3]})
    return {"errors": sum(1 for x in problems if x["severity"] == "error"),
            "warnings": sum(1 for x in problems if x["severity"] == "warning"), "problems": problems[:60]}
