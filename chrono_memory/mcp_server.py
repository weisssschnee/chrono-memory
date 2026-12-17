# -*- coding: utf-8 -*-
"""9-Tool FastMCP Server for ChronoMemory Bitemporal & Epistemic GraphRAG (`mcp_server.py`)."""
from __future__ import annotations

import json

from chrono_memory.auto_extractor import ingest_dialogue_turn
from chrono_memory.graph_projector import project_enterprise_cytoscape
from chrono_memory.http_daemon import _get_engines, _pick_engine_and_ns
from chrono_memory.ops_verifier import verify_workspace_topology

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    FastMCP = None  # type: ignore[assignment]


def build_mcp_server():
    if FastMCP is None:
        raise RuntimeError("Install `mcp` (`pip install mcp`) to run the ChronoMemory FastMCP server.")
    mcp = FastMCP("chrono-memory")

    @mcp.tool()
    def chrono_status() -> str:
        """Inspect health, row counts, and active vs retired bitemporal edges across ChronoMemory stores."""
        engs = _get_engines()
        return json.dumps(
            {
                "engine": "ChronoMemory v2.3 (SQLite WAL Bitemporal + Epistemic GraphRAG + Row-Level Clearance)",
                "zero_docker": True,
                "stores": {k: v.stats() for k, v in engs.items()},
            },
            ensure_ascii=False,
            indent=2,
        )

    @mcp.tool()
    def chrono_core_blocks(db: str = "workspace", namespace: str = "default") -> str:
        """Read versioned Letta-style hot Core Memory Blocks."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        return json.dumps({"db": db, "namespace": ns, "blocks": eng.list_core_blocks(namespace=ns)}, ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_update_core_block(block_key: str, content: str, title: str = "", db: str = "workspace", namespace: str = "default") -> str:
        """Atomically update a versioned Core Memory Block with rollback history."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        return json.dumps(eng.upsert_core_block(block_key=block_key, content=content, title=title, namespace=ns), ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_commit_fact(
        src: str,
        predicate: str,
        dst: str,
        fact_text: str,
        subjective_claim: str = "",
        db: str = "workspace",
        namespace: str = "default",
        valid_at: str = "",
        exclusive_slot: bool = True,
        epistemic_mode: str = "PUBLIC",
        witness_ids: list[str] | None = None,
        holder_id: str = "",
        truth_status: str = "OBJECTIVE_TRUE",
    ) -> str:
        """Commit a bitemporal state edge (`[valid_at, invalid_at)`) with witness/belief epistemic ACL."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        res = eng.commit_fact(
            src=src,
            predicate=predicate,
            dst=dst,
            fact_text=fact_text,
            subjective_claim=subjective_claim,
            namespace=ns,
            valid_at=valid_at or None,
            exclusive_slot=exclusive_slot,
            epistemic_mode=epistemic_mode,
            witness_ids=witness_ids,
            holder_id=holder_id,
            truth_status=truth_status,
        )
        return json.dumps(res, ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_recall(
        query_text: str,
        db: str = "workspace",
        namespace: str = "default",
        viewer_id: str = "",
        as_of: str = "",
        include_invalidated_history: bool = False,
        top_k: int = 8,
    ) -> str:
        """Hybrid FTS5 + 256d Vector + Visible-Subgraph 2-Hop recall with point-in-time `as_of` & clearance gating."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        res = eng.query(
            query_text=query_text,
            namespace=ns,
            viewer_id=viewer_id or None,
            as_of=as_of or None,
            include_invalidated_history=include_invalidated_history,
            top_k=top_k,
        )
        return json.dumps(res, ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_render_perspective_prompt(
        viewer_id: str,
        query_text: str = "",
        db: str = "epistemic",
        namespace: str = "default",
        as_of: str = "",
        top_k: int = 8,
    ) -> str:
        """Render an injection-ready `<epistemic_world_state>` XML block isolated to `viewer_id`."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        res = eng.render_perspective_prompt(viewer_id=viewer_id, query_text=query_text, namespace=ns, as_of=as_of or None, top_k=top_k)
        return json.dumps(res, ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_ingest_dialogue(
        dialogue_text: str,
        present_characters: list[str] | None = None,
        db: str = "epistemic",
        namespace: str = "default",
        valid_at: str = "",
        mode: str = "auto",
    ) -> str:
        """Extract bitemporal & asymmetric belief edges from dialogue with witness-set clamping."""
        eng, ns = _pick_engine_and_ns(db, namespace)
        res = ingest_dialogue_turn(engine=eng, dialogue_text=dialogue_text, present_characters=present_characters, namespace=ns, valid_at=valid_at or None, mode=mode)
        return json.dumps(res, ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_project_ontology(viewer_id: str = "public_auditor", query_text: str = "", max_nodes: int = 120) -> str:
        """Project row-level clearance-filtered enterprise ontology subgraph (`public_auditor` vs `internal_quant`)."""
        engs = _get_engines()
        res = project_enterprise_cytoscape(engs["enterprise"], viewer_id=viewer_id, query_text=query_text, max_nodes=max_nodes)
        return json.dumps(res["stats"], ensure_ascii=False, indent=2)

    @mcp.tool()
    def chrono_verify_topology(namespace: str = "default") -> str:
        """Run read-only TCP & storage watermark probes and reconcile bitemporal infrastructure state."""
        engs = _get_engines()
        return json.dumps(verify_workspace_topology(engs["workspace"], namespace=namespace), ensure_ascii=False, indent=2)

    return mcp


if __name__ == "__main__":
    build_mcp_server().run()
