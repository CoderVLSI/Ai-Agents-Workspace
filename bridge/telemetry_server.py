#!/usr/bin/env python3
"""Zero-external-dependency HTTP telemetry + static asset server for AI Agents Studio.

Endpoints:
  GET  /api/status             -> returns live bridge/agent_status.json
  POST /api/status             -> updates an agent's fields (status, current_task,
                                  active_file, progress_pct, cpu_pct, terminal_lines,
                                  code_snippet, etc.) atomically & refreshes PNGs
  GET  /api/screens/<name>.png -> serves assets/screens/<name>.png
  GET  /api/health             -> health check + available models/screens
  GET  /assets/...             -> serves workspace assets/ (with model/gltf-binary MIME)
  GET  / & /web_viewer/...     -> serves web_viewer/

Usage:
  python3 bridge/telemetry_server.py --port 8765
  python3 bridge/telemetry_server.py --port 8765 --simulate
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import mimetypes
import os
import random
import re
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
BRIDGE_DIR = ROOT_DIR / "bridge"
STATUS_PATH = BRIDGE_DIR / "agent_status.json"
SCREENS_DIR = ROOT_DIR / "assets" / "screens"
MODELS_DIR = ROOT_DIR / "assets" / "models"
WEB_VIEWER_DIR = ROOT_DIR / "web_viewer"
ASSETS_DIR = ROOT_DIR / "assets"

ALLOWED_AGENT_FIELDS = {
    "display_name",
    "provider",
    "role",
    "model_name",
    "accent_hex",
    "secondary_hex",
    "tertiary_hex",
    "status",
    "current_task",
    "active_file",
    "progress_pct",
    "cpu_pct",
    "mem_gb",
    "tokens_per_sec",
    "tasks_completed",
    "terminal_lines",
    "code_snippet",
    "throughput_history",
    "task_graph",
    "test_suite",
    "reasoning_trace",
}
VALID_STATUSES = {"working", "thinking", "idle"}

MIME_OVERRIDES = {
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".wasm": "application/wasm",
}

_STATUS_LOCK = threading.RLock()
_RENDER_LOCK = threading.Lock()
_ENABLE_RENDER = True

# Optional Pillow renderer import (server still works with zero external deps)
try:
    sys.path.insert(0, str(BRIDGE_DIR))
    import screen_renderer as _screen_renderer  # type: ignore
except Exception:
    _screen_renderer = None


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_status_file() -> Dict[str, Any]:
    with _STATUS_LOCK:
        with STATUS_PATH.open("r", encoding="utf-8") as fh:
            return json.load(fh)


def write_status_file(data: Dict[str, Any]) -> None:
    with _STATUS_LOCK:
        STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATUS_PATH.with_name(f".{STATUS_PATH.name}.{os.getpid()}.tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, STATUS_PATH)


def refresh_screens_safe() -> bool:
    if not _ENABLE_RENDER or _screen_renderer is None:
        return False
    if not _RENDER_LOCK.acquire(blocking=False):
        return False
    try:
        _screen_renderer.render_all(STATUS_PATH, SCREENS_DIR, dual_side_layout="landscape")
        return True
    except Exception as exc:
        sys.stderr.write(f"[telemetry] screen render warning: {exc}\n")
        return False
    finally:
        _RENDER_LOCK.release()


def _apply_agent_patch(agent: Dict[str, Any], patch: Dict[str, Any]) -> None:
    now = utc_now_iso()
    for key, val in patch.items():
        if key not in ALLOWED_AGENT_FIELDS:
            continue
        if key == "status":
            s = str(val).strip().lower()
            if s not in VALID_STATUSES:
                raise ValueError(f"Invalid status '{val}'. Expected one of {sorted(VALID_STATUSES)}")
            agent["status"] = s
        elif key == "progress_pct":
            agent["progress_pct"] = max(0, min(100, round(float(val), 1)))
        elif key == "cpu_pct":
            agent["cpu_pct"] = max(0.0, min(100.0, round(float(val), 1)))
        elif key == "tokens_per_sec":
            agent["tokens_per_sec"] = max(0, int(val))
        elif key == "tasks_completed":
            agent["tasks_completed"] = max(0, int(val))
        elif key == "terminal_lines":
            if isinstance(val, list):
                agent["terminal_lines"] = [str(x) for x in val][-20:]
        else:
            agent[key] = val

    if "log_line" in patch and patch["log_line"]:
        lines = list(agent.get("terminal_lines", []))
        lines.append(str(patch["log_line"]))
        agent["terminal_lines"] = lines[-20:]
    agent["updated_at"] = now


def update_status(payload: Dict[str, Any]) -> Dict[str, Any]:
    with _STATUS_LOCK:
        data = read_status_file()
        agents = data.setdefault("agents", {})
        now = utc_now_iso()

        # Format 1: {"agent": "codex", "status": "thinking", "current_task": "...", "log_line": "..."}
        if "agent" in payload:
            aid = str(payload["agent"]).strip().lower()
            if aid not in agents:
                raise KeyError(f"Unknown agent '{aid}'. Available: {sorted(agents.keys())}")
            patch = {k: v for k, v in payload.items() if k != "agent"}
            _apply_agent_patch(agents[aid], patch)
        # Format 2: {"agents": {"antigravity": {...}, "codex": {...}}}
        elif "agents" in payload and isinstance(payload["agents"], dict):
            for aid, patch in payload["agents"].items():
                key = str(aid).strip().lower()
                if key not in agents:
                    raise KeyError(f"Unknown agent '{key}'. Available: {sorted(agents.keys())}")
                if not isinstance(patch, dict):
                    raise ValueError(f"Patch for agent '{key}' must be an object")
                _apply_agent_patch(agents[key], patch)
        else:
            raise ValueError("Payload must include 'agent' or 'agents'")

        data["updated_at"] = now
        write_status_file(data)
    threading.Thread(target=refresh_screens_safe, daemon=True).start()
    return data


def _safe_resolve(base_dir: Path, rel_path: str) -> Optional[Path]:
    clean = unquote(rel_path).lstrip("/")
    if not clean or ".." in Path(clean).parts:
        return None
    target = (base_dir / clean).resolve()
    try:
        target.relative_to(base_dir.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


class TelemetryHandler(BaseHTTPRequestHandler):
    server_version = "AIAgentsTelemetry/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        sys.stderr.write(f"[telemetry] {self.address_string()} - {fmt % args}\n")

    def _add_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send_json(self, code: int, payload: Dict[str, Any], head_only: bool = False) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self._add_cors()
            self.end_headers()
            if not head_only:
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_file(self, path: Path, cache_control: str = "no-cache", head_only: bool = False) -> None:
        ext = path.suffix.lower()
        mime = MIME_OVERRIDES.get(ext) or mimetypes.guess_type(str(path))[0] or "application/octet-stream"
        data = path.read_bytes()
        try:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", cache_control)
            self._add_cors()
            self.end_headers()
            if not head_only:
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._add_cors()
        self.end_headers()

    def do_HEAD(self) -> None:
        self._handle_get(head_only=True)

    def do_GET(self) -> None:
        self._handle_get(head_only=False)

    def _handle_get(self, head_only: bool = False) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path == "/api/health":
            models = sorted(p.name for p in MODELS_DIR.glob("*.glb")) if MODELS_DIR.exists() else []
            screens = sorted(p.name for p in SCREENS_DIR.glob("*.png")) if SCREENS_DIR.exists() else []
            self._send_json(HTTPStatus.OK, {
                "ok": True,
                "renderer_available": _screen_renderer is not None and _ENABLE_RENDER,
                "models": models,
                "screens": screens,
                "time": utc_now_iso(),
            }, head_only=head_only)
            return

        if path == "/api/status":
            try:
                self._send_json(HTTPStatus.OK, read_status_file(), head_only=head_only)
            except FileNotFoundError:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "agent_status.json not found"}, head_only=head_only)
            return

        screen_match = re.fullmatch(r"/api/screens/([a-zA-Z0-9_-]+\.png)", path)
        if screen_match:
            target = _safe_resolve(SCREENS_DIR, screen_match.group(1))
            if target is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "screen PNG not found"}, head_only=head_only)
                return
            self._send_file(target, cache_control="no-store", head_only=head_only)
            return

        if path.startswith("/assets/"):
            rel = path[len("/assets/"):]
            target = _safe_resolve(ASSETS_DIR, rel)
            if target is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"asset not found: {path}"}, head_only=head_only)
                return
            self._send_file(target, cache_control="no-cache", head_only=head_only)
            return

        if path.startswith("/bridge/"):
            rel = path[len("/bridge/"):]
            target = _safe_resolve(BRIDGE_DIR, rel)
            if target is None or target.suffix.lower() not in (".json", ".txt"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"}, head_only=head_only)
                return
            self._send_file(target, cache_control="no-store", head_only=head_only)
            return

        if path in ("/", "/index.html", "/web_viewer", "/web_viewer/"):
            target = WEB_VIEWER_DIR / "index.html"
            if target.is_file():
                self._send_file(target, cache_control="no-cache", head_only=head_only)
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "web_viewer/index.html not built yet"}, head_only=head_only)
            return

        if path.startswith("/web_viewer/"):
            target = _safe_resolve(WEB_VIEWER_DIR, path[len("/web_viewer/"):])
            if target is not None:
                self._send_file(target, head_only=head_only)
                return

        target = _safe_resolve(WEB_VIEWER_DIR, path.lstrip("/"))
        if target is not None:
            self._send_file(target, head_only=head_only)
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"route not found: {path}"}, head_only=head_only)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path != "/api/status":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"POST not supported on {path}"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > 512_000:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("JSON body must be an object")
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
            return

        try:
            updated = update_status(payload)
        except KeyError as exc:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
            return
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.OK, {"ok": True, "status": updated})


def simulator_loop(interval_sec: float, stop_event: threading.Event) -> None:
    sim_tasks = {
        "antigravity": [
            ("Synthesizing 3D studio scene graph & multi-agent telemetry bridge", "web_viewer/index.html"),
            ("Routing live CanvasTexture updates across 7 named monitors", "web_viewer/index.html"),
            ("Coordinating GLB asset bounds and studio camera framing", "docs/art_bible.md"),
        ],
        "codex": [
            ("Validating GLB binary chunks, mesh names & HTTP MIME headers", "bridge/telemetry_server.py"),
            ("Running automated JSON schema & partial POST merge assertions", "tests/test_bridge_contract.py"),
            ("Checking upright UV orientation on workstation Screen_* planes", "bridge/screen_renderer.py"),
        ],
        "claude": [
            ("Calibrating warm walnut lighting, amber screen legibility & avatar silhouette", "docs/art_bible.md"),
            ("Refining contrast ratios and emissive balance across studio monitors", "bridge/screen_renderer.py"),
            ("Polishing HUD typography and warm-to-cool key light separation", "web_viewer/index.html"),
        ],
    }
    sim_logs = {
        "antigravity": [
            "SYNC  frame packet delivered to /api/status",
            "EXEC  camera preset matrix smoothed (damping 0.08)",
            "OK    all 3 agent avatar rigs breathing in phase",
            "INFO  CanvasTexture mipmaps disabled for crisp text",
        ],
        "codex": [
            "[PASS] GET /api/status latency 1.4ms",
            "[PASS] POST /api/status atomic replace OK",
            "[PASS] MIME model/gltf-binary confirmed",
            "[RUN ] verifying 1024x576 & 576x1024 PNG crispness",
        ],
        "claude": [
            "note: espresso-amber contrast ratio holds at 8.4:1",
            "tune: dome lamp warmth softened for eye comfort",
            "note: hub sparklines stay clean from 3m overview",
            "pass: walnut & terracotta harmonize with cyan glow",
        ],
    }

    rng = random.Random(42)
    tick = 0
    while not stop_event.wait(interval_sec):
        tick += 1
        try:
            with _STATUS_LOCK:
                data = read_status_file()
                agents = data.get("agents", {})
                now_stamp = dt.datetime.now(dt.timezone.utc).strftime("%H:%M:%S")
                for aid, agent in agents.items():
                    if aid not in sim_tasks:
                        continue
                    prog = float(agent.get("progress_pct", 50)) + rng.uniform(1.5, 4.5)
                    if prog >= 100.0:
                        prog = rng.uniform(18.0, 32.0)
                        agent["tasks_completed"] = int(agent.get("tasks_completed", 0)) + 1
                        task, afile = rng.choice(sim_tasks[aid])
                        agent["current_task"] = task
                        agent["active_file"] = afile
                    agent["progress_pct"] = round(prog, 1)

                    # Rotate realistic status occasionally
                    roll = (tick + hash(aid)) % 12
                    if roll in (0, 1):
                        agent["status"] = "thinking"
                    elif roll == 6:
                        agent["status"] = "idle"
                    else:
                        agent["status"] = "working"

                    base_cpu = 70.0 if agent["status"] == "working" else 42.0 if agent["status"] == "thinking" else 14.0
                    agent["cpu_pct"] = round(max(4.0, min(98.0, base_cpu + rng.uniform(-9.0, 11.0))), 1)
                    base_tps = 128 if aid == "antigravity" else 115 if aid == "codex" else 94
                    tps_mult = 1.0 if agent["status"] == "working" else 0.65 if agent["status"] == "thinking" else 0.12
                    agent["tokens_per_sec"] = max(0, int(base_tps * tps_mult + rng.randint(-12, 16)))

                    hist = list(agent.get("throughput_history", [50, 60]))
                    hist.append(max(10, min(100, int(agent["cpu_pct"] * 0.8 + rng.randint(5, 22)))))
                    agent["throughput_history"] = hist[-16:]

                    lines = list(agent.get("terminal_lines", []))
                    lines.append(f"[{now_stamp}] {rng.choice(sim_logs[aid])}")
                    agent["terminal_lines"] = lines[-12:]
                    agent["updated_at"] = utc_now_iso()

                data["updated_at"] = utc_now_iso()
                write_status_file(data)
            refresh_screens_safe()
        except Exception as exc:
            sys.stderr.write(f"[telemetry] simulator error: {exc}\n")


def main() -> int:
    global _ENABLE_RENDER
    parser = argparse.ArgumentParser(description="AI Agents Studio Telemetry & Asset Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765)")
    parser.add_argument("--simulate", action="store_true", help="Continuously simulate live agent updates")
    parser.add_argument("--sim-interval", type=float, default=3.0, help="Simulator interval in seconds")
    parser.add_argument("--no-render", action="store_true", help="Disable automatic Pillow PNG re-rendering")
    args = parser.parse_args()

    _ENABLE_RENDER = not args.no_render
    if _ENABLE_RENDER and _screen_renderer is not None and STATUS_PATH.is_file():
        threading.Thread(target=refresh_screens_safe, daemon=True).start()

    stop_event = threading.Event()
    if args.simulate:
        t = threading.Thread(target=simulator_loop, args=(max(0.5, args.sim_interval), stop_event), daemon=True)
        t.start()
        sys.stderr.write(f"[telemetry] simulator enabled (interval={args.sim_interval}s)\n")

    server = ThreadingHTTPServer((args.host, args.port), TelemetryHandler)
    sys.stderr.write(f"[telemetry] serving http://{args.host}:{args.port} (root={ROOT_DIR})\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        sys.stderr.write("\n[telemetry] shutting down...\n")
    finally:
        stop_event.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
