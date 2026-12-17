# -*- coding: utf-8 -*-
"""Zero-LLM Bilingual Epistemic Clause Extractor (<2ms deterministic fallback).

Extracts witnessed object locations, interpersonal false-belief claims, eavesdropping events,
and relationship transitions in both English and Chinese.
"""
import re


# EVOLVE-BLOCK-START
def extract_epistemic_events(dialogue_text: str, present_characters: list[str]) -> list[dict]:
    """Extract structured epistemic & bitemporal state edges from a multi-character scene."""
    events = []
    present = [c.strip() for c in (present_characters or []) if c and c.strip()]
    text = dialogue_text or ""
    W = r"[A-Za-z0-9_\u4e00-\u9fff]"

    def ev(src, pred, dst, mode, wit, holder="", truth="OBJECTIVE_TRUE", claim=""):
        events.append({
            "src": src,
            "predicate": pred,
            "dst": dst,
            "epistemic_mode": mode,
            "witness_ids": sorted(set(wit)),
            "holder_id": holder,
            "truth_status": truth,
            "subjective_claim": claim,
        })

    sents = [s.strip() for s in re.split(r"[。！？!?\r\n]+", text) if s.strip()]
    last_actor = ""

    for s in sents:
        parts = re.split(
            r"[;；]|，(?=其实|实际上|但|却|暗地里|随后|然后|同时)|,\s*(?=and lied|while |but )",
            s,
        )
        for cl in parts:
            cl = cl.strip(" ，,")
            if not cl:
                continue

            # 0a. English "after X left, Y slipped item behind loc" / whisper
            m = re.search(
                r"after \w+ [\w ]*?, (\w+) (?:slipped|put|placed|moved|hid|stashed|tucked) (?:the )?(\w+) (?:behind|into|inside|in|under|beneath) (?:the )?(\w+)",
                cl, re.I)
            if m and m.group(1) in present:
                a, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a])
                continue
            if re.search(r"梦见|白日梦|假装|想象|暗想|dreamed|imagined|pretend", cl, re.I) and not re.search(r"其实", cl):
                continue
            m = re.search(
                r"(\w+) whispered to (\w+)[:：]\s*[\"“]?(?:the )?(\w+) (?:is|was) (?:hidden|stored|kept|placed) (?:in|inside|behind|under) (?:the )?(\w+)",
                cl, re.I)
            if m:
                a, b, item, loc = m.groups()
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a, b])
                continue
            # 0b. Chinese: after X left, Y put item into loc
            m = re.search(
                rf"等({W}+?)(?:关门)?走远后[，,]({W}+?)(?:才)?把({W}+?)(?:塞进|塞到|放进|锁进|藏进)({W}+)",
                cl)
            if m:
                _x, a, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a])
                continue

            # 1. Chinese lie
            m = re.search(
                rf"({W}{{1,12}}?)(?:欺骗|哄骗|谎称|骗)({W}{{1,12}}?)[，,]?说?[：:\s]*({W}+?)(?:其实)?(?:放在|存放在|藏在|锁在|寄往|在)({W}+)",
                cl,
            )
            if m and not re.search(r"其实", cl[: m.start(3)]):
                liar, victim, item, loc = m.groups()
                last_actor = liar
                ev(item, "LOCATED_AT", loc, "BELIEF", [liar, victim], victim, "FALSE_LIE", f"{item}在{loc}")
                continue

            # 2. English lie
            m = re.search(
                r"(?:(\w+)\s+)?lied to (\w+) that (?:the )?(\w[\w ]*?) (?:was|were) (?:stored|placed|kept|at|in)(?: in| at)? (?:the )?(\w[\w ]*)",
                cl,
            )
            if m:
                liar, victim, item, loc = m.groups()
                liar = liar or last_actor
                if liar:
                    last_actor = liar
                ev(
                    item,
                    "LOCATED_AT",
                    loc,
                    "BELIEF",
                    [x for x in (liar, victim) if x],
                    victim,
                    "FALSE_LIE",
                    f"{item} is in {loc}",
                )
                continue

            # 3. Chinese eavesdrop
            m = re.search(
                rf"({W}+?)躲在.*?偷听到了?[：:]\s*({W}+?)把({W}+?)(?:放进|锁进|藏进)了?({W}+)",
                cl,
            )
            if m:
                e, a, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a, e])
                continue

            # 4. English eavesdrop
            m = re.search(
                r"(\w+) overheard.*?[:：]\s*(\w+) (?:secretly )?(?:stashed|hid|locked) (?:the )?(\w[\w ]*?) (?:inside|in) (?:the )?(\w[\w ]*)",
                cl,
            )
            if m:
                e, a, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a, e])
                continue

            # 5. Truth confession
            m = re.search(
                rf"({W}+?)向({W}+?)坦白真相[：:]\s*({W}+?)其实(?:存放在|放在|锁在|在)({W}+)",
                cl,
            )
            if m:
                a, b, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a, b])
                continue

            # 6. Chinese secret hide
            m = re.search(
                rf"(?:其实|实际上|暗地里)?(?:({W}{{1,12}}?)(?:悄悄|独自|偷偷|暗中|已经)?)?(?:将|把)({W}+?)(?:藏进|锁进|放进|藏在|锁在|放在)了?({W}+)",
                cl,
            )
            if m:
                a, item, loc = m.groups()
                if a:
                    for c in sorted(present, key=len, reverse=True):
                        if c in a:
                            a = c
                            break
                if not a or a in ("他", "她", "它", "自己") or (present and a not in present):
                    a = last_actor
                wit = [a] if a else present
                ev(item, "LOCATED_AT", loc, "WITNESSED" if wit else "PUBLIC", wit)
                continue

            # 7. English secret hide
            m = re.search(
                r"(\w+) (?:secretly )?(?:locked|hid|stashed) (?:the )?(\w[\w ]*?) (?:inside|in) (?:the )?(\w[\w ]*)",
                cl,
            )
            if m:
                a, item, loc = m.groups()
                last_actor = a
                ev(item, "LOCATED_AT", loc, "WITNESSED", [a])
                continue

            # 8. Relationship transitions
            m = re.search(
                rf"({W}{{1,12}}?)(?:与|和|跟)({W}{{1,12}}?)(?:在{W}+?)?(?:彻底|正式)?(?:公开决裂成为|冰释前嫌重新结为|重新结为|结为)({W}+)",
                cl,
            )
            if m:
                a, b, _st = m.groups()
                ev(
                    a,
                    "RELATIONSHIP_WITH",
                    b,
                    "PUBLIC" if "公开" in cl else "WITNESSED",
                    [a, b] + present,
                )

    # ---- post-normalisation ----
    out = []
    prev_item = ""
    for e in events:
        d = e["dst"]
        if d.endswith("了"):
            d = d[:-1]
        if e["predicate"] == "RELATIONSHIP_WITH":
            for c in sorted(present, key=len, reverse=True):
                if d.startswith(c):
                    d = c
                    break
            e["witness_ids"] = sorted(set(w for w in e["witness_ids"] if w in present) | {e["src"], d})
        else:
            if e["src"] in ("它", "it", "It", "他", "她") and prev_item:
                e["src"] = prev_item
            if e["epistemic_mode"] == "WITNESSED":
                ws = [w for w in e["witness_ids"] if w in present]
                if ws and len(ws) == len(e["witness_ids"]):
                    e["witness_ids"] = sorted(set(ws))
        e["dst"] = d
        if e["predicate"] == "LOCATED_AT" and e["src"] not in ("它", "it"):
            prev_item = e["src"]
        out.append(e)
    events = out
    return events
# EVOLVE-BLOCK-END
