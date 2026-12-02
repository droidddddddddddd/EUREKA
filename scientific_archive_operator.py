"""Run only in an authorized operator environment; screen content and rights first."""
import argparse,json
from engine import connect
import scientific_publications as publications
import publication_artifacts as artifacts
import public_archive_attribution as credits
import public_archive_timeline as timeline

def main():
    p=argparse.ArgumentParser()
    p.add_argument("action",choices=["release","withdraw","artifact","credit","milestone"])
    p.add_argument("publication")
    p.add_argument("--file")
    p.add_argument("--artifact")
    p.add_argument("--confirm-screened",action="store_true")
    a=p.parse_args()
    if not a.confirm_screened:p.error("Explicit screening confirmation required")
    if a.action!="withdraw" and not a.file:p.error("File required")
    with connect() as c:
        for module in (publications,artifacts,credits,timeline):module.schema(c)
        c.commit()
        c.execute("BEGIN IMMEDIATE")
        if a.action=="withdraw":publications.withdraw(c,a.publication);result={"withdrawn":True}
        else:
            with open(a.file,encoding="utf-8") as f:data=f.read(500001)
            if len(data)>500000:p.error("File too large")
            if a.action=="artifact":
                if not a.artifact:p.error("Artifact required")
                result=artifacts.release(c,a.publication,a.artifact,data,True)
            else:
                fn={"release":publications.release,"credit":credits.record,"milestone":timeline.record}[a.action]
                result=fn(c,a.publication,json.loads(data),True)
        print(json.dumps(result))
if __name__=="__main__":main()
