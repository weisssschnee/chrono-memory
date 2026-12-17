# -*- coding: utf-8 -*-
"""Zero-Docker Bitemporal Knowledge Graph + Letta Core Blocks + Epistemic Mask Engine v2.0 (SQLite WAL).

v2.0 Upgrades:
1. Perspective-Projected Dual Framing (`subjective_claim` + narrator-spoiler scrubbing):
   - When `viewer_id == holder_id` on a `BELIEF` edge (`truth_status == 'FALSE_LIE'`), the victim receives
     ONLY the clean subjective claim with `truth_status='BELIEVED_TRUE'` (zero "骗/谎称/FALSE_LIE" spoiler).
   - When `viewer_id` is the deceiver (`viewer_id in witness_ids` and `viewer_id != holder_id`), both the
     witnessed ground truth and the target's false belief are surfaced as asymmetric leverage.
2. Zero-Side-Channel Epistemic 2-Hop Traversal:
   - Graph adjacency (`hop_map`) is computed strictly over `visible_rows` after `_can_viewer_see`, preventing
     hidden secret edges from leaking indirect graph-proximity boosts.
3. Ready-to-Inject Prompt Renderer (`render_perspective_prompt`):
   - Produces structured `<epistemic_world_state>` blocks in <3ms for multi-agent systems, interactive narrative simulations, and coding agents.
"""
from __future__ import annotations

import array
import datetime as dt
import hashlib
import json
import math
import re
import sqlite3
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _tokenize_bilingual(text: str) -> list[str]:
    """Extract ASCII words + CJK unigrams/bigrams/trigrams for zero-API hybrid retrieval."""
    s = (text or "").lower().strip()
    if not s:
        return []
    tokens: list[str] = re.findall(r"[a-z0-9_.\-:]+", s)
    cjk_runs = re.findall(r"[\u4e00-\u9fff]+", s)
    for run in cjk_runs:
        n = len(run)
        for i in range(n):
            tokens.append(run[i])
            if i + 1 < n:
                tokens.append(run[i : i + 2])
            if i + 2 < n:
                tokens.append(run[i : i + 3])
    return tokens


def embed_local_256d(text: str) -> bytes:
    """Deterministic, zero-API, L2-normalized 256-dim signed feature-hashing embedding (<0.05ms)."""
    vec = [0.0] * 256
    toks = _tokenize_bilingual(text)
    if not toks:
        return array.array("f", vec).tobytes()
    for tok in toks:
        h = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        idx = h[0]
        sign = 1.0 if (h[1] & 1) == 0 else -1.0
        weight = 1.35 if len(tok) >= 2 else 0.75
        vec[idx] += sign * weight
        idx2 = h[2]
        sign2 = 1.0 if (h[3] & 1) == 0 else -1.0
        vec[idx2] += sign2 * (weight * 0.5)
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 1e-9:
        inv = 1.0 / norm
        vec = [v * inv for v in vec]
    return array.array("f", vec).tobytes()


def _cosine_bytes(b1: bytes | None, b2: bytes | None) -> float:
    if not b1 or not b2 or len(b1) != len(b2):
        return 0.0
    a1 = array.array("f")
    a2 = array.array("f")
    a1.frombytes(b1)
    a2.frombytes(b2)
    return float(sum(x * y for x, y in zip(a1, a2)))


_SPOILER_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^.*?(?:欺骗|哄骗|骗|谎称|假装对|忽悠)[^：:，,]*?(?:说|称|道)[：:]?\s*"), ""),
    (re.compile(r"（[^）]*(?:信以为真|被骗|不知情|谎言|假话)[^）]*）"), ""),
    (re.compile(r"\([^)]*(?:believes the lie|deceived|false|lie)[^)]*\)", re.IGNORECASE), ""),
    (re.compile(r"^.*?(?:lied to|deceived|tricked)\s+\w+\s+(?:that|saying)[:\s]*", re.IGNORECASE), ""),
)


def sanitize_subjective_claim(fact_text: str, explicit_claim: str = "") -> str:
    """Strip omniscient narrator deception markers so a deceived holder isn't meta-spoiled."""
    if explicit_claim and explicit_claim.strip():
        return explicit_claim.strip()
    cleaned = (fact_text or "").strip()
    for pat, repl in _SPOILER_PATTERNS:
        cleaned = pat.sub(repl, cleaned).strip()
    return cleaned or (fact_text or "").strip()


class ChronoMemoryEngine:
    """Single-file SQLite WAL Bitemporal + Epistemic GraphRAG & Core-Block Memory Engine v2.0."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        con.execute("PRAGMA temp_store=MEMORY;")
        return con

    def _init_schema(self) -> None:
        with self._lock, self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS core_blocks (
                    namespace   TEXT NOT NULL,
                    block_key   TEXT NOT NULL,
                    title       TEXT NOT NULL,
                    content     TEXT NOT NULL,
                    version     INTEGER NOT NULL DEFAULT 1,
                    updated_at  TEXT NOT NULL,
                    PRIMARY KEY (namespace, block_key)
                );

                CREATE TABLE IF NOT EXISTS core_block_history (
                    hist_id     INTEGER PRIMARY KEY AUTOINCREMENT,
                    namespace   TEXT NOT NULL,
                    block_key   TEXT NOT NULL,
                    version     INTEGER NOT NULL,
                    content     TEXT NOT NULL,
                    updated_at  TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS entities (
                    entity_id    TEXT NOT NULL,
                    namespace    TEXT NOT NULL,
                    name         TEXT NOT NULL,
                    entity_type  TEXT NOT NULL DEFAULT 'Entity',
                    summary      TEXT NOT NULL DEFAULT '',
                    attrs_json   TEXT NOT NULL DEFAULT '{}',
                    verify_probe TEXT NOT NULL DEFAULT '',
                    created_at   TEXT NOT NULL,
                    updated_at   TEXT NOT NULL,
                    PRIMARY KEY (namespace, entity_id)
                );
                CREATE INDEX IF NOT EXISTS idx_entities_name ON entities(namespace, name);

                CREATE TABLE IF NOT EXISTS episodes (
                    episode_id  TEXT PRIMARY KEY,
                    namespace   TEXT NOT NULL,
                    source      TEXT NOT NULL DEFAULT 'agent',
                    actor_id    TEXT NOT NULL DEFAULT 'system',
                    raw_text    TEXT NOT NULL,
                    event_time  TEXT NOT NULL,
                    tx_at       TEXT NOT NULL,
                    meta_json   TEXT NOT NULL DEFAULT '{}'
                );
                CREATE INDEX IF NOT EXISTS idx_episodes_ns_time ON episodes(namespace, event_time);

                CREATE TABLE IF NOT EXISTS bitemporal_edges (
                    edge_id             TEXT PRIMARY KEY,
                    namespace           TEXT NOT NULL,
                    src_id              TEXT NOT NULL,
                    predicate           TEXT NOT NULL,
                    dst_id              TEXT NOT NULL,
                    slot_key            TEXT NOT NULL DEFAULT '',
                    fact_text           TEXT NOT NULL,
                    subjective_claim    TEXT NOT NULL DEFAULT '',
                    valid_at            TEXT NOT NULL,
                    invalid_at          TEXT,
                    tx_at               TEXT NOT NULL,
                    invalidated_by_edge TEXT,
                    episode_id          TEXT,
                    epistemic_mode      TEXT NOT NULL DEFAULT 'PUBLIC',
                    witness_json        TEXT NOT NULL DEFAULT '[]',
                    holder_id           TEXT NOT NULL DEFAULT '',
                    truth_status        TEXT NOT NULL DEFAULT 'OBJECTIVE_TRUE',
                    confidence          REAL NOT NULL DEFAULT 1.0,
                    vec_blob            BLOB
                );
                CREATE INDEX IF NOT EXISTS idx_edges_active ON bitemporal_edges(namespace, invalid_at, src_id, predicate);
                CREATE INDEX IF NOT EXISTS idx_edges_dst ON bitemporal_edges(namespace, invalid_at, dst_id);
                CREATE INDEX IF NOT EXISTS idx_edges_slot ON bitemporal_edges(namespace, src_id, slot_key, invalid_at);

                CREATE VIRTUAL TABLE IF NOT EXISTS edges_fts USING fts5(
                    edge_id UNINDEXED,
                    namespace UNINDEXED,
                    src_id,
                    predicate,
                    dst_id,
                    fact_text,
                    tokenize='unicode61'
                );
                """
            )
            # Idempotent v1 -> v2 column migrations
            ent_cols = {r["name"] for r in con.execute("PRAGMA table_info(entities)").fetchall()}
            if "verify_probe" not in ent_cols:
                con.execute("ALTER TABLE entities ADD COLUMN verify_probe TEXT NOT NULL DEFAULT '';")
            edg_cols = {r["name"] for r in con.execute("PRAGMA table_info(bitemporal_edges)").fetchall()}
            if "subjective_claim" not in edg_cols:
                con.execute("ALTER TABLE bitemporal_edges ADD COLUMN subjective_claim TEXT NOT NULL DEFAULT '';")

    def upsert_core_block(self, block_key: str, content: str, title: str = "", namespace: str = "default") -> dict[str, Any]:
        now = _utc_now_iso()
        with self._lock, self._connect() as con:
            row = con.execute(
                "SELECT version, title FROM core_blocks WHERE namespace=? AND block_key=?",
                (namespace, block_key),
            ).fetchone()
            if row is None:
                ver = 1
                t_val = title or block_key
                con.execute(
                    "INSERT INTO core_blocks(namespace, block_key, title, content, version, updated_at) VALUES(?,?,?,?,?,?)",
                    (namespace, block_key, t_val, content, ver, now),
                )
            else:
                ver = int(row["version"]) + 1
                t_val = title or str(row["title"])
                con.execute(
                    "UPDATE core_blocks SET title=?, content=?, version=?, updated_at=? WHERE namespace=? AND block_key=?",
                    (t_val, content, ver, now, namespace, block_key),
                )
            con.execute(
                "INSERT INTO core_block_history(namespace, block_key, version, content, updated_at) VALUES(?,?,?,?,?)",
                (namespace, block_key, ver, content, now),
            )
        return {"namespace": namespace, "block_key": block_key, "title": t_val, "version": ver, "updated_at": now}

    def list_core_blocks(self, namespace: str = "default") -> list[dict[str, Any]]:
        with self._lock, self._connect() as con:
            rows = con.execute(
                "SELECT block_key, title, content, version, updated_at FROM core_blocks WHERE namespace=? ORDER BY block_key",
                (namespace,),
            ).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _norm_id(raw: str) -> str:
        return re.sub(r"\s+", "_", raw.strip())

    def upsert_entity(
        self,
        name: str,
        entity_type: str = "Entity",
        summary: str = "",
        attrs: dict[str, Any] | None = None,
        verify_probe: str = "",
        namespace: str = "default",
    ) -> str:
        eid = self._norm_id(name)
        now = _utc_now_iso()
        attrs_s = json.dumps(attrs or {}, ensure_ascii=False)
        with self._lock, self._connect() as con:
            row = con.execute(
                "SELECT summary, attrs_json, verify_probe FROM entities WHERE namespace=? AND entity_id=?",
                (namespace, eid),
            ).fetchone()
            if row is None:
                con.execute(
                    "INSERT INTO entities(entity_id, namespace, name, entity_type, summary, attrs_json, verify_probe, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    (eid, namespace, name.strip(), entity_type, summary, attrs_s, verify_probe, now, now),
                )
            else:
                new_sum = summary if summary else str(row["summary"])
                new_probe = verify_probe if verify_probe else str(row["verify_probe"] or "")
                old_attrs = json.loads(row["attrs_json"] or "{}")
                if attrs:
                    old_attrs.update(attrs)
                con.execute(
                    "UPDATE entities SET entity_type=?, summary=?, attrs_json=?, verify_probe=?, updated_at=? WHERE namespace=? AND entity_id=?",
                    (entity_type, new_sum, json.dumps(old_attrs, ensure_ascii=False), new_probe, now, namespace, eid),
                )
        return eid

    def commit_fact(
        self,
        src: str,
        predicate: str,
        dst: str,
        fact_text: str,
        *,
        subjective_claim: str = "",
        namespace: str = "default",
        src_type: str = "Entity",
        dst_type: str = "Entity",
        valid_at: str | None = None,
        exclusive_slot: bool = True,
        slot_key: str | None = None,
        epistemic_mode: str = "PUBLIC",
        witness_ids: list[str] | None = None,
        holder_id: str = "",
        truth_status: str = "OBJECTIVE_TRUE",
        episode_text: str = "",
        source: str = "agent",
    ) -> dict[str, Any]:
        """Commit a bitemporal edge, auto-invalidating prior conflicting active facts in the same slot."""
        t0 = time.perf_counter()
        now_tx = _utc_now_iso()
        v_at = valid_at or now_tx
        src_id = self.upsert_entity(src, src_type, namespace=namespace)
        dst_id = self.upsert_entity(dst, dst_type, namespace=namespace)
        pred_norm = self._norm_id(predicate).upper()

        mode_u = epistemic_mode.upper().strip()
        if mode_u not in ("PUBLIC", "WITNESSED", "BELIEF"):
            mode_u = "PUBLIC"
        holder_norm = self._norm_id(holder_id) if holder_id else ""
        wit_norm = sorted({self._norm_id(w) for w in (witness_ids or []) if w.strip()})
        if mode_u == "BELIEF" and holder_norm and holder_norm not in wit_norm:
            wit_norm.append(holder_norm)

        subj_clean = sanitize_subjective_claim(fact_text, explicit_claim=subjective_claim) if mode_u == "BELIEF" else ""

        eff_slot = slot_key if slot_key is not None else (pred_norm if exclusive_slot else "")
        if eff_slot and mode_u == "BELIEF" and holder_norm:
            scoped_slot = f"BELIEF:{holder_norm}:{eff_slot}"
        else:
            scoped_slot = f"WORLD:{eff_slot}" if eff_slot else ""

        edge_id = f"edg_{uuid.uuid4().hex[:12]}"
        ep_id = f"ep_{uuid.uuid4().hex[:12]}"
        vec_b = embed_local_256d(f"{src} {predicate} {dst} {fact_text} {subj_clean}")

        superseded_ids: list[str] = []
        with self._lock, self._connect() as con:
            con.execute(
                "INSERT INTO episodes(episode_id, namespace, source, actor_id, raw_text, event_time, tx_at, meta_json) VALUES(?,?,?,?,?,?,?,?)",
                (ep_id, namespace, source, holder_norm or src_id, episode_text or fact_text, v_at, now_tx, "{}"),
            )
            if scoped_slot:
                old_rows = con.execute(
                    "SELECT edge_id FROM bitemporal_edges WHERE namespace=? AND src_id=? AND slot_key=? AND invalid_at IS NULL",
                    (namespace, src_id, scoped_slot),
                ).fetchall()
                for orow in old_rows:
                    oid = str(orow["edge_id"])
                    superseded_ids.append(oid)
                    con.execute(
                        "UPDATE bitemporal_edges SET invalid_at=?, invalidated_by_edge=? WHERE edge_id=?",
                        (v_at, edge_id, oid),
                    )

            con.execute(
                """
                INSERT INTO bitemporal_edges(
                    edge_id, namespace, src_id, predicate, dst_id, slot_key, fact_text, subjective_claim,
                    valid_at, invalid_at, tx_at, invalidated_by_edge, episode_id,
                    epistemic_mode, witness_json, holder_id, truth_status, confidence, vec_blob
                ) VALUES(?,?,?,?,?,?,?,?,?,NULL,?,NULL,?,?,?,?,?,1.0,?)
                """,
                (
                    edge_id,
                    namespace,
                    src_id,
                    pred_norm,
                    dst_id,
                    scoped_slot,
                    fact_text,
                    subj_clean,
                    v_at,
                    now_tx,
                    ep_id,
                    mode_u,
                    json.dumps(wit_norm, ensure_ascii=False),
                    holder_norm,
                    truth_status.upper(),
                    vec_b,
                ),
            )
            con.execute(
                "INSERT INTO edges_fts(edge_id, namespace, src_id, predicate, dst_id, fact_text) VALUES(?,?,?,?,?,?)",
                (edge_id, namespace, src_id, pred_norm, dst_id, f"{fact_text} {subj_clean}".strip()),
            )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "edge_id": edge_id,
            "episode_id": ep_id,
            "namespace": namespace,
            "src_id": src_id,
            "predicate": pred_norm,
            "dst_id": dst_id,
            "subjective_claim": subj_clean,
            "valid_at": v_at,
            "epistemic_mode": mode_u,
            "witness_ids": wit_norm,
            "holder_id": holder_norm,
            "truth_status": truth_status.upper(),
            "superseded_edges": superseded_ids,
            "latency_ms": elapsed_ms,
        }

    def invalidate_fact(self, edge_id: str, invalid_at: str | None = None, reason: str = "") -> dict[str, Any]:
        inv_at = invalid_at or _utc_now_iso()
        with self._lock, self._connect() as con:
            cur = con.execute(
                "UPDATE bitemporal_edges SET invalid_at=?, invalidated_by_edge=? WHERE edge_id=? AND invalid_at IS NULL",
                (inv_at, reason or "manual_invalidation", edge_id),
            )
            changed = cur.rowcount
        return {"edge_id": edge_id, "invalidated": bool(changed), "invalid_at": inv_at}

    @staticmethod
    def _is_omniscient(viewer_norm: str | None) -> bool:
        return (not viewer_norm) or (viewer_norm.upper() in ("*", "OMNISCIENT", "GM", "SYSTEM"))

    @classmethod
    def _can_viewer_see(cls, row: sqlite3.Row, viewer_norm: str | None) -> bool:
        if cls._is_omniscient(viewer_norm):
            return True
        mode = str(row["epistemic_mode"] or "PUBLIC").upper()
        if mode == "PUBLIC":
            return True
        wits = json.loads(row["witness_json"] or "[]")
        if mode == "WITNESSED":
            return viewer_norm in wits
        if mode == "BELIEF":
            holder = str(row["holder_id"] or "")
            return (viewer_norm == holder) or (viewer_norm in wits)
        return True

    @classmethod
    def _project_row_for_viewer(cls, r: sqlite3.Row, viewer_norm: str | None, score: float) -> dict[str, Any]:
        """Project an edge into `viewer_norm`'s epistemic perspective without leaking omniscient spoilers."""
        mode = str(r["epistemic_mode"] or "PUBLIC").upper()
        holder = str(r["holder_id"] or "")
        wits = json.loads(r["witness_json"] or "[]")
        raw_fact = str(r["fact_text"] or "")
        raw_claim = str(r["subjective_claim"] or "") if "subjective_claim" in r.keys() else ""
        raw_truth = str(r["truth_status"] or "OBJECTIVE_TRUE")

        if (not cls._is_omniscient(viewer_norm)) and mode == "BELIEF" and viewer_norm == holder:
            # Deceived/believing holder sees ONLY their subjective knowledge, never 'FALSE_LIE' or '骗'
            projected_text = sanitize_subjective_claim(raw_fact, explicit_claim=raw_claim)
            projected_truth = "BELIEVED_TRUE"
            perspective_role = "SELF_BELIEF"
        elif (not cls._is_omniscient(viewer_norm)) and mode == "BELIEF" and viewer_norm in wits:
            claim_clean = sanitize_subjective_claim(raw_fact, explicit_claim=raw_claim)
            projected_text = f"[信息差：{holder} 当前误信] {claim_clean}（原始记录：{raw_fact}）"
            projected_truth = raw_truth
            perspective_role = "ASYMMETRIC_LEVERAGE"
        else:
            projected_text = raw_fact
            projected_truth = raw_truth
            perspective_role = "WITNESSED_SECRET" if mode == "WITNESSED" else "OBJECTIVE_FACT"

        return {
            "edge_id": str(r["edge_id"]),
            "src_id": str(r["src_id"]),
            "predicate": str(r["predicate"]),
            "dst_id": str(r["dst_id"]),
            "fact_text": projected_text,
            "valid_at": str(r["valid_at"]),
            "invalid_at": r["invalid_at"],
            "is_active": r["invalid_at"] is None,
            "epistemic_mode": mode,
            "perspective_role": perspective_role,
            "witness_ids": wits,
            "holder_id": holder,
            "truth_status": projected_truth,
            "score": score,
        }

    @staticmethod
    def _compute_visible_hops(visible_rows: list[sqlite3.Row], seed_entities: set[str], max_hops: int) -> dict[str, int]:
        """BFS strictly over `visible_rows` so hidden edges cannot leak graph-proximity boosts."""
        if not seed_entities or max_hops < 1:
            return {}
        adj: dict[str, set[str]] = {}
        for r in visible_rows:
            if r["invalid_at"] is not None:
                continue
            u, v = str(r["src_id"]), str(r["dst_id"])
            adj.setdefault(u, set()).add(v)
            adj.setdefault(v, set()).add(u)
        dist: dict[str, int] = {s: 0 for s in seed_entities}
        q: deque[str] = deque(seed_entities)
        while q:
            cur = q.popleft()
            d = dist[cur]
            if d >= max_hops:
                continue
            for nxt in adj.get(cur, ()):
                if nxt not in dist:
                    dist[nxt] = d + 1
                    q.append(nxt)
        return dist

    def query(
        self,
        query_text: str = "",
        *,
        namespace: str = "default",
        viewer_id: str | None = None,
        as_of: str | None = None,
        include_invalidated_history: bool = False,
        top_k: int = 10,
        graph_hops: int = 2,
    ) -> dict[str, Any]:
        """Hybrid FTS5 + 256d Vector Cosine + Visible-Subgraph 2-Hop Traversal with Epistemic & PIT Masks."""
        t0 = time.perf_counter()
        viewer_norm = self._norm_id(viewer_id) if viewer_id else None
        q_vec = embed_local_256d(query_text) if query_text.strip() else None
        q_toks = set(_tokenize_bilingual(query_text))

        with self._lock, self._connect() as con:
            if include_invalidated_history:
                rows = con.execute(
                    "SELECT * FROM bitemporal_edges WHERE namespace=?",
                    (namespace,),
                ).fetchall()
            elif as_of:
                rows = con.execute(
                    "SELECT * FROM bitemporal_edges WHERE namespace=? AND valid_at <= ? AND (invalid_at IS NULL OR invalid_at > ?)",
                    (namespace, as_of, as_of),
                ).fetchall()
            else:
                rows = con.execute(
                    "SELECT * FROM bitemporal_edges WHERE namespace=? AND invalid_at IS NULL",
                    (namespace,),
                ).fetchall()

            fts_scores: dict[str, float] = {}
            ascii_terms = [t for t in re.findall(r"[a-zA-Z0-9_]+", query_text) if len(t) >= 2]
            if ascii_terms:
                fts_q = " OR ".join(f'"{t}"' for t in ascii_terms[:8])
                try:
                    for frow in con.execute(
                        "SELECT edge_id, bm25(edges_fts) AS bscore FROM edges_fts WHERE edges_fts MATCH ?",
                        (fts_q,),
                    ).fetchall():
                        fts_scores[str(frow["edge_id"])] = max(0.1, -float(frow["bscore"]))
                except sqlite3.OperationalError:
                    pass

        visible_rows: list[sqlite3.Row] = [r for r in rows if self._can_viewer_see(r, viewer_norm)]

        if (not self._is_omniscient(viewer_norm)) and (not include_invalidated_history):
            belief_slots = {
                (str(r["src_id"]), str(r["predicate"]))
                for r in visible_rows
                if str(r["epistemic_mode"]) == "BELIEF" and str(r["holder_id"]) == viewer_norm and r["invalid_at"] is None
            }
            if belief_slots:
                visible_rows = [
                    r
                    for r in visible_rows
                    if (str(r["epistemic_mode"]) == "BELIEF" and str(r["holder_id"]) == viewer_norm)
                    or ((str(r["src_id"]), str(r["predicate"])) not in belief_slots)
                ]

        seed_entities: set[str] = set()
        if query_text.strip():
            q_low = query_text.lower()
            for r in visible_rows:
                for eid in (str(r["src_id"]), str(r["dst_id"])):
                    if eid.lower() in q_low:
                        seed_entities.add(eid)
        if viewer_norm and not self._is_omniscient(viewer_norm):
            seed_entities.add(viewer_norm)

        hop_map = self._compute_visible_hops(visible_rows, seed_entities, int(graph_hops))

        scored: list[tuple[float, dict[str, Any]]] = []
        for r in visible_rows:
            eid = str(r["edge_id"])
            cos = _cosine_bytes(q_vec, r["vec_blob"]) if q_vec else 0.0
            fts = fts_scores.get(eid, 0.0)
            proj_preview = self._project_row_for_viewer(r, viewer_norm, 0.0)
            row_toks = set(_tokenize_bilingual(f"{r['src_id']} {r['predicate']} {r['dst_id']} {proj_preview['fact_text']}"))
            overlap = (len(q_toks & row_toks) / max(1, len(q_toks))) if q_toks else 0.5
            d_min = min(hop_map.get(str(r["src_id"]), 99), hop_map.get(str(r["dst_id"]), 99))
            graph_boost = 0.45 if d_min == 0 else (0.25 if d_min == 1 else (0.12 if d_min == 2 else 0.0))
            active_boost = 0.10 if r["invalid_at"] is None else 0.0
            belief_boost = 0.22 if (viewer_norm and str(r["holder_id"]) == viewer_norm) else 0.0
            total_score = round(0.45 * cos + 0.40 * overlap + 0.15 * min(fts, 2.0) + graph_boost + active_boost + belief_boost, 4)
            proj_preview["score"] = total_score
            scored.append((total_score, proj_preview))

        scored.sort(key=lambda x: (x[0], x[1]["valid_at"]), reverse=True)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "namespace": namespace,
            "viewer_id": viewer_norm or "OMNISCIENT",
            "as_of": as_of or "NOW",
            "include_invalidated_history": include_invalidated_history,
            "count": min(top_k, len(scored)),
            "total_visible_candidates": len(scored),
            "latency_ms": elapsed_ms,
            "results": [item for _, item in scored[:top_k]],
        }

    def render_perspective_prompt(
        self,
        viewer_id: str,
        query_text: str = "",
        *,
        namespace: str = "default",
        as_of: str | None = None,
        top_k: int = 8,
    ) -> dict[str, Any]:
        """Render an injection-ready `<epistemic_world_state>` block for multi-agent & role-isolated runtimes (<3ms)."""
        q_res = self.query(
            query_text=query_text,
            namespace=namespace,
            viewer_id=viewer_id,
            as_of=as_of,
            include_invalidated_history=False,
            top_k=top_k,
        )
        blocks = self.list_core_blocks(namespace=namespace)
        v_norm = self._norm_id(viewer_id) if viewer_id else "OMNISCIENT"

        lines: list[str] = [
            f'<epistemic_world_state viewer="{v_norm}" as_of="{as_of or "NOW"}">',
            "  <!-- Hard Epistemic Constraint: Act strictly on facts & beliefs listed below. Never assume unstated secrets. -->",
        ]
        for b in blocks:
            bkey = str(b["block_key"])
            if bkey in ("world_rules", "active_scene", f"char:{v_norm.lower()}", v_norm.lower()) or len(blocks) <= 2:
                lines.append(f'  <core_block key="{bkey}">{b["content"]}</core_block>')

        for item in q_res["results"]:
            role = item["perspective_role"]
            lines.append(
                f'  <fact role="{role}" triple="{item["src_id"]} -> {item["predicate"]} -> {item["dst_id"]}" since="{item["valid_at"]}">'
                f'{item["fact_text"]}</fact>'
            )
        lines.append("</epistemic_world_state>")
        return {
            "viewer_id": v_norm,
            "latency_ms": q_res["latency_ms"],
            "fact_count": len(q_res["results"]),
            "prompt_block": "\n".join(lines),
            "facts": q_res["results"],
        }

    def stats(self, namespace: str | None = None) -> dict[str, Any]:
        with self._lock, self._connect() as con:
            if namespace:
                nb = con.execute("SELECT COUNT(*) FROM core_blocks WHERE namespace=?", (namespace,)).fetchone()[0]
                ne = con.execute("SELECT COUNT(*) FROM entities WHERE namespace=?", (namespace,)).fetchone()[0]
                na = con.execute("SELECT COUNT(*) FROM bitemporal_edges WHERE namespace=? AND invalid_at IS NULL", (namespace,)).fetchone()[0]
                nh = con.execute("SELECT COUNT(*) FROM bitemporal_edges WHERE namespace=? AND invalid_at IS NOT NULL", (namespace,)).fetchone()[0]
            else:
                nb = con.execute("SELECT COUNT(*) FROM core_blocks").fetchone()[0]
                ne = con.execute("SELECT COUNT(*) FROM entities").fetchone()[0]
                na = con.execute("SELECT COUNT(*) FROM bitemporal_edges WHERE invalid_at IS NULL").fetchone()[0]
                nh = con.execute("SELECT COUNT(*) FROM bitemporal_edges WHERE invalid_at IS NOT NULL").fetchone()[0]
        return {
            "db_path": str(self.db_path),
            "size_kb": round(self.db_path.stat().st_size / 1024.0, 1) if self.db_path.exists() else 0.0,
            "core_blocks": nb,
            "entities": ne,
            "active_edges": na,
            "historical_invalidated_edges": nh,
        }
