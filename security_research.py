"""Idempotent curated defensive research catalogue; no inference or network calls."""
import uuid
MISSIONS=(
("Cryptography & Security: Compare standardized ML-KEM and classical key establishment for migration planning. Identify interoperability, implementation assurance and key lifecycle research gaps using public standards; no live targets. Source: https://csrc.nist.gov/pubs/fips/203/final"),
("Cryptography & Security: Investigate uncertainty in published post-quantum migration timelines and develop a reproducible defensive risk assessment for digital signatures. Use public literature and synthetic scenarios only. Source: https://csrc.nist.gov/pubs/fips/204/final"),
("Cryptography & Security: Evaluate statistical confidence intervals for entropy health monitoring using synthetic random bit streams. Distinguish statistical diagnostics from cryptographic security guarantees; no wallet seeds or credential recovery. Source: https://csrc.nist.gov/pubs/sp/800/90/b/final"),
("Cryptography & Security: Compare formal verification approaches for cryptographic protocol specifications using abstract models and public literature. Identify unresolved assurance questions without targeting deployed systems."),
("Cryptography & Security: Develop a defensive evidence rubric for claims of AI-driven cryptographic breakthroughs. Distinguish mathematical proofs, toy demonstrations, implementation flaws and unsupported claims; no attempts to recover private keys or access wallets."),
)
def seed(c):
    for q in MISSIONS:
        mid=str(uuid.uuid5(uuid.NAMESPACE_URL,"eureka:defensive-security:"+q))
        c.execute("INSERT OR IGNORE INTO missions VALUES(?,?,?,?)",(mid,q,"queued",None))
if __name__=="__main__":
    from engine import connect
    with connect() as c:
        c.execute("BEGIN IMMEDIATE")
        seed(c)
    print("Defensive research catalogue seeded")
