"""DWG -> DXF through AutoCAD's headless core console (accoreconsole.exe).

ezdxf cannot read DWG, so the house-style extractor reads a DXF that AutoCAD writes.
The source DWG is never opened in place: it is copied to a work folder first.

Lessons baked in (each one cost a hung run):
- accoreconsole must get its switches unmangled. From Git-Bash, MSYS rewrites "/i" and
  "/s" into paths and the console just sits at "Command:". subprocess with a list avoids it.
- The script must use CRLF line ends and end with QUIT/Y, or the console waits for input.
- stdin is closed (DEVNULL) so a stray prompt fails fast instead of hanging.
"""
from __future__ import annotations

import os
import logging
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger(__name__)

ACCORE = Path(os.environ.get("ACCORE_EXE", r"C:\Program Files\Autodesk\AutoCAD 2023\accoreconsole.exe"))  # override per machine


class ConversionError(RuntimeError):
    pass


def dxfout_script(dxf_path: Path, version: str = "2018", precision: int = 16) -> str:
    """Script text for DXFOUT. Returned with CRLF line ends, as accoreconsole needs."""
    lines = ['(setvar "FILEDIA" 0)', "_.DXFOUT", f'"{dxf_path}"', "V", version, str(precision),
             "_.QUIT", "_Y", ""]
    return "\r\n".join(lines)


def dwg_to_dxf(dwg: Path, work_dir: Path, *, accore: Path = ACCORE, timeout_s: int = 900,
               overwrite: bool = False) -> Path:
    """Copy `dwg` into `work_dir` and write <stem>.dxf next to the copy. Returns the DXF path."""
    dwg = Path(dwg).resolve()
    work_dir = Path(work_dir).resolve()      # accoreconsole needs absolute /i and /s paths
    if not dwg.is_file():
        raise ConversionError(f"DWG not found: {dwg}")
    if dwg.read_bytes()[:4] != b"AC10":
        raise ConversionError(f"Not a DWG file (bad header): {dwg}")
    if not accore.is_file():
        raise ConversionError(f"accoreconsole not found at {accore}")
    work_dir.mkdir(parents=True, exist_ok=True)
    stem = "".join(c if c.isalnum() or c in "-_" else "_" for c in dwg.stem)
    copy, dxf, scr = work_dir / f"{stem}.dwg", work_dir / f"{stem}.dxf", work_dir / f"{stem}.scr"
    if dxf.exists() and not overwrite:
        log.info("reusing %s", dxf)
        return dxf
    shutil.copy2(dwg, copy)
    scr.write_bytes(dxfout_script(dxf).encode("ascii"))
    log.info("accoreconsole DXFOUT %s -> %s", dwg.name, dxf)
    try:
        r = subprocess.run([str(accore), "/i", str(copy), "/s", str(scr), "/l", "en-US"],
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(f"accoreconsole timed out after {timeout_s}s on {dwg.name}") from exc
    out = r.stdout.replace(b"\x00", b"").decode("utf-8", "replace")
    (work_dir / f"{stem}.accore.log").write_text(out, encoding="utf-8")
    if not dxf.is_file() or dxf.stat().st_size == 0:
        raise ConversionError(f"accoreconsole exit {r.returncode}, no DXF written; see {stem}.accore.log")
    return dxf
