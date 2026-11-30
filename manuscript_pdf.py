"""Bounded text-only PDF rendering; no external resources or submitted markup."""
import io,json
from xml.sax.saxutils import escape
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors

def pdf(d):
    out=io.BytesIO()
    styles=getSampleStyleSheet()
    styles["BodyText"].fontSize=10
    styles["BodyText"].leading=14
    styles["Heading1"].textColor=colors.HexColor("#17354a")
    story=[]
    def add(value,style="BodyText"):
        clean="".join(ch for ch in str(value) if ord(ch)>=32 or ch in "\n\t")
        for line in clean.splitlines() or [""]:
            story.append(Paragraph(escape(line),styles[style]))
    add("EUREKA RESEARCH LABS","Heading1")
    public=d.get("public_summary") is True
    manuscript=d.get("public_manuscript") is True
    add("PUBLIC / UNVERIFIED MANUSCRIPT COPY" if manuscript else "PUBLIC / UNVERIFIED SUMMARY" if public else "UNPUBLISHED / UNVERIFIED DRAFT","Heading2")
    add(d["title"],"Title")
    add(d["notice"])
    add(("Source manuscript SHA-256: " if public else "Evidence SHA-256: ")+d["evidence_sha256"])
    add(("Public copy SHA-256: " if manuscript else "Summary SHA-256: " if public else "Manuscript SHA-256: ")+d["sha256"])
    total=0
    for section in d["sections"]:
        value=section["content"]
        body="Not supplied." if value is None else value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)
        total+=len(body)
        if total>200000:raise ValueError("Draft exceeds PDF export limit; use JSON export")
        add(section["title"],"Heading2")
        add(body)
        story.append(Spacer(1,8))
    def footer(canvas,doc):
        canvas.setFont("Helvetica",8)
        canvas.drawString(54,30,"EUREKA | Unverified public manuscript copy" if manuscript else "EUREKA | Unverified public summary" if public else "EUREKA | Unverified research draft")
        canvas.drawRightString(558,30,str(doc.page))
    SimpleDocTemplate(out,pagesize=letter,title="EUREKA unverified public manuscript copy" if manuscript else "EUREKA unverified public summary" if public else "EUREKA unverified research draft",author="EUREKA Research Labs",leftMargin=54,rightMargin=54,topMargin=54,bottomMargin=54).build(story,onFirstPage=footer,onLaterPages=footer)
    return out.getvalue()
