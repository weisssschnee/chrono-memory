# -*- coding: utf-8 -*-
"""Self-Verifying Infrastructure Topology Probe (`ops_verifier.py`)."""
from __future__ import annotations

import shutil
import socket
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chrono_memory.engine import ChronoMemoryEngine


@dataclass(frozen=True)
class InfraProbeSpec:
    service_id: str
    host: str = "127.0.0.1"
    port: int = 18992
    predicate: str = "RUNTIME_HEALTH"
    description: str = "ChronoMemory HTTP Console"


def tcp_alive(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def verify_workspace_topology(
    engine: ChronoMemoryEngine,
    probes: list[InfraProbeSpec] | None = None,
    *,
    disk_path: Path | None = None,
    namespace: str = "default",
) -> dict[str, Any]:
    """Run read-only TCP + storage watermark probes and commit bitemporal health transitions."""
    t0 = time.perf_counter()
    specs = probes if probes is not None else [
        InfraProbeSpec("ChronoMemory_HTTP_Console", "127.0.0.1", 18992, "RUNTIME_HEALTH", "Local GraphRAG Console"),
        InfraProbeSpec("Local_LLM_Inference_Endpoint", "127.0.0.1", 8000, "RUNTIME_HEALTH", "OpenAI-Compatible Gateway"),
    ]
    records: list[dict[str, Any]] = []
    for sp in specs:
        up = tcp_alive(sp.host, sp.port)
        dst = f"PORT_{sp.port}_ONLINE" if up else f"PORT_{sp.port}_STANDBY"
        ftxt = f"{sp.description} ({sp.host}:{sp.port}) status={dst}."
        res = engine.commit_fact(
            src=sp.service_id,
            predicate=sp.predicate,
            dst=dst,
            fact_text=ftxt,
            namespace=namespace,
            exclusive_slot=True,
            epistemic_mode="PUBLIC",
            source="ops_verifier",
        )
        records.append({"service_id": sp.service_id, "state": dst, "edge_id": res["edge_id"], "retired_prev": res.get("invalidated_edges", [])})

    target_disk = disk_path or Path.cwd()
    usage = shutil.disk_usage(target_disk)
    free_gb = round(usage.free / (1024 ** 3), 2)
    disk_state = "HEALTHY_WATERMARK" if free_gb >= 5.0 else "LOW_DISK_WARNING"
    d_res = engine.commit_fact(
        src="Workspace_Storage_Volume",
        predicate="STORAGE_WATERMARK",
        dst=disk_state,
        fact_text=f"Workspace volume free space measured at {free_gb} GiB ({disk_state}).",
        namespace=namespace,
        exclusive_slot=True,
        epistemic_mode="PUBLIC",
        source="ops_verifier",
    )
    records.append({"service_id": "Workspace_Storage_Volume", "state": disk_state, "free_gb": free_gb, "edge_id": d_res["edge_id"]})

    return {
        "verified_nodes": len(records),
        "records": records,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
