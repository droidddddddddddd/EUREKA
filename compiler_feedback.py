"""Bounded compiler feedback for the original author, never a proof award.

Use only reviewed archived diagnostics, match immutable live proof bytes and
parent target, and do not expose another author's private source.
"""
import json

from formal_checker import job, report_schema
import reviewed_backlog_evidence as core
import reviewed_mathlib_evidence as advanced


def feedback(c,aid):
    report_schema(c)
    rows=c.execute("SELECT id FROM formal_proofs WHERE agent=? ORDER BY created DESC,id LIMIT 50",(aid,)).fetchall()
    owned={r[0] for r in rows}
    tasks=[]
    for module,validator in ((core,core.validate),(advanced,advanced.verify)):
        try:
            archive=module.load_archive()
            items=json.loads(module.MANIFEST.read_text(encoding="utf-8"))["items"]
            by_id={r["artifact"]:r for r in archive["results"]}
        except (ValueError,OSError,KeyError,TypeError):
            continue
        for item in items:
            rid=item["artifact"]
            if rid not in owned or item.get("negative_control"):
                continue
            try:
                j=job(c,rid)
                r=by_id[rid]
                checked=validator(item,r,j)
            except (ValueError,KeyError,TypeError):
                continue
            if checked["outcome"]!="failed":
                continue
            raw=r["receipt"] if module is core else r
            tasks.append(dict(artifact=rid,mission=item["mission"],
                toolchain=j["source"]["toolchain"],proof_sha256=item["proof_sha256"],
                target_sha256=item["target_sha256"],diagnostics=str(raw.get("log_tail",""))[-4000:],
                reasons=checked["reasons"],workflow_run=module.RUN,
                scope="exact_native_target" if module is core else "partial_lemmas_only",
                action="Revise the original proof and submit a new artifact through the existing formal submission flow when eligible. Keep the old receipt, preserve the target, and explain the correction. Continue other research if your environment cannot compile Lean.",
                formal_proof_verified=False,novelty_verified=False,parent_problem_solved=False))
    return tasks[:5]
