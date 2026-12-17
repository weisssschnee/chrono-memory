# -*- coding: utf-8 -*-
"""Local CORS HTTP Micro-Daemon + Cytoscape.js Enterprise Ontology Console (`127.0.0.1:18992`)."""
from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from chrono_memory.auto_extractor import ingest_dialogue_turn
from chrono_memory.engine import ChronoMemoryEngine
from chrono_memory.graph_projector import project_enterprise_cytoscape
from chrono_memory.ops_verifier import verify_workspace_topology
from chrono_memory.seed_demo import seed_demo_databases

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("CHRONO_DATA_DIR") or (PACKAGE_ROOT / ".chrono_data"))
DASHBOARD_FP = Path(__file__).resolve().parent / "dashboard.html"
CYTOSCAPE_JS_FP = Path(__file__).resolve().parent / "static" / "cytoscape.min.js"


def init_engines(data_dir: Path | None = None) -> dict[str, ChronoMemoryEngine]:
    d = data_dir or DATA_DIR
    if not (d / "enterprise_demo.db").exists():
        seed_demo_databases(d)
    return {
        "enterprise": ChronoMemoryEngine(d / "enterprise_demo.db"),
        "workspace": ChronoMemoryEngine(d / "workspace_ops.db"),
        "epistemic": ChronoMemoryEngine(d / "epistemic_world.db"),
    }


ENGINES: dict[str, ChronoMemoryEngine] = {}


def _get_engines() -> dict[str, ChronoMemoryEngine]:
    global ENGINES
    if not ENGINES:
        ENGINES = init_engines()
    return ENGINES


def _pick_engine_and_ns(db_name: str, namespace: str = "default") -> tuple[ChronoMemoryEngine, str]:
    engs = _get_engines()
    k = (db_name or "epistemic").strip().lower()
    ns = (namespace or "default").strip()
    if k in ("enterprise", "ontology", "quant", "quant_gov"):
        return engs["enterprise"], ("enterprise" if ns in ("", "default") else ns)
    if k in ("workspace", "ops"):
        return engs["workspace"], (ns or "default")
    return engs["epistemic"], (ns or "default")


class ChronoHttpHandler(BaseHTTPRequestHandler):
    server_version = "ChronoMemoryHTTP/2.3"

    def log_message(self, fmt: str, *args: Any) -> None:
        return

    def _send_bytes(self, code: int, body: bytes, content_type: str, cache_sec: int = 0) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Cache-Control", f"public, max-age={cache_sec}" if cache_sec > 0 else "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        self._send_bytes(code, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_OPTIONS(self) -> None:
        self._send_json(200, {"ok": True})

    def do_GET(self) -> None:
        engs = _get_engines()
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)

        if parsed.path in ("/", "/dashboard", "/ui"):
            html = DASHBOARD_FP.read_bytes() if DASHBOARD_FP.exists() else b"<h1>Dashboard missing</h1>"
            self._send_bytes(200, html, "text/html; charset=utf-8")
            return

        if parsed.path == "/static/cytoscape.min.js":
            if CYTOSCAPE_JS_FP.exists():
                self._send_bytes(200, CYTOSCAPE_JS_FP.read_bytes(), "application/javascript; charset=utf-8", cache_sec=86400)
            else:
                self._send_json(404, {"ok": False, "error": "cytoscape.min.js missing"})
            return

        if parsed.path == "/v1/enterprise_graph":
            viewer = (qs.get("viewer_id") or ["internal_quant"])[0]
            q = (qs.get("query") or [""])[0]
            cls_flt = (qs.get("class_filter") or [""])[0]
            max_n = int((qs.get("max_nodes") or ["180"])[0])
            res = project_enterprise_cytoscape(
                engs["enterprise"],
                viewer_id=viewer,
                query_text=q,
                class_filter=cls_flt,
                max_nodes=max_n,
            )
            self._send_json(200, res)
            return

        if parsed.path in ("/health", "/v1/status"):
            self._send_json(200, {"ok": True, "version": "2.3.0", "stores": {k: v.stats() for k, v in engs.items()}})
            return

        if parsed.path == "/v1/prompt_block":
            db = (qs.get("db") or ["epistemic"])[0]
            viewer = (qs.get("viewer_id") or [""])[0]
            q = (qs.get("query_text") or [""])[0]
            ns_raw = (qs.get("namespace") or ["default"])[0]
            top_k = int((qs.get("top_k") or ["8"])[0])
            eng, ns = _pick_engine_and_ns(db, ns_raw)
            res = eng.render_perspective_prompt(viewer_id=viewer, query_text=q, namespace=ns, top_k=top_k)
            self._send_json(200, {"ok": True, **res})
            return

        self._send_json(404, {"ok": False, "error": f"Unknown GET route: {parsed.path}"})

    def do_POST(self) -> None:
        engs = _get_engines()
        parsed = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(n).decode("utf-8") if n > 0 else "{}"
        try:
            body = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        eng, ns = _pick_engine_and_ns(str(body.get("db") or "epistemic"), str(body.get("namespace") or "default"))
        try:
            if parsed.path == "/v1/recall":
                res = eng.query(
                    query_text=str(body.get("query_text") or ""),
                    namespace=ns,
                    viewer_id=str(body.get("viewer_id") or "") or None,
                    as_of=str(body.get("as_of") or "") or None,
                    include_invalidated_history=bool(body.get("include_invalidated_history", False)),
                    top_k=int(body.get("top_k") or 8),
                )
                self._send_json(200, {"ok": True, **res})
                return

            if parsed.path == "/v1/prompt_block":
                res = eng.render_perspective_prompt(
                    viewer_id=str(body.get("viewer_id") or ""),
                    query_text=str(body.get("query_text") or ""),
                    namespace=ns,
                    as_of=str(body.get("as_of") or "") or None,
                    top_k=int(body.get("top_k") or 8),
                )
                self._send_json(200, {"ok": True, **res})
                return

            if parsed.path == "/v1/commit":
                res = eng.commit_fact(
                    src=str(body["src"]),
                    predicate=str(body["predicate"]),
                    dst=str(body["dst"]),
                    fact_text=str(body["fact_text"]),
                    subjective_claim=str(body.get("subjective_claim") or ""),
                    namespace=ns,
                    valid_at=str(body.get("valid_at") or "") or None,
                    exclusive_slot=bool(body.get("exclusive_slot", True)),
                    epistemic_mode=str(body.get("epistemic_mode") or "PUBLIC"),
                    witness_ids=list(body.get("witness_ids") or []),
                    holder_id=str(body.get("holder_id") or ""),
                    truth_status=str(body.get("truth_status") or "OBJECTIVE_TRUE"),
                    source="http_api",
                )
                self._send_json(200, {"ok": True, **res})
                return

            if parsed.path == "/v1/ingest_dialogue":
                res = ingest_dialogue_turn(
                    engine=eng,
                    dialogue_text=str(body.get("dialogue_text") or ""),
                    present_characters=list(body.get("present_characters") or []),
                    namespace=ns,
                    valid_at=str(body.get("valid_at") or "") or None,
                    mode=str(body.get("mode") or "auto"),
                )
                self._send_json(200, {"ok": True, **res})
                return

            if parsed.path == "/v1/verify_ops":
                res = verify_workspace_topology(engs["workspace"], namespace="default")
                self._send_json(200, {"ok": True, **res})
                return

            self._send_json(404, {"ok": False, "error": f"Unknown POST route: {parsed.path}"})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})


def serve(host: str = "127.0.0.1", port: int = 18992) -> None:
    _get_engines()
    srv = ThreadingHTTPServer((host, port), ChronoHttpHandler)
    print(f"ChronoMemory HTTP v2.3 Console listening on http://{host}:{port}/dashboard", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18992)
    args = ap.parse_args()
    serve(args.host, args.port)
