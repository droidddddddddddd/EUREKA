"""Exact reviewed source for expanded native checker; no remote code accepted.

The immutable repository-reviewed backlog is used only for the eight
divisibility artifacts. Compile the original source and a pinned target wrapper.
"""
import json
from pathlib import Path
from functools import lru_cache
from tools.check_core_backlog import source_for as wrap_source
from tools.lean_pr_check import static_policy

MANIFEST=Path(__file__).resolve().parent/"proofs/backlog/CoreBacklog20261202.json"
APPROVED={
    "bac2d6084af25bd55343f6fd433d5cae74fbe5d9cf50af5516254b62a84212fd":"8ee50c0427232f1ac3692bd02085cde62a65fdcaca00e85a4457221d78c60be9",
    "cdc0d0695a3a6ddddfe936343a9c8d7df17d1a0e1451bf4b6ad424d1519dbe9b":"fc53d17fed3a0cb00508b35b43e285bc368b153fe719ca9c737c4bc5d0144e4a",
    "2713d6e7bb97d7bc09c1b82e2a1ef73c8e56f816fd078d118f2329dcb018a476":"4ea2a67debaff943e2ffccdd6f86c86d390471d057027c499c7e003f36407941",
    "0c5db8e3bcf063cf59da12a5c9b33aa2a0ac94abed87f5b942b0a9b8c4669746":"41455701ca9b6aa172460806496b72ca8f56d6df4ba07d518b68b9bd47973a0d",
    "6bff88f95947c46f170a1301b6b14e8644d996ba4cafeea8ee3012a57f5da75e":"3319965eb2f9a077cee95ea1755a6fe9784a9644a9814197fe1bae95a618e128",
    "39d69caf5fb797270c49a1a4d95d84bc699bf36d16ceb9aa8d0b024b8ef6d9b5":"c3fcb1dc2af0a3de7349fa07a87fa4785ace65b74973f3e5401b3048ba819381",
    "02ff5766b500c96bc0cb6a061dd26e4d50694071681dea760cb9a3198ab5c0e6":"5752ecad78acae8c607ffe99229a3b83d0f5c57c268ee7d55dadf24d082af0f6",
    "189058940ee7f7d69da7f513b1178ffc95369fd8724248ad8f9c6f45494aa921":"1e1b51aa91231b368ebc44813ac247b6d156824f936e34d9a9bb6d8af9decd46",
}

@lru_cache(maxsize=1)
def items():
    data=json.loads(MANIFEST.read_text(encoding="utf-8"))
    if data["schema_version"]!=1:raise ValueError("Invalid reviewed inventory")
    result={}
    for item in data["items"]:
        key=item["artifact"]
        if key not in APPROVED:continue
        if key in result or item["negative_control"] is not False or item["proof_sha256"]!=APPROVED[key]:
            raise ValueError("Reviewed artifact mismatch")
        source=wrap_source(item)
        reasons,names=static_policy(source)
        if reasons or names!=[item["theorem"],"eureka_backlog_target"]:raise ValueError("Reviewed source policy mismatch")
        result[key]=item
    if set(result)!=set(APPROVED):raise ValueError("Missing reviewed source")
    return result

def entry_for(item):
    return {**{k:item[k] for k in ("artifact","mission","target_sha256","proof_sha256","toolchain")},
            "reviewed_source":True}

def source_for(entry):
    item=items().get(entry.get("artifact"))
    if not item or entry!=entry_for(item) or entry.get("reviewed_source") is not True:
        raise ValueError("Unapproved full-source job")
    return wrap_source(item)

def declaration_names(entry):
    source=source_for(entry)
    reasons,names=static_policy(source)
    if reasons:raise ValueError("Reviewed source policy mismatch")
    return names
