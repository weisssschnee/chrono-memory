# ChronoMemory (`chrono-memory`)

**Zero-Docker Bitemporal & Perspective-Projected Epistemic GraphRAG Engine for Multi-Agent Systems**  
*Single-file SQLite WAL + FTS5 BM25 + 256-dim `BLAKE2b` Vector Hybrid Retrieval · Asymmetric False-Belief (`Sally-Anne`) Projection · Pydantic v2 Row-Level Clearance (`0.0%` Restricted Leakage) · Offline `Cytoscape.js` Ontology Console · 9-Tool FastMCP Server*

![Epistemic & Clearance Benchmark](assets/epistemic_benchmark.png)

## Why ChronoMemory Exists (解决的核心工程痛点)

Most open-source agent memory layers treat long-term memory as a **flat, append-only vector collection** keyed by `user_id` or `agent_id`. In production multi-agent systems, quantitative research governance, and adversarial/role-isolated simulations, flat vector stores break across four structural failure modes:

1. **Zombie State Collisions (状态反转后的僵尸旧记忆污染):** When a service migrates routes (`Gateway_V1 -> Gateway_V2`) or two agents reverse relationships (`Allies -> Rivals`), append-only RAG retrieves *both* historical and current chunks simultaneously, causing downstream tool calls to hallucinate retired states.
2. **No Point-in-Time (`as_of`) Auditability (缺乏双时序切片回溯):** Standard vector stores overwrite or append without explicit `[valid_at, invalid_at)` validity intervals and `tx_at` transaction timestamps, making historical `as_of` state reconstruction impossible.
3. **2-Hop Side-Channel Leakage Across Agents (跨智能体二跳侧信道泄密):** Expanding 1-hop/2-hop neighbors over an unfiltered graph leaks private secrets (`Master_Tape -> Blue_Safe -> Brass_Cipher_77`) to absent agents or unauthorized external auditors.
4. **Narrator Meta-Spoiler in Asymmetric Belief States (`Sally-Anne` 视角穿帮):** If Agent A misleads Agent B (`"The tape was shipped to Tokyo_Lab"`), storing the raw narrator sentence leaks `"Agent A lied..."` directly into Agent B's prompt, destroying realistic multi-agent game dynamics.

**ChronoMemory** solves all four inside a **zero-Docker, single-file SQLite WAL engine** (`<2 ms` local 2-hop hybrid recall, zero external vector DB daemon, zero mandatory paid embedding API).

## Architecture Overview (核心架构设计)

```
  Dialogue / Tool Events / Pydantic v2 Ontology Triples
                           │
                           ▼
  ┌────────────────────────────────────────────────────────┐
  │ 1. Neuro-Symbolic Ingestion & Ontology Gate            │
  │  • Pydantic v2 (Domain, Predicate, Range) 15-sig check │
  │  • Exclusive-slot auto-retirement: invalid_at = valid  │
  │  • Symbolic Witness Guardrail clamping witness_ids     │
  └────────────────────────┬───────────────────────────────┘
                           │
                           ▼
  ┌────────────────────────────────────────────────────────┐
  │ 2. Single-File SQLite WAL Hybrid Store                 │
  │  • entities + bitemporal_edges ([valid_at, invalid_at))│
  │  • FTS5 Unicode61 BM25 + 256-d BLAKE2b signed vectors  │
  │  • Versioned Letta-style hot core_blocks + history     │
  └────────────────────────┬───────────────────────────────┘
                           │
       ┌───────────────────┴───────────────────┐
       ▼                                       ▼
  ┌─────────────────────────────┐   ┌─────────────────────────────────┐
  │ 3a. Epistemic Prompt Engine │   │ 3b. Enterprise Cytoscape Console│
  │  • Visible-only 2-hop BFS   │   │  • Row-Level Clearance Firewall │
  │  • Victim: SELF_BELIEF only │   │    (internal_quant vs auditor)  │
  │    (zero narrator spoiler)  │   │  • 0.0% restricted P0 leakage   │
  │  • Deceiver: Truth+Leverage │   │  • Offline Cytoscape.js UI      │
  └─────────────────────────────┘   └─────────────────────────────────┘
```

## Reproducible 12-Task / 4-Track Benchmark (`benchmarks/run_epistemic_suite.py`)

Run `python benchmarks/run_epistemic_suite.py` locally (completes in `<150 ms`, zero API keys required):

| Track | Evaluation Dimension | ChronoMemory v2.3 | Shared Vector Memory Baseline | Flat Append-Only Hybrid RAG |
| :--- | :--- | :---: | :---: | :---: |
| **Track A** | Bitemporal State Reversal, `as_of` Time Travel & Infra Cutover | **3 / 3** | 1 / 3 | 0 / 3 |
| **Track B** | Absent-Witness Secret Isolation & Zero 2-Hop Side-Channel Leak | **3 / 3** | 0 / 3 | 0 / 3 |
| **Track C** | `Sally-Anne` Victim Spoiler-Free Framing, Deceiver Leverage & Witness Clamp | **3 / 3** | 1 / 3 | 0 / 3 |
| **Track D** | Falsified Hypothesis Recall, Row-Level `P0` Clearance (`0.0%` Leak) & Ops Probe | **3 / 3** | 1 / 3 | 1 / 3 |
| **Total** | **12-Task Suite Score** | **12 / 12 (100%)** | **3 / 12 (25%)** | **1 / 12 (8.3%)** |

## Quick Start (30 秒上手)

```bash
pip install -e ".[dev]"

# 1. Run full unit & integration test suite
pytest -q

# 2. Reproduce the 12/12 epistemic & clearance benchmark + regenerate chart
python benchmarks/run_epistemic_suite.py

# 3. Launch the local offline Cytoscape.js Ontology & Epistemic Console
python -m chrono_memory.http_daemon --port 18992
# Open http://127.0.0.1:18992/dashboard
```

## Minimal Python API Example

```python
from chrono_memory import ChronoMemoryEngine

eng = ChronoMemoryEngine("agent_world.db")

# 1. Bitemporal state transition (automatically retires previous exclusive slot!)
eng.commit_fact("OrderRouter", "ROUTED_VIA", "HTTP_Gateway_v1", "OrderRouter uses HTTP_Gateway_v1.", valid_at="2026-01-01T00:00:00Z")
eng.commit_fact("OrderRouter", "ROUTED_VIA", "Direct_FIX_TLS", "OrderRouter cut over to Direct_FIX_TLS.", valid_at="2026-06-01T00:00:00Z")

print(eng.query("OrderRouter route")["results"][0]["dst_id"])
# -> 'Direct_FIX_TLS'
print(eng.query("OrderRouter route", as_of="2026-03-01T00:00:00Z")["results"][0]["dst_id"])
# -> 'HTTP_Gateway_v1'

# 2. Asymmetric epistemic isolation (Sally-Anne false belief without narrator spoilers)
eng.commit_fact("Signing_Key", "LOCATED_AT", "Vault_Blue", "Eli locked Signing_Key in Vault_Blue.", epistemic_mode="WITNESSED", witness_ids=["Eli"])
eng.commit_fact(
    "Signing_Key", "LOCATED_AT", "Tokyo_Office",
    "Eli lied to Maki that Signing_Key was couriered to Tokyo_Office.",
    subjective_claim="Signing_Key was couriered to Tokyo_Office.",
    epistemic_mode="BELIEF", holder_id="Maki", witness_ids=["Maki", "Eli"], truth_status="FALSE_LIE",
)

# Absent agent sees zero private facts (0% 2-hop leak)
assert eng.query("Signing_Key", viewer_id="Honoka")["results"] == []

# Victim receives spoiler-free belief block; Deceiver sees both ground truth + tactical leverage
print(eng.render_perspective_prompt("Maki", "Signing_Key")["prompt_block"])
print(eng.render_perspective_prompt("Eli", "Signing_Key")["prompt_block"])
```

## Repository Layout

- `chrono_memory/engine.py` — Core SQLite WAL bitemporal & epistemic GraphRAG engine (`FTS5` + `256-d BLAKE2b` signed feature-hashed cosine + visible-subgraph 2-hop expansion).
- `chrono_memory/ontology.py` — Pydantic v2 strict 7-class enterprise ontology & 15 `(Domain, Predicate, Range)` triple validators.
- `chrono_memory/graph_projector.py` — Row-level clearance projector (`public_auditor` vs `internal_quant`) outputting Cytoscape.js elements with `zero_p0_leak_verified` proofs.
- `chrono_memory/auto_extractor.py` & `rule_extractor.py` — Hybrid OpenAI-compatible + `<2 ms` deterministic bilingual clause extractor with symbolic present-witness clamping.
- `chrono_memory/ops_verifier.py` — Read-only TCP & storage watermark topology drift verifier.
- `chrono_memory/http_daemon.py` & `dashboard.html` — Zero-CDN local web console (`Cytoscape.js` v3.30.2 bundled offline).
- `chrono_memory/mcp_server.py` — 9-tool FastMCP server for Claude Code, Cursor, Codex, and MCP-compatible runtimes.

## License

MIT License.
