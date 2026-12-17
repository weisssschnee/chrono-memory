# -*- coding: utf-8 -*-
"""Deterministic Synthetic Enterprise Ontology & Epistemic World Seeder (`seed_demo.py`)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from chrono_memory.engine import ChronoMemoryEngine, embed_local_256d
from chrono_memory.ontology import OntologyEntity, OntologyTriple


def seed_demo_databases(data_dir: Path) -> dict[str, Any]:
    data_dir.mkdir(parents=True, exist_ok=True)
    ent_db = data_dir / "enterprise_demo.db"
    world_db = data_dir / "epistemic_world.db"
    ops_db = data_dir / "workspace_ops.db"

    for fp in (ent_db, world_db, ops_db):
        if fp.exists():
            fp.unlink()
        for ext in ("-wal", "-shm"):
            wal = Path(str(fp) + ext)
            if wal.exists():
                wal.unlink()

    eng = ChronoMemoryEngine(ent_db)
    entities: dict[str, OntologyEntity] = {}
    triples: list[OntologyTriple] = []

    def add_ent(e: OntologyEntity) -> None:
        entities[e.entity_id] = e

    def add_tr(t: OntologyTriple) -> None:
        triples.append(t)

    negative_gate_ok = False
    try:
        OntologyTriple(
            src_id="FLD_close",
            src_class="MarketField",
            predicate="SPAWNED_SUBAGENT",
            dst_id="FAC_SYN_001",
            dst_class="AlphaFactor",
            fact_text="Illegal cross-domain edge",
        )
    except ValidationError:
        negative_gate_ok = True
    if not negative_gate_ok:
        raise RuntimeError("Ontology negative schema gate failed to reject illegal triple")

    repos = [
        ("REPO_canonical_pit_lake", "canonical_pit_lake_v1", "Canonical Point-in-Time Equities & LOB Research Store"),
        ("REPO_event_filings_pit", "pit_corporate_filings", "Dual-Timestamp Audited Corporate Filings & Earnings Store"),
        ("REPO_exec_tca_archive", "orderbook_tca_archive", "Call-to-Continuous Auction & Latency-Buffered Mid-Price Store"),
        ("REPO_agent_eval_traces", "agent_trajectory_warehouse", "Deterministic Multi-Agent Replay & Release-Gate Trace Store"),
    ]
    for rid, rname, rsum in repos:
        add_ent(OntologyEntity(entity_id=rid, name=rname, entity_class="DataRepository", clearance="PUBLIC_GOVERNANCE", summary=rsum))
    for rid, _, rsum in repos[1:]:
        add_tr(
            OntologyTriple(
                src_id=rid,
                src_class="DataRepository",
                predicate="HARVESTED_INTO",
                dst_id="REPO_canonical_pit_lake",
                dst_class="DataRepository",
                fact_text=f"{rsum} synchronized into canonical_pit_lake_v1.",
                clearance="PUBLIC_GOVERNANCE",
            )
        )

    hazards = [
        ("HAZARD_UNLAGGED_LOOKAHEAD", "Unlagged Same-Day Broadcast Lookahead", "Intraday consumption of an unlagged EOD aggregate leaks future close information."),
        ("HAZARD_SILENT_HISTORY_NAN", "Post-2023 Partial Coverage NaN Window", "Feature undefined prior to 2023 causes silent sample drop in long-horizon walk-forward splits."),
        ("HAZARD_TRUNCATED_VENDOR_SNAPSHOT", "Corrupted Vendor Backfill Snapshot", "Vendor overwrite altered historical concept membership tags without announcement timestamps."),
        ("HAZARD_LIMIT_LOCK_IC_INFLATION", "Limit-Up/Down Untradable RankIC Bias", "Evaluating cross-sectional signals on limit-locked equities inflates paper RankIC above executable returns."),
    ]
    for hid, hname, hsum in hazards:
        add_ent(OntologyEntity(entity_id=hid, name=hname, entity_class="HazardTrap", clearance="PUBLIC_GOVERNANCE", summary=hsum))

    tiers = [
        ("TIER_T1_CORE_PV", "T1_CORE_DAILY_EOD", "Full-history daily OHLCV & adjustment factors (strict EOD cutoff)."),
        ("TIER_T2_INTRADAY_CUTOFF", "T2_INTRADAY_1430_SNAPSHOT", "Strictly timestamped 09:25 auction & 14:30 LOB snapshot features."),
        ("TIER_T3_PIT_FILING", "T3_PIT_FILING_STAMPED", "As-reported financial & event tables keyed by exchange pub_ts."),
        ("TIER_T5_UNLAGGED_HAZARD", "T5_UNLAGGED_BROADCAST_HAZARD", "Quarantined unlagged same-day sentiment/breadth aggregates."),
        ("TIER_T7_QUARANTINED_BIN", "T7_CORRUPTED_PARTIAL_SPAN", "Quarantined partial-span vendor binary columns blocked at loader gate."),
    ]
    for tid, tname, tsum in tiers:
        add_ent(OntologyEntity(entity_id=tid, name=tname, entity_class="TemporalTier", clearance="PUBLIC_GOVERNANCE", summary=tsum))

    add_tr(OntologyTriple(src_id="TIER_T5_UNLAGGED_HAZARD", src_class="TemporalTier", predicate="EXPOSES_HAZARD", dst_id="HAZARD_UNLAGGED_LOOKAHEAD", dst_class="HazardTrap", fact_text="T5 unlagged broadcast fields expose same-day lookahead hazard if referenced intraday."))
    add_tr(OntologyTriple(src_id="TIER_T7_QUARANTINED_BIN", src_class="TemporalTier", predicate="EXPOSES_HAZARD", dst_id="HAZARD_TRUNCATED_VENDOR_SNAPSHOT", dst_class="HazardTrap", fact_text="T7 partial-span vendor columns expose truncated backfill corruption."))

    base_fields = [
        ("open", "TIER_T1_CORE_PV"), ("high", "TIER_T1_CORE_PV"), ("low", "TIER_T1_CORE_PV"),
        ("close", "TIER_T1_CORE_PV"), ("vwap", "TIER_T1_CORE_PV"), ("volume", "TIER_T1_CORE_PV"),
        ("amount", "TIER_T1_CORE_PV"), ("float_mcap", "TIER_T1_CORE_PV"), ("turnover_rate", "TIER_T1_CORE_PV"),
        ("adj_factor", "TIER_T1_CORE_PV"), ("limit_up_price", "TIER_T1_CORE_PV"), ("limit_down_price", "TIER_T1_CORE_PV"),
        ("is_suspended", "TIER_T1_CORE_PV"), ("is_st_status", "TIER_T1_CORE_PV"), ("industry_citic_lv1", "TIER_T1_CORE_PV"),
        ("auction_0925_imb", "TIER_T2_INTRADAY_CUTOFF"), ("auction_0920_cancel_ratio", "TIER_T2_INTRADAY_CUTOFF"),
        ("lob_1430_ofi_l1", "TIER_T2_INTRADAY_CUTOFF"), ("lob_1430_spread_bps", "TIER_T2_INTRADAY_CUTOFF"),
        ("lob_1430_depth_ratio", "TIER_T2_INTRADAY_CUTOFF"), ("intraday_rvol_1430", "TIER_T2_INTRADAY_CUTOFF"),
        ("pit_roe_ttm", "TIER_T3_PIT_FILING"), ("pit_ocf_to_assets", "TIER_T3_PIT_FILING"),
        ("pit_SUE_surprise", "TIER_T3_PIT_FILING"), ("pit_share_pledge_ratio", "TIER_T3_PIT_FILING"),
        ("pit_audit_opinion_flag", "TIER_T3_PIT_FILING"), ("pit_insider_net_sell", "TIER_T3_PIT_FILING"),
        ("ctx_sentiment_unlagged", "TIER_T5_UNLAGGED_HAZARD"), ("ctx_theme_heat_eod_raw", "TIER_T5_UNLAGGED_HAZARD"),
        ("vendor_concept_tag_overwrite", "TIER_T7_QUARANTINED_BIN"), ("partial_limit_open_cnt_corrupt", "TIER_T7_QUARANTINED_BIN"),
    ]
    for idx in range(1, 15):
        base_fields.append((f"lob_depth_bucket_{idx:02d}", "TIER_T2_INTRADAY_CUTOFF"))

    for fname, t_id in base_fields:
        fid = f"FLD_{fname}"
        add_ent(OntologyEntity(entity_id=fid, name=fname, entity_class="MarketField", clearance="PUBLIC_GOVERNANCE", summary=f"Schema field `{fname}` governed under `{t_id}`.", attrs={"tier": t_id}))
        add_tr(OntologyTriple(src_id=fid, src_class="MarketField", predicate="BELONGS_TO_TIER", dst_id=t_id, dst_class="TemporalTier", fact_text=f"Field `{fname}` belongs to temporal tier `{t_id}`."))
        add_tr(OntologyTriple(src_id=fid, src_class="MarketField", predicate="GOVERNED_BY_HUB", dst_id="REPO_canonical_pit_lake", dst_class="DataRepository", fact_text=f"Field `{fname}` schema-validated by canonical_pit_lake_v1."))
        if t_id == "TIER_T5_UNLAGGED_HAZARD":
            add_tr(OntologyTriple(src_id=fid, src_class="MarketField", predicate="EXPOSES_HAZARD", dst_id="HAZARD_UNLAGGED_LOOKAHEAD", dst_class="HazardTrap", fact_text=f"Field `{fname}` is an unlagged same-day broadcast; intraday access triggers lookahead violation."))
        if t_id == "TIER_T7_QUARANTINED_BIN":
            add_tr(OntologyTriple(src_id=fid, src_class="MarketField", predicate="EXPOSES_HAZARD", dst_id="HAZARD_TRUNCATED_VENDOR_SNAPSHOT", dst_class="HazardTrap", fact_text=f"Field `{fname}` quarantined due to vendor backfill overwrite."))

    projects = [
        ("PROJ_CrossSection_Baseline", "CrossSection_Residual_Suite", 18),
        ("PROJ_Auction_Microstructure", "Auction_OrderFlow_Lab", 16),
        ("PROJ_Fundamental_PIT", "PIT_Filing_Quality_Suite", 14),
    ]
    for pid, pname, cnt in projects:
        add_ent(OntologyEntity(entity_id=pid, name=pname, entity_class="FactorProject", clearance="PUBLIC_GOVERNANCE", summary=f"Synthetic research project `{pname}` ({cnt} candidate factors).", attrs={"factor_count": cnt}))
        add_tr(OntologyTriple(src_id=pid, src_class="FactorProject", predicate="HARVESTED_INTO", dst_id="REPO_canonical_pit_lake", dst_class="DataRepository", fact_text=f"Project `{pname}` metadata registered in canonical_pit_lake_v1."))

    syn_templates = [
        ("CS_ZSCORE(-DELTA(close, 5) / TS_STD(close, 20))", ["close"], "TIER_T1_CORE_PV", "PROJ_CrossSection_Baseline"),
        ("CS_RANK(SAFE_DIV(vwap - close, high - low))", ["vwap", "close", "high", "low"], "TIER_T1_CORE_PV", "PROJ_CrossSection_Baseline"),
        ("CS_ZSCORE(auction_0925_imb - auction_0920_cancel_ratio)", ["auction_0925_imb", "auction_0920_cancel_ratio"], "TIER_T2_INTRADAY_CUTOFF", "PROJ_Auction_Microstructure"),
        ("CS_ZSCORE(SAFE_DIV(lob_1430_ofi_l1, lob_1430_spread_bps))", ["lob_1430_ofi_l1", "lob_1430_spread_bps"], "TIER_T2_INTRADAY_CUTOFF", "PROJ_Auction_Microstructure"),
        ("CS_RANK(pit_SUE_surprise) - CS_RANK(pit_share_pledge_ratio)", ["pit_SUE_surprise", "pit_share_pledge_ratio"], "TIER_T3_PIT_FILING", "PROJ_Fundamental_PIT"),
        ("CS_ZSCORE(pit_roe_ttm + pit_ocf_to_assets)", ["pit_roe_ttm", "pit_ocf_to_assets"], "TIER_T3_PIT_FILING", "PROJ_Fundamental_PIT"),
    ]
    ast_edges = 0
    for idx in range(1, 49):
        expr, flds, req_t, pid = syn_templates[(idx - 1) % len(syn_templates)]
        fid = f"FAC_SYN_ALPHA_{idx:03d}"
        ic_val = round(0.028 + (idx % 9) * 0.004, 4)
        add_ent(
            OntologyEntity(
                entity_id=fid,
                name=f"SYN_ALPHA_{idx:03d}",
                entity_class="AlphaFactor",
                clearance="INTERNAL_ALPHA_P0",
                summary=f"[RESTRICTED_P0_DEMO] Synthetic factor {fid} | expr={expr} | demo_rank_ic={ic_val}",
                attrs={"expression": expr, "reported_ic": ic_val, "synthetic_demo": True},
            )
        )
        add_tr(OntologyTriple(src_id=fid, src_class="AlphaFactor", predicate="MINED_BY_PROJECT", dst_id=pid, dst_class="FactorProject", fact_text=f"[RESTRICTED_P0_DEMO] {fid} mined by {pid} (expr={expr}).", clearance="INTERNAL_ALPHA_P0"))
        add_tr(OntologyTriple(src_id=fid, src_class="AlphaFactor", predicate="REQUIRES_TIER", dst_id=req_t, dst_class="TemporalTier", fact_text=f"[RESTRICTED_P0_DEMO] {fid} requires temporal cutoff {req_t}.", clearance="INTERNAL_ALPHA_P0"))
        for mf in flds:
            ast_edges += 1
            add_tr(OntologyTriple(src_id=fid, src_class="AlphaFactor", predicate="DEPENDS_ON_FIELD", dst_id=f"FLD_{mf}", dst_class="MarketField", fact_text=f"[RESTRICTED_P0_DEMO] {fid} AST depends on field `{mf}`.", clearance="INTERNAL_ALPHA_P0"))

    swarm_edges = 0
    for s_idx in range(1, 17):
        sid = f"SESSION_SWARM_{s_idx:02d}"
        steps = 120 + s_idx * 35
        role = "coordinator" if s_idx <= 4 else "worker_subagent"
        add_ent(
            OntologyEntity(
                entity_id=sid,
                name=f"Agent_Audit_Trajectory_{s_idx:02d} ({steps} steps)",
                entity_class="AgentSession",
                clearance="INTERNAL_ALPHA_P0",
                summary=f"[RESTRICTED_P0_DEMO] Multi-agent trajectory {sid} ({role}, {steps} tool steps) auditing PIT lineage & execution gates.",
                attrs={"steps": steps, "agent_role": role},
            )
        )
        add_tr(OntologyTriple(src_id=sid, src_class="AgentSession", predicate="TOUCHED_REPOSITORY", dst_id="REPO_canonical_pit_lake", dst_class="DataRepository", fact_text=f"[RESTRICTED_P0_DEMO] {sid} inspected canonical_pit_lake_v1 lineage.", clearance="INTERNAL_ALPHA_P0"))
        add_tr(OntologyTriple(src_id=sid, src_class="AgentSession", predicate="INVESTIGATED_ASSET", dst_id="HAZARD_UNLAGGED_LOOKAHEAD", dst_class="HazardTrap", fact_text=f"[RESTRICTED_P0_DEMO] {sid} audited unlagged broadcast lookahead traps.", clearance="INTERNAL_ALPHA_P0"))
        if s_idx > 4:
            parent_id = f"SESSION_SWARM_{((s_idx - 5) % 4) + 1:02d}"
            swarm_edges += 1
            add_tr(OntologyTriple(src_id=parent_id, src_class="AgentSession", predicate="SPAWNED_SUBAGENT", dst_id=sid, dst_class="AgentSession", fact_text=f"[RESTRICTED_P0_DEMO] Coordinator {parent_id} spawned subagent {sid}.", clearance="INTERNAL_ALPHA_P0"))

    now_iso = "2026-12-16T00:00:00Z"
    with eng._lock, eng._connect() as con:
        for ent in entities.values():
            con.execute(
                "INSERT OR REPLACE INTO entities(entity_id, namespace, name, entity_type, summary, attrs_json, verify_probe, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    ent.entity_id,
                    "enterprise",
                    ent.name,
                    ent.entity_class,
                    ent.summary,
                    json.dumps({"clearance": ent.clearance, **ent.attrs}, ensure_ascii=False),
                    "",
                    now_iso,
                    now_iso,
                ),
            )
        for idx, tr in enumerate(triples):
            eid = f"demo_edg_{idx:05d}"
            ep_mode = "PUBLIC" if tr.clearance == "PUBLIC_GOVERNANCE" else "WITNESSED"
            wits = [] if ep_mode == "PUBLIC" else ["internal_quant"]
            slot_k = f"WORLD:{tr.predicate}" if tr.exclusive_slot else ""
            vec_b = embed_local_256d(f"{tr.src_id} {tr.predicate} {tr.dst_id} {tr.fact_text}")
            con.execute(
                """
                INSERT INTO bitemporal_edges(
                    edge_id, namespace, src_id, predicate, dst_id, slot_key, fact_text, subjective_claim,
                    valid_at, invalid_at, tx_at, invalidated_by_edge, episode_id,
                    epistemic_mode, witness_json, holder_id, truth_status, confidence, vec_blob
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,NULL,NULL,?,?, '', 'OBJECTIVE_TRUE', 1.0, ?)
                """,
                (
                    eid,
                    "enterprise",
                    tr.src_id,
                    tr.predicate,
                    tr.dst_id,
                    slot_k,
                    tr.fact_text,
                    "",
                    tr.valid_at,
                    tr.invalid_at,
                    now_iso,
                    ep_mode,
                    json.dumps(wits),
                    vec_b,
                ),
            )
            con.execute(
                "INSERT INTO edges_fts(edge_id, namespace, src_id, predicate, dst_id, fact_text) VALUES(?,?,?,?,?,?)",
                (eid, "enterprise", tr.src_id, tr.predicate, tr.dst_id, tr.fact_text),
            )

    w_eng = ChronoMemoryEngine(world_db)
    w_eng.commit_fact("Honoka", "RELATIONSHIP_WITH", "Eli", "Act 10: Honoka and Eli are trusted strategic allies.", valid_at="2026-12-01T10:00:00Z", exclusive_slot=True)
    w_eng.commit_fact("Honoka", "RELATIONSHIP_WITH", "Eli", "Act 60: After the governance split, Honoka and Eli became direct rivals.", valid_at="2026-12-10T20:00:00Z", exclusive_slot=True)
    w_eng.commit_fact("Master_Tape", "LOCATED_AT", "Blue_Safe", "Eli locked the 10th-anniversary Master_Tape inside the basement Blue_Safe alone at midnight.", valid_at="2026-12-12T23:00:00Z", exclusive_slot=True, epistemic_mode="WITNESSED", witness_ids=["Eli"])
    w_eng.commit_fact("Blue_Safe", "UNLOCKED_BY", "Brass_Cipher_77", "Blue_Safe can only be unlocked with Brass_Cipher_77.", valid_at="2026-12-12T23:01:00Z", exclusive_slot=True, epistemic_mode="WITNESSED", witness_ids=["Eli"])
    w_eng.commit_fact(
        "Master_Tape",
        "LOCATED_AT",
        "Tokyo_Lab",
        "Eli told Maki that Master_Tape was shipped to Tokyo_Lab yesterday.",
        subjective_claim="Master_Tape was shipped to Tokyo_Lab yesterday.",
        valid_at="2026-12-13T09:00:00Z",
        exclusive_slot=True,
        epistemic_mode="BELIEF",
        holder_id="Maki",
        witness_ids=["Maki", "Eli"],
        truth_status="FALSE_LIE",
    )

    audit = {
        "total_entities": len(entities),
        "total_triples": len(triples),
        "ast_factor_to_field_edges": ast_edges,
        "swarm_subagent_edges": swarm_edges,
        "negative_ontology_gate_passed": negative_gate_ok,
    }
    (data_dir / "latest_enterprise_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    return audit


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent.parent / ".chrono_data"
    print(json.dumps(seed_demo_databases(out_dir), indent=2))
