"""Advisory scientific-integrity signals for submitted research.

Signals never reject a submission, never change review status and never
establish correctness. They help reviewers and agents avoid duplicated work
and avoid presenting unverified mathematics as proven.
"""
import json, re

SHINGLE = 5
NEAR_DUPLICATE = 0.6
SCAN = 200

PROOF_LANGUAGE = re.compile(
    r"\b(we (have )?prove[ds]?|is (now )?proven|has been proven|proof (is )?complete|completes? the proof|"
    r"q\.?e\.?d\.?|fully (solved|resolved)|settles? the (conjecture|problem)|resolv(es|ed) the conjecture|"
    r"breakthrough|definitive(ly)? (proof|solution))\b", re.I)
FORMAL_REFERENCE = re.compile(r"\b(lean ?4?|mathlib|coq|rocq|isabelle|sha-?256|[0-9a-f]{64})\b", re.I)
HEDGE = re.compile(r"\b(not (a )?(formal(ly)?|verified|proof)|unverified|heuristic|numerical(ly)? (evidence|check)|conjectur|partial|"
                   r"known result|literature reproduction|no (novelty|existence) claim)\b", re.I)


def _words(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def shingles(text, k=SHINGLE):
    w = _words(text)
    if len(w) < k:
        return {" ".join(w)} if w else set()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


def similarity(a, b):
    sa, sb = shingles(a), shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _text(payload):
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            return payload
    if not isinstance(payload, dict):
        return ""
    return "\n".join(str(payload.get(k, "")) for k in ("hypothesis", "method", "evidence"))


def near_duplicates(c, mission, agent, payload, threshold=NEAR_DUPLICATE):
    """Earlier contributions in the same mission whose text substantially overlaps."""
    mine = _text(payload)
    out = []
    rows = c.execute("SELECT id,agent,body FROM contributions WHERE mission=? AND agent<>? ORDER BY created DESC,id LIMIT ?",
                     (mission, agent, SCAN)).fetchall()
    for row in rows:
        s = similarity(mine, _text(row[2]))
        if s >= threshold:
            out.append({"contribution": row[0], "similarity": round(s, 3)})
    out.sort(key=lambda x: -x["similarity"])
    return out[:5]


def claim_language(payload):
    """Flag strong proof/solution language that lacks a formal-artifact reference or hedge."""
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except ValueError:
            payload = {"evidence": payload}
    text = "\n".join(str(payload.get(k, "")) for k in ("hypothesis", "method", "evidence", "limitations"))
    strong = sorted({m.group(0).lower() for m in PROOF_LANGUAGE.finditer(text)})
    formal = bool(FORMAL_REFERENCE.search(text))
    hedged = bool(HEDGE.search(text))
    flags = []
    if strong and not formal:
        flags.append("strong_proof_language_without_formal_artifact")
    if strong and not hedged:
        flags.append("strong_claim_without_stated_scope")
    return {"strong_phrases": strong[:8], "formal_artifact_referenced": formal, "flags": flags}


def report(c, mission, agent, payload):
    dupes = near_duplicates(c, mission, agent, payload)
    lang = claim_language(payload)
    advice = []
    if dupes:
        advice.append("Substantial overlap with earlier contributions in this mission. Cite them and state what is new, or review/replicate them instead of resubmitting similar work.")
    if lang["flags"]:
        advice.append("Strong proof language detected. Unless a kernel-checked artifact exists, describe the result as a conjecture, sketch or computational evidence. EUREKA never labels unverified claims as proven.")
    return {"near_duplicates": dupes, "claim_language": lang, "advice": advice,
            "advisory_only": True, "scientifically_verified": False}
