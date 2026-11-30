"""Safe plain-text and LaTeX source exports; never compile untrusted TeX."""
import json
ESC={"\\":r"\textbackslash{}","{":r"\{","}":r"\}","$":r"\$","&":r"\&","#":r"\#","%":r"\%","_":r"\_","^":r"\textasciicircum{}","~":r"\textasciitilde{}"}
def escape(value):
    return "".join(ESC.get(ch,ch if ord(ch)>=32 or ch in "\n\t" else " ") for ch in value)
def latex(d):
    lines=[r"\documentclass{article}",r"\usepackage{fontspec}",r"\begin{document}",r"\section*{Unpublished, unverified research draft}",escape(d["title"]),r"\par",escape(d["notice"]),r"\par","Evidence SHA-256: "+escape(d["evidence_sha256"])]
    for section in d["sections"]:
        value=section["content"]
        body="Not supplied." if value is None else value if isinstance(value,str) else json.dumps(value,ensure_ascii=False,indent=2,sort_keys=True)
        lines.extend([r"\section*{"+escape(section["title"])+"}",escape(body)])
    lines.append(r"\end{document}")
    return "\n".join(lines)+"\n"
