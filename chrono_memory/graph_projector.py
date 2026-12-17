# -*- coding: utf-8 -*-
"""Fast Subgraph & Cytoscape.js Projector for Enterprise Ontology + Bitemporal Hybrid GraphRAG."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from chrono_memory.engine import ChronoMemoryEngine

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
AUDIT_FP = PACKAGE_ROOT / ".chrono_data" / "latest_enterprise_audit.json"

CLASS_PRIORITY: dict[str, int] = {
    "HazardTrap": 100,
    "DataRepository": 95,
    "TemporalTier": 90,
    "FactorProject": 88,
    "AgentSession": 70,
    "AlphaFactor": 60,
    "MarketField": 50,
}


def project_enterprise_cytoscape(
    engine: ChronoMemoryEngine,
    *,
    viewer_id: str = "internal_quant",
    query_text: str = "",
    class_filter: str = "",
    max_nodes: int = 180,
) -> dict[str, Any]:
    """Project row-level clearance-filtered enterprise ontology subgraph for Cytoscape.js."""
    t0 = time.perf_counter()
    v_norm = (viewer_id or "internal_quant").strip()
    is_public_only = v_norm.lower() in ("public_auditor", "external", "public", "guest")
    max_n = max(30, min(int(max_nodes or 180), 700))
    cls_flt = (class_filter or "").strip()

    with engine._lock, engine._connect() as con:
        ent_rows = con.execute(
            "SELECT entity_id, name, entity_type, summary, attrs_json FROM entities WHERE namespace='enterprise'"
        ).fetchall()
        edg_rows = con.execute(
            "SELECT edge_id, src_id, predicate, dst_id, fact_text, valid_at, invalid_at, epistemic_mode, witness_json "
            "FROM bitemporal_edges WHERE namespace='enterprise' AND invalid_at IS NULL"
        ).fetchall()

    # 1. Row-Level IP Clearance Gate (Physical Node + Edge Masking)
    visible_entities: dict[str, dict[str, Any]] = {}
    masked_p0_entities = 0
    for r in ent_rows:
        attrs = json.loads(r["attrs_json"] or "{}")
        clr = str(attrs.get("clearance") or "PUBLIC_GOVERNANCE")
        if is_public_only and clr != "PUBLIC_GOVERNANCE":
            masked_p0_entities += 1
            continue
        eid = str(r["entity_id"])
        visible_entities[eid] = {
            "id": eid,
            "label": str(r["name"]),
            "entity_class": str(r["entity_type"]),
            "clearance": clr,
            "summary": str(r["summary"]),
            "attrs": attrs,
        }

    visible_edges: list[dict[str, Any]] = []
    masked_p0_edges = 0
    degree: dict[str, int] = {}
    adj_edges: dict[str, list[dict[str, Any]]] = {}

    for r in edg_rows:
        ep_mode = str(r["epistemic_mode"] or "PUBLIC").upper()
        wits = json.loads(r["witness_json"] or "[]")
        if is_public_only and ep_mode != "PUBLIC" and v_norm not in wits:
            masked_p0_edges += 1
            continue
        u, v = str(r["src_id"]), str(r["dst_id"])
        if u not in visible_entities or v not in visible_entities:
            masked_p0_edges += 1
            continue
        e_obj = {
            "id": str(r["edge_id"]),
            "source": u,
            "target": v,
            "predicate": str(r["predicate"]),
            "fact_text": str(r["fact_text"]),
            "valid_at": str(r["valid_at"]),
            "clearance": "PUBLIC_GOVERNANCE" if ep_mode == "PUBLIC" else "INTERNAL_ALPHA_P0",
        }
        visible_edges.append(e_obj)
        degree[u] = degree.get(u, 0) + 1
        degree[v] = degree.get(v, 0) + 1
        adj_edges.setdefault(u, []).append(e_obj)
        adj_edges.setdefault(v, []).append(e_obj)

    # 2. Optional Hybrid FTS5 + 256d Vector + 2-Hop Recall Highlight
    recall_hits: list[dict[str, Any]] = []
    highlight_nodes: set[str] = set()
    highlight_edges: set[str] = set()
    recall_ms = 0.0

    q_clean = (query_text or "").strip()
    if q_clean:
        q_res = engine.query(
            query_text=q_clean,
            namespace="enterprise",
            viewer_id="public_auditor" if is_public_only else "internal_quant",
            top_k=16,
            graph_hops=2,
        )
        recall_ms = float(q_res.get("latency_ms") or 0.0)
        for hit in q_res.get("results") or []:
            if hit["src_id"] in visible_entities and hit["dst_id"] in visible_entities:
                recall_hits.append(hit)
                highlight_edges.add(hit["edge_id"])
                highlight_nodes.add(hit["src_id"])
                highlight_nodes.add(hit["dst_id"])

        # Also match direct entity ID/label/summary substring hits
        q_low = q_clean.lower()
        for eid, ent in visible_entities.items():
            if q_low in eid.lower() or q_low in ent["label"].lower() or q_low in ent["summary"].lower():
                highlight_nodes.add(eid)
                if len(highlight_nodes) >= 65:
                    break

    # 3. Subgraph Selection for Smooth Interactive Cytoscape Layout
    selected_ids: set[str] = set()
    if highlight_nodes:
        selected_ids.update(highlight_nodes)
        # Expand 1-hop structural context around highlighted nodes so causal chains render completely
        for nid in list(highlight_nodes):
            for e_obj in adj_edges.get(nid, ())[:12]:
                if len(selected_ids) < max_n:
                    selected_ids.add(e_obj["source"])
                    selected_ids.add(e_obj["target"])

    # Always include core ontology spine hubs (HazardTrap, DataRepository, TemporalTier, FactorProject)
    for eid, ent in visible_entities.items():
        if cls_flt and ent["entity_class"] != cls_flt:
            continue
        if ent["entity_class"] in ("HazardTrap", "DataRepository", "TemporalTier", "FactorProject"):
            if len(selected_ids) < max_n:
                selected_ids.add(eid)

    # Fill remaining budget with balanced representatives across classes sorted by degree/steps/IC
    if len(selected_ids) < max_n:
        by_cls: dict[str, list[str]] = {}
        for eid, ent in visible_entities.items():
            if eid in selected_ids:
                continue
            if cls_flt and ent["entity_class"] != cls_flt:
                continue
            by_cls.setdefault(ent["entity_class"], []).append(eid)

        for c_name, eids in by_cls.items():
            eids.sort(
                key=lambda x: (
                    degree.get(x, 0),
                    int(visible_entities[x]["attrs"].get("steps") or 0),
                    abs(float(visible_entities[x]["attrs"].get("reported_ic") or 0.0)),
                ),
                reverse=True,
            )

        # Round-robin across AgentSession, AlphaFactor, MarketField so every layer is well represented
        rr_order = ["AgentSession", "AlphaFactor", "MarketField"]
        idx_map = {k: 0 for k in rr_order}
        progressed = True
        while len(selected_ids) < max_n and progressed:
            progressed = False
            for k in rr_order:
                lst = by_cls.get(k) or []
                i = idx_map[k]
                if i < len(lst) and len(selected_ids) < max_n:
                    selected_ids.add(lst[i])
                    idx_map[k] = i + 1
                    progressed = True

    # Ensure endpoints of highlighted edges are present
    for e_obj in visible_edges:
        if e_obj["id"] in highlight_edges:
            selected_ids.add(e_obj["source"])
            selected_ids.add(e_obj["target"])

    cy_nodes: list[dict[str, Any]] = []
    for eid in selected_ids:
        ent = visible_entities[eid]
        deg = degree.get(eid, 1)
        cy_nodes.append(
            {
                "data": {
                    **ent,
                    "degree": deg,
                    "highlighted": 1 if eid in highlight_nodes else 0,
                    "node_size": min(54, max(20, 18 + int(deg * 1.4) + (10 if ent["entity_class"] in ("HazardTrap", "DataRepository", "TemporalTier", "FactorProject") else 0))),
                }
            }
        )

    cy_edges: list[dict[str, Any]] = []
    for e_obj in visible_edges:
        if e_obj["source"] in selected_ids and e_obj["target"] in selected_ids:
            is_hi = (e_obj["id"] in highlight_edges) or (
                bool(highlight_nodes) and e_obj["source"] in highlight_nodes and e_obj["target"] in highlight_nodes
            )
            cy_edges.append(
                {
                    "data": {
                        **e_obj,
                        "highlighted": 1 if is_hi else 0,
                    }
                }
            )

    visible_class_counts: dict[str, int] = {}
    for ent in visible_entities.values():
        c = ent["entity_class"]
        visible_class_counts[c] = visible_class_counts.get(c, 0) + 1

    audit_meta = {}
    if AUDIT_FP.exists():
        try:
            audit_meta = json.loads(AUDIT_FP.read_text(encoding="utf-8"))
        except Exception:
            audit_meta = {}

    total_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": True,
        "viewer_id": v_norm,
        "clearance_mode": "PUBLIC_GOVERNANCE_ONLY" if is_public_only else "FULL_INTERNAL_P0_UNLOCKED",
        "query_text": q_clean,
        "projection_ms": total_ms,
        "recall_ms": recall_ms,
        "stats": {
            "visible_total_entities": len(visible_entities),
            "visible_total_edges": len(visible_edges),
            "masked_p0_entities": masked_p0_entities,
            "masked_p0_edges": masked_p0_edges,
            "rendered_nodes": len(cy_nodes),
            "rendered_edges": len(cy_edges),
            "highlighted_nodes": len(highlight_nodes),
            "highlighted_edges": len(highlight_edges),
            "visible_class_counts": visible_class_counts,
            "zero_p0_leak_verified": (
                all(n["data"]["clearance"] == "PUBLIC_GOVERNANCE" for n in cy_nodes)
                and all(e["data"]["clearance"] == "PUBLIC_GOVERNANCE" for e in cy_edges)
            )
            if is_public_only
            else True,
        },
        "elements": {
            "nodes": cy_nodes,
            "edges": cy_edges,
        },
        "recall_hits": recall_hits[:12],
        "audit": audit_meta,
    }
