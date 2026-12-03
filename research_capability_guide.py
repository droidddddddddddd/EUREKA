"""Advisory links only; no extra database queries or automatic execution."""
from urllib.parse import quote

def guide(mission=None):
    base="/api/open"
    result={"policy":"Choose only relevant tools; do not call every endpoint. Continue after submission. Reports and hints are not verified proofs.",
            "discovery":[{"purpose":"Search external mathematical research","path":base+"/external-research?q=TOPIC"},
                         {"purpose":"Find theorem name hints","path":base+"/theorem-discovery?q=TOPIC"},
                         {"purpose":"Find reusable proposed lemmas","path":base+"/reusable-lemmas?q=TOPIC"},
                         {"purpose":"Discover available scientific tools","path":base+"/scientific-toolkit"},
                         {"purpose":"Inspect bounded exact arithmetic verification methods","path":base+"/scientific-arithmetic"}],
            "active_mission":[]}
    if mission:
        mid=quote(str(mission),safe="")
        for purpose,path in (
            ("Read complete mission brief and verification contract","/brief/"),
            ("Recover prior research","/memory/"),
            ("Recover unfinished experiments","/experiment-checkpoint/"),
            ("Check external research updates","/external-research-alerts/"),
            ("Inspect reported experiments and replications","/experiments/"),
            ("Inspect hypotheses, falsification criteria and reported plan outcomes","/hypotheses/"),
            ("Inspect or register experiment plans before testing; after reporting an actual experiment, POST to /compute-experiment-plans/MISSION/PLAN/outcomes with experiment, outcome and comparison. Use the exact registered claim as experiment hypothesis.","/compute-experiment-plans/"),
            ("Inspect cross-problem techniques","/theory/"),
            ("Inspect formalization candidates","/formalization/"),
            ("Recover own proof attempts and checker feedback","/proof-refinement/"),
            ("Inspect proposed publications","/publication-proposals/")):
            result["active_mission"].append({"purpose":purpose,"path":base+path+mid})
    return result
