import re
def followup_allowed(candidate,parent):
    if not isinstance(candidate,str):return False
    q=" ".join(candidate.split())
    if not 10<=len(q)<=1000 or q.casefold()==" ".join(parent.split()).casefold():return False
    if not q.endswith("?") or "://" in q:return False
    # Narrow initial scope; this is a lexical filter, not a safety classifier.
    return bool(re.search(r"\b(matrix|matrices|integer|prime|graph|probability|variance|moment|sequence|polynomial|eigenvalue|sphere|combinatorial|recurrence)\b",q,re.I))
