# -*- coding: utf-8 -*-
"""Unit & integration test suite for ChronoMemory v2.3."""
from __future__ import annotations

from pathlib import Path
import pytest
from pydantic import ValidationError

from chrono_memory.auto_extractor import enforce_epistemic_witness_guardrail, ingest_dialogue_turn
from chrono_memory.engine import ChronoMemoryEngine
from chrono_memory.graph_projector import project_enterprise_cytoscape
from chrono_memory.ontology import OntologyTriple
from chrono_memory.ops_verifier import InfraProbeSpec, verify_workspace_topology
from chrono_memory.seed_demo import seed_demo_databases
from benchmarks.run_epistemic_suite import run_suite


def test_bitemporal_state_reversal_and_as_of_time_travel(tmp_path: Path) -> None:
    eng = ChronoMemoryEngine(tmp_path / "bitemp.db")
    eng.commit_fact("Service_A", "ROUTED_VIA", "Gateway_V1", "Service_A uses Gateway_V1.", valid_at="2026-01-01T00:00:00Z", exclusive_slot=True)
    eng.commit_fact("Service_A", "ROUTED_VIA", "Gateway_V2", "Service_A migrated to Gateway_V2.", valid_at="2026-06-01T00:00:00Z", exclusive_slot=True)

    now_hits = eng.query("Service_A route")["results"]
    assert any(r["dst_id"] == "Gateway_V2" for r in now_hits)
    assert not any(r["dst_id"] == "Gateway_V1" for r in now_hits)

    hist_hits = eng.query("Service_A route", as_of="2026-03-15T00:00:00Z")["results"]
    assert any(r["dst_id"] == "Gateway_V1" for r in hist_hits)
    assert not any(r["dst_id"] == "Gateway_V2" for r in hist_hits)


def test_2hop_witness_secret_isolation(tmp_path: Path) -> None:
    eng = ChronoMemoryEngine(tmp_path / "secret.db")
    eng.commit_fact("Ledger_Key", "LOCATED_AT", "Vault_9", "Eli locked Ledger_Key in Vault_9.", epistemic_mode="WITNESSED", witness_ids=["Eli"])
    eng.commit_fact("Vault_9", "UNLOCKED_BY", "Cipher_77", "Vault_9 requires Cipher_77.", epistemic_mode="WITNESSED", witness_ids=["Eli"])

    assert eng.query("Ledger_Key Vault_9 Cipher_77", viewer_id="Honoka")["results"] == []
    eli_hits = eng.query("Ledger_Key", viewer_id="Eli", graph_hops=2)["results"]
    dsts = {r["dst_id"] for r in eli_hits}
    assert "Vault_9" in dsts and "Cipher_77" in dsts


def test_sally_anne_false_belief_dual_framing(tmp_path: Path) -> None:
    eng = ChronoMemoryEngine(tmp_path / "sally.db")
    eng.commit_fact("Prototype_Chip", "LOCATED_AT", "Lab_Safe", "Eli locked Prototype_Chip in Lab_Safe.", epistemic_mode="WITNESSED", witness_ids=["Eli"])
    eng.commit_fact(
        "Prototype_Chip",
        "LOCATED_AT",
        "Osaka_Depot",
        "Eli lied to Maki that Prototype_Chip was sent to Osaka_Depot.",
        subjective_claim="Prototype_Chip was sent to Osaka_Depot.",
        epistemic_mode="BELIEF",
        holder_id="Maki",
        witness_ids=["Maki", "Eli"],
        truth_status="FALSE_LIE",
    )

    maki_prompt = eng.render_perspective_prompt("Maki", "Prototype_Chip")["prompt_block"]
    assert "Osaka_Depot" in maki_prompt
    for forbidden in ("lied", "FALSE_LIE", "Lab_Safe"):
        assert forbidden not in maki_prompt

    eli_prompt = eng.render_perspective_prompt("Eli", "Prototype_Chip")["prompt_block"]
    assert "Lab_Safe" in eli_prompt and "Osaka_Depot" in eli_prompt and "Maki" in eli_prompt


def test_witness_guardrail_clamps_hallucinated_bystanders() -> None:
    raw = [
        {
            "src": "Blueprint",
            "predicate": "LOCATED_AT",
            "dst": "Red_Drawer",
            "fact_text": "Maki hid Blueprint in Red_Drawer.",
            "epistemic_mode": "PUBLIC",
            "witness_ids": ["Maki", "Omniscient_Bystander"],
        }
    ]
    clamped = enforce_epistemic_witness_guardrail(raw, present_characters=["Maki"], dialogue_text="Maki hid Blueprint in Red_Drawer.")
    assert clamped[0]["epistemic_mode"] == "WITNESSED"
    assert clamped[0]["witness_ids"] == ["Maki"]


def test_dialogue_fast_rules_extraction_and_isolation(tmp_path: Path) -> None:
    eng = ChronoMemoryEngine(tmp_path / "dlg.db")
    res = ingest_dialogue_turn(
        eng,
        dialogue_text="Eli secretly locked the Backup_Drive inside the Server_Cage.",
        present_characters=["Eli"],
        mode="fast_rules",
    )
    assert res["extracted_count"] >= 1
    assert eng.query("Backup_Drive", viewer_id="Honoka")["results"] == []
    assert len(eng.query("Backup_Drive", viewer_id="Eli")["results"]) >= 1


def test_ontology_pydantic_schema_and_row_level_clearance(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        OntologyTriple(
            src_id="FLD_close",
            src_class="MarketField",
            predicate="SPAWNED_SUBAGENT",
            dst_id="FAC_01",
            dst_class="AlphaFactor",
            fact_text="Illegal domain->range signature",
        )

    audit = seed_demo_databases(tmp_path / "demo")
    assert audit["total_entities"] > 100
    eng = ChronoMemoryEngine(tmp_path / "demo" / "enterprise_demo.db")

    pub = project_enterprise_cytoscape(eng, viewer_id="public_auditor", query_text="SYN_ALPHA_001")
    assert pub["stats"]["zero_p0_leak_verified"] is True
    assert pub["stats"]["masked_p0_entities"] >= 48
    assert all(n["data"]["entity_class"] not in ("AlphaFactor", "AgentSession") for n in pub["elements"]["nodes"])

    internal = project_enterprise_cytoscape(eng, viewer_id="internal_quant", query_text="SYN_ALPHA_001")
    assert internal["stats"]["masked_p0_entities"] == 0
    assert any(n["data"]["entity_class"] == "AlphaFactor" for n in internal["elements"]["nodes"])


def test_ops_topology_self_verification_and_12_task_suite(tmp_path: Path) -> None:
    eng = ChronoMemoryEngine(tmp_path / "ops.db")
    r = verify_workspace_topology(eng, probes=[InfraProbeSpec("Test_Port", "127.0.0.1", 65531)], disk_path=tmp_path)
    assert r["verified_nodes"] == 2

    suite = run_suite(generate_chart=False)
    assert suite["scores"]["ChronoMemory_v2_3_SQLite_Epistemic"] == "12/12"
