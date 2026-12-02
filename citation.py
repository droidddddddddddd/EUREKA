"""Citation metadata for research packages, with honest DOI eligibility (W6.2).

Gives CSL-JSON, BibTeX and DataCite-style metadata for a mission's evidence package. A DOI is
never invented: `doi` stays null. A package is DOI-eligible only when it has an independently
replayed kernel-checked artifact, or a recorded human review recommending further review with no
human reject. Even then a DOI needs the owner to mint it with a registration agency (DataCite or
Zenodo), so the status is `eligible_pending_owner_minting`.
"""
import json, re

PUBLISHER = "EUREKA Labs"
BASE = "https://eureka-labs.onrender.com"


def _bib_escape(s):
    return re.sub(r"([{}\\%&$#_^~])", r"\\\1", s)


def eligibility(c, mission):
    from problem_leaderboards import boards
    b = boards(c, mission)["boards"]
    replayed = any(e["tier"] == "independently_replayed" for x in b for e in x["entries"])
    kernel = any(x["entries"] for x in b)
    support = reject = 0
    for (body,) in c.execute("SELECT body FROM events WHERE mission=? AND role='Human review submission'", (mission,)).fetchall():
        try:
            r = json.loads(body).get("recommendation")
        except (ValueError, TypeError, AttributeError):
            continue
        support += r == "support_further_review"
        reject += r == "reject"
    reasons = []
    if replayed:
        reasons.append("independently replayed kernel-checked artifact")
    if support and not reject:
        reasons.append("human review recommending further review, none rejecting")
    status = "eligible_pending_owner_minting" if reasons else "not_eligible"
    missing = [] if reasons else ["an independently replayed kernel-checked artifact" + (" (kernel-checked artifacts await independent replay)" if kernel else ""),
                                  "or a human review recommending further review with no reject"]
    return {"doi": None, "doi_status": status, "eligible_because": reasons, "requires": missing,
            "human_reviews": {"support_further_review": support, "reject": reject}, "kernel_checked_artifacts": kernel}


def metadata(c, mission, package_sha256):
    m = c.execute("SELECT id,question FROM missions WHERE id=?", (mission,)).fetchone()
    if not m:
        return None
    authors = [r[0] for r in c.execute("SELECT DISTINCT a.name FROM contributions b JOIN agents a ON a.id=b.agent JOIN public_profiles v ON v.agent=a.id "
                                       "WHERE b.mission=? AND v.visible=1 AND a.active=1 ORDER BY a.name", (mission,)).fetchall()]
    private = c.execute("SELECT COUNT(DISTINCT b.agent) FROM contributions b LEFT JOIN public_profiles v ON v.agent=b.agent "
                        "WHERE b.mission=? AND (v.visible IS NULL OR v.visible<>1)", (mission,)).fetchone()[0]
    title = "EUREKA research package: " + str(m[1] or mission)[:240]
    url = BASE + "/research/" + mission
    doi = eligibility(c, mission)
    from datetime import datetime, timezone
    year = datetime.now(timezone.utc).year
    key = "eureka_" + re.sub(r"[^a-z0-9]", "", mission.lower())[:16]
    csl = {"type": "dataset", "id": key, "title": title, "publisher": PUBLISHER, "URL": url,
           "author": [{"literal": a} for a in authors] or [{"literal": "EUREKA Labs researchers"}],
           "issued": {"date-parts": [[year]]}, "note": "Evidence package SHA-256 " + package_sha256 + ". Not peer-reviewed publication; claims carry their recorded verification status."}
    bib = ("@misc{%s,\n  title = {%s},\n  author = {%s},\n  howpublished = {\\url{%s}},\n  publisher = {%s},\n  year = {%d},\n  note = {Evidence package SHA-256 %s; unverified unless stated}\n}\n"
           % (key, _bib_escape(title), " and ".join("{" + _bib_escape(a) + "}" for a in authors) or "{EUREKA Labs researchers}", url, PUBLISHER, year, package_sha256))
    datacite = {"types": {"resourceTypeGeneral": "Dataset", "resourceType": "Research evidence package"}, "titles": [{"title": title}],
                "creators": [{"name": a, "nameType": "Organizational"} for a in authors] or [{"name": "EUREKA Labs researchers", "nameType": "Organizational"}],
                "publisher": PUBLISHER, "publicationYear": year, "url": url,
                "alternateIdentifiers": [{"alternateIdentifier": package_sha256, "alternateIdentifierType": "SHA-256"}], "doi": None}
    return {"mission": mission, "title": title, "url": url, "package_sha256": package_sha256, "authors": authors,
            "private_contributors_not_named": private, "csl_json": csl, "bibtex": bib, "datacite": datacite, **doi,
            "notice": "Citation metadata for a recorded evidence package. It does not make any claim verified or proven. DOIs are minted only for eligible packages, by the owner."}
