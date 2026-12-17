# -*- coding: utf-8 -*-
"""Hybrid Neuro-Symbolic Epistemic Dialogue Extractor (`auto_extractor.py`).

Supports two execution modes:
- `mode="openai_compat"`: Calls any standard OpenAI-compatible `/v1/chat/completions` endpoint
  configured via `CHRONO_LLM_BASE_URL` and `CHRONO_LLM_API_KEY` (e.g., local vLLM, Ollama, or cloud API),
  followed by symbolic witness-set clamping so absent agents never receive hallucinated secret access.
- `mode="fast_rules"` (or automatic offline fallback when no LLM endpoint is configured):
  Executes `<2ms` zero-dependency bilingual deterministic extraction (`chrono_memory.rule_extractor`).
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from typing import Any

from chrono_memory.engine import ChronoMemoryEngine, sanitize_subjective_claim
from chrono_memory.rule_extractor import extract_epistemic_events

EXTRACTION_SYSTEM_PROMPT = """Extract enacted world-state changes, witnessed private facts, or asymmetric false beliefs from the scene.
Return a JSON array of objects with fields:
{"src": "Entity", "predicate": "LOCATED_AT | RELATIONSHIP_WITH", "dst": "Target",
 "fact_text": "Concise factual summary", "subjective_claim": "Spoiler-free belief claim if BELIEF else empty",
 "exclusive_slot": true, "epistemic_mode": "PUBLIC | WITNESSED | BELIEF",
 "witness_ids": ["PresentNames"], "holder_id": "BelieverNameOrEmpty",
 "truth_status": "OBJECTIVE_TRUE | FALSE_LIE"}
Ignore metaphors, dreams, wishes, and hypothetical statements (return [])."""


def _extract_json_array(raw: str) -> list[dict[str, Any]]:
    txt = (raw or "").strip()
    txt = re.sub(r"^```(?:json)?\s*", "", txt)
    txt = re.sub(r"\s*```$", "", txt)
    start = txt.find("[")
    end = txt.rfind("]")
    if start >= 0 and end >= start:
        return json.loads(txt[start : end + 1])
    return []


def _call_openai_compatible(
    present: list[str],
    dialogue_text: str,
    model: str,
    timeout: float = 20.0,
) -> list[dict[str, Any]]:
    base_url = os.environ.get("CHRONO_LLM_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        raise RuntimeError("CHRONO_LLM_BASE_URL not configured")
    api_key = os.environ.get("CHRONO_LLM_API_KEY", "EMPTY").strip()
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {"present_characters": present, "dialogue_text": dialogue_text},
                    ensure_ascii=False,
                ),
            },
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = data["choices"][0]["message"]["content"]
    return _extract_json_array(content)


def enforce_epistemic_witness_guardrail(
    extracted: list[dict[str, Any]],
    present_characters: list[str],
    dialogue_text: str = "",
) -> list[dict[str, Any]]:
    """Clamp extracted `witness_ids` to `present_characters` + text-occurring eavesdroppers."""
    present_set = {ChronoMemoryEngine._norm_id(c) for c in present_characters if c and c.strip()}
    is_public_announcement = any(k in dialogue_text for k in ("公开", "当众", "publicly", "announced to everyone"))
    validated: list[dict[str, Any]] = []

    for item in extracted:
        if not isinstance(item, dict):
            continue
        mode = str(item.get("epistemic_mode") or "WITNESSED").upper().strip()
        if (
            present_set
            and mode == "PUBLIC"
            and not is_public_announcement
            and str(item.get("predicate", "")).upper() == "LOCATED_AT"
        ):
            mode = "WITNESSED"

        raw_wits = [ChronoMemoryEngine._norm_id(str(w)) for w in (item.get("witness_ids") or []) if str(w).strip()]
        holder = ChronoMemoryEngine._norm_id(str(item.get("holder_id") or "")) if item.get("holder_id") else ""

        if present_set:
            permitted = {w for w in raw_wits if (w in present_set or (dialogue_text and w in dialogue_text))}
            if mode in ("WITNESSED", "BELIEF"):
                clamped_wits = sorted(permitted or present_set)
                if mode == "BELIEF" and holder:
                    if holder not in present_set and holder not in dialogue_text:
                        holder = next(iter(present_set))
                    if holder not in clamped_wits:
                        clamped_wits.append(holder)
                        clamped_wits.sort()
            else:
                clamped_wits = sorted(permitted or present_set)
        else:
            clamped_wits = sorted(set(raw_wits))

        out = dict(item)
        out["epistemic_mode"] = mode
        out["witness_ids"] = clamped_wits
        out["holder_id"] = holder
        if mode == "BELIEF":
            out["subjective_claim"] = sanitize_subjective_claim(
                str(out.get("fact_text") or ""),
                explicit_claim=str(out.get("subjective_claim") or ""),
            )
        validated.append(out)
    return validated


def ingest_dialogue_turn(
    engine: ChronoMemoryEngine,
    dialogue_text: str,
    present_characters: list[str] | None = None,
    *,
    namespace: str = "default",
    valid_at: str | None = None,
    mode: str = "auto",
    llm_model: str = "gpt-4o-mini",
) -> dict[str, Any]:
    """Extract and commit bitemporal + epistemic edges with hard witness-set clamping."""
    t0 = time.perf_counter()
    present = [c.strip() for c in (present_characters or []) if c and c.strip()]
    used_backend = "deterministic_rules"
    extracted: list[dict[str, Any]] = []
    llm_ok = False

    if mode in ("auto", "openai_compat", "hybrid") and os.environ.get("CHRONO_LLM_BASE_URL"):
        try:
            extracted = _call_openai_compatible(present, dialogue_text, model=llm_model)
            llm_ok = True
            used_backend = f"openai_compat:{llm_model}"
        except Exception:
            llm_ok = False

    if not llm_ok:
        extracted = extract_epistemic_events(dialogue_text, present)
        used_backend = "deterministic_rules"

    guarded = enforce_epistemic_witness_guardrail(extracted, present, dialogue_text=dialogue_text)
    committed: list[dict[str, Any]] = []
    for edge in guarded:
        src = str(edge.get("src") or "").strip()
        pred = str(edge.get("predicate") or "").strip()
        dst = str(edge.get("dst") or "").strip()
        ftxt = str(edge.get("fact_text") or dialogue_text).strip()
        if not (src and pred and dst):
            continue
        res = engine.commit_fact(
            src=src,
            predicate=pred,
            dst=dst,
            fact_text=ftxt,
            subjective_claim=str(edge.get("subjective_claim") or ""),
            namespace=namespace,
            valid_at=valid_at,
            exclusive_slot=bool(edge.get("exclusive_slot", True)),
            epistemic_mode=str(edge.get("epistemic_mode") or ("WITNESSED" if present else "PUBLIC")),
            witness_ids=list(edge.get("witness_ids") or present),
            holder_id=str(edge.get("holder_id") or ""),
            truth_status=str(edge.get("truth_status") or "OBJECTIVE_TRUE"),
            episode_text=dialogue_text,
            source=used_backend,
        )
        committed.append(res)

    return {
        "backend": used_backend,
        "present_characters": present,
        "extracted_count": len(committed),
        "committed_edges": committed,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }
