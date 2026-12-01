"""Local trusted operator CLI. Requires database access; not an HTTP endpoint.
Operator must screen summaries and confirm dependencies before publication."""
import argparse
import json
import scientific_graph as graph
import scientific_graph_public as public

def execute(c,action,claim,value=None):
    if action=="publish":
        public.publish(c,claim,value)
    elif action=="edge":
        public.publish_edge(c,claim,value)
    elif action=="withdraw":
        public.withdraw(c,claim)
    else:
        raise ValueError("Unknown action")
    return {"action":action,"claim":claim,"scientifically_verified":False}

def main():
    from engine import connect
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["publish","edge","withdraw"])
    p.add_argument("claim")
    p.add_argument("value",nargs="?")
    p.add_argument("--confirm-screened",action="store_true",required=True)
    a=p.parse_args()
    if a.action!="withdraw" and not a.value:p.error("value required")
    with connect() as c:
        graph.schema(c)
        public.schema(c)
        c.commit()
        c.execute("BEGIN IMMEDIATE")
        result=execute(c,a.action,a.claim,a.value)
    print(json.dumps(result))

if __name__=="__main__":
    main()
