"""Command-line interface for the cloud-side dive tool."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import platform
import shutil
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .font import draw_text
from .png import Canvas, PNGError, parse_color
from .web import (
    DiveError,
    act,
    discover_browsers,
    observe,
    playwright_installed,
    playwright_version,
)

DEFAULT_SESSION_FILE = ".dive_session.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _read_log_lines(log_path: str | Path) -> list[str]:
    path = Path(log_path)
    if not path.is_file():
        return []
    return [line for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]


def _session_id(log_path: str | Path) -> str:
    """Return the stable session id for this log directory (creating state if needed)."""
    env_id = os.environ.get("DIVE_SESSION_ID", "").strip()
    if env_id:
        return env_id
    log = Path(log_path)
    state_path = log.resolve().parent / DEFAULT_SESSION_FILE
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        existing = str(state.get("session_id") or "").strip()
        if existing:
            return existing
    except (OSError, ValueError, TypeError):
        pass
    session_id = f"dive-{uuid.uuid4().hex[:16]}"
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(
            json.dumps({"session_id": session_id, "created_at": _utc_now()}, indent=2) + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass
    return session_id


def append_event(
    log_path: str | Path,
    action: str,
    result: dict,
    ok: bool = True,
    error: str | None = None,
) -> dict:
    """Append one deskdive-style JSON envelope to the JSONL log and return it."""
    log = Path(log_path)
    log.parent.mkdir(parents=True, exist_ok=True)
    session_id = _session_id(log)
    envelope = {
        "session_id": session_id,
        "seq": len(_read_log_lines(log)) + 1,
        "command_id": f"cmd-{uuid.uuid4().hex[:12]}",
        "timestamp": _utc_now(),
        "action": action,
        "ok": bool(ok),
        "result": result,
    }
    if error is not None:
        envelope["error"] = error
    with log.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(envelope, ensure_ascii=False) + "\n")
    return envelope


def _parse_annotation_ints(raw: str, count: int, flag: str, labels: tuple[str, ...]) -> tuple[int, ...]:
    parts = [part.strip() for part in raw.split(",")]
    if len(parts) != count or any(part == "" for part in parts):
        expected = ",".join(labels)
        raise DiveError(f"{flag} expects {count} integers: {expected}; got {raw!r}")
    try:
        return tuple(int(part) for part in parts)  # type: ignore[return-value]
    except ValueError as exc:
        expected = ",".join(labels)
        raise DiveError(f"{flag} expects {count} integers: {expected}; got {raw!r}") from exc


def _cmd_annotate(args) -> dict:
    color = parse_color(args.color)
    thickness = int(args.thickness)
    if thickness < 1:
        raise DiveError("--thickness must be at least 1")
    label_scale = int(args.scale)
    if label_scale < 1:
        raise DiveError("--scale must be at least 1")
    if not (args.box or args.circle or args.arrow or args.label):
        raise DiveError("add at least one of --box, --circle, --arrow or --label")
    source = Path(args.input)
    try:
        canvas = Canvas.from_png(source)
    except FileNotFoundError as exc:
        raise DiveError(f"input image not found: {source}") from exc
    except PNGError as exc:
        raise DiveError(f"could not read PNG {source}: {exc}") from exc
    except OSError as exc:
        raise DiveError(f"could not read PNG {source}: {exc}") from exc

    shapes: list[dict] = []
    for raw in args.box or []:
        x, y, width, height = _parse_annotation_ints(raw, 4, "--box", ("x", "y", "width", "height"))
        if width <= 0 or height <= 0:
            raise DiveError(f"--box width and height must be positive; got {raw!r}")
        canvas.draw_rect(x, y, width, height, color, thickness)
        shapes.append({"type": "box", "x": x, "y": y, "width": width, "height": height})
    for raw in args.circle or []:
        cx, cy, radius = _parse_annotation_ints(raw, 3, "--circle", ("cx", "cy", "radius"))
        if radius <= 0:
            raise DiveError(f"--circle radius must be positive; got {raw!r}")
        canvas.draw_circle(cx, cy, radius, color, thickness)
        shapes.append({"type": "circle", "cx": cx, "cy": cy, "radius": radius})
    for raw in args.arrow or []:
        x0, y0, x1, y1ÖX§zÍxë®Ü…ªìrëS…ëh¢V¥­æÊ¶§NŠÞiÛazjÞiÛh¢Z.¶›­‰ÙbrìûtÖ%øž•Û-v‹­¡÷ìzÞ¹ßª‹K][Y[Ý]]\Ý™HÜÚ]]™HŠBˆ™\Ý[HØœÙ\™Jˆ\™ÜË\›ˆ\™ÜË›Ý]ˆÚYX\™ÜËÚYˆZYÚX\™ÜËšZYÚˆ[Y[Ý]X\™ÜË[Y[Ý]ˆ˜XÚÙ[™X\™ÜË˜˜XÚÙ[™ˆ
Bˆ[Yˆ\™ÜË˜ÛÛ[X[™OH˜XÝŽ‚ˆYˆ\™ÜËÚYHÜˆ\™ÜËšZYÚH‚ˆ˜Z\ÙH]™Q\œ›Üˆ‹K]ÚY[™KZZYÚ]\Ý™HÜÚ]]™HŠBˆYˆ\™ÜË[Y[Ý]H‚ˆ˜Z\ÙH]™Q\œ›ÜŠ‹K][Y[Ý]]\Ý™HÜÚ]]™HŠBˆYˆ\™ÜËØZ]Û\È‚ˆ˜Z\ÙH]™Q\œ›ÜŠ‹K]ØZ][\È]\Ý™H™\›ÈÜˆ[Ü™HŠBˆYˆ\™ÜËš[È[™\™ÜË\WÝ^\È›Û™N‚ˆ˜Z\ÙH]™Q\œ›Üˆ‹KZ[È™YYÈK]\HVŠBˆ™\Ý[HXÝ
ˆ\™ÜË\›ˆ\™ÜË›Ý]ˆÛXÚÏX\™ÜË˜ÛXÚËˆ\WÝ^X\™ÜË\WÝ^ˆ[ÏX\™ÜËš[Ëˆ™\ÜÏX\™ÜËœ™\ÜËˆÚYX\™ÜËÚYˆZYÚX\™ÜËšZYÚˆ[Y[Ý]X\™ÜË[Y[Ý]ˆØZ]Û\ÏX\™ÜËØZ]Û\Ëˆ˜XÚÙ[™X\™ÜË˜˜XÚÙ[™ˆ
Bˆ[Yˆ\™ÜË˜ÛÛ[X[™OH˜[››Ý]HŽ‚ˆ™\Ý[HØÛYØ[››Ý]J\™ÜÊBˆ[Yˆ\™ÜË˜ÛÛ[X[™OHœÝ]\ÈŽ‚ˆ™\Ý[HØÛYÜÝ]\Ê\™ÜËÙ×Ü]
Bˆ[Yˆ\™ÜË˜ÛÛ[X[™OHœÝÜŽ‚ˆ™\Ý[HØÛYÜÝÜ
\™ÜËÙ×Ü]
Bˆ[ÙNˆÈ˜YÛXNˆ›ÈÛÝ™\ˆH\™Ü\œÙH™]™[È\Âˆ˜Z\ÙH]™Q\œ›ÜŠˆ[šÛ›ÝÛˆÛÛ[X[™Ø\™ÜË˜ÛÛ[X[™\ŸHŠBˆ^Ù\^Ù\[Ûˆ\È^Î‚ˆY\ÜØYÙHHÝŠ^ÊKœÝš\

HÜˆ^Ë—×ØÛ\Ü××Ë—×Û˜[YW×ÂˆžN‚ˆ[™[ÜHH\[™Ù]™[
Ù×Ü]\™ÜË˜ÛÛ[X[™ßKÚÏQ˜[ÙK\œ›Ü[Y\ÜØYÙJBˆ^Ù\^Ù\[Ûˆ\ÈÙ×Ù^Î‚ˆš[
ˆ™]™HØ\™ÜË˜ÛÛ[X[™NˆÛY\ÜØYÙ_H‹š[O\Þ\ËœÝ\œŠBˆš[
ˆ™]™NˆÛÝ[›ÝÜš]HÙÈÛÙ×Ü]NˆÛÙ×Ù^ßH‹š[O\Þ\ËœÝ\œŠBˆ™]\›ˆBˆš[
œÛÛ‹™[\Ê[™[ÜK[œÝ\™WØ\ØÚZOQ˜[ÙJJBˆš[
ˆ™]™HØ\™ÜË˜ÛÛ[X[™NˆÛY\ÜØYÙ_H‹š[O\Þ\ËœÝ\œŠBˆ™]\›ˆB‚ˆžN‚ˆ[™[ÜHH\[™Ù]™[
Ù×Ü]\™ÜË˜ÛÛ[X[™™\Ý[ÚÏUYJBˆ^Ù\^Ù\[Ûˆ\È^Î‚ˆš[
ˆ™]™HØ\™ÜË˜ÛÛ[X[™NˆÛÝ[›ÝÜš]HÙÈÛÙ×Ü]NˆÙ^ßH‹š[O\Þ\ËœÝ\œŠBˆ™]\›ˆBˆš[
œÛÛ‹™[\Ê[™[ÜK[œÝ\™WØ\ØÚZOQ˜[ÙJJBˆ™]\›ˆ‚‚šYˆ×Û˜[YW×ÈOH—×ÛXZ[—×ÈŽˆÈ˜YÛXNˆ›ÈÛÝ™\‚ˆ˜Z\ÙHÞ\Ý[Q^]
XZ[Š
JB