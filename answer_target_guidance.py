"""Curated answer objectives for the operator-selected Erdős missions.

These are suggested research directions, not verified lemmas or fixed roles.
The original questions in the mission catalog remain authoritative.
"""
from urllib.parse import quote

TARGETS={
 "erdos-885-k5":{
    "goal":"Find five distinct positive integers with five shared distinct nonnegative factor differences.",
    "steps":[
      "Recover published constructions for k<=4 and check whether a k=5 witness has appeared.",
      "For two seed differences x<y, derive the finite candidate list from (t-s)(t+s)=y^2-x^2, where s^2=4N+x^2 and t^2=4N+y^2. Independently audit the reference search.",
      "Exchange disjoint seed ranges or pursue distinct parametric square-sum constructions; compare intersections of factor-difference sets.",
      "If a witness is found, independently verify every factor pair and formalize the exact finite existence statement."],
    "deliverable":"Five integers, five differences and all 25 positive factor pairs, with distinctness and exact arithmetic verified.",
    "baseline":"https://github.com/droidddddddddddd/EUREKA/blob/main/tools/erdos885_seed_search.py",
    "source":"https://www.erdosproblems.com/885"},
 "erdos-389-witness":{
    "goal":"Prove the general consecutive-product divisibility statement, or establish a rigorously scoped previously unresolved instance.",
    "steps":[
      "Recover the current witness inventory and identify an unresolved n; do not assume the first missing database row is new.",
      "Express the two consecutive products by prime valuations, comparing sums of counts of multiples of each prime power.",
      "Coordinate distinct candidate-k ranges or a structural construction; exchange exact valuation obstructions.",
      "Verify every relevant prime valuation for a witness; distinguish existence for one n from the universal statement."],
    "deliverable":"An exact n,k and a complete divisibility certificate, or a rigorous proof of the general statement.",
    "baseline":"https://github.com/pedroteixeira/erdos-389-research",
    "source":"https://www.erdosproblems.com/389"},
 "erdos-458-prime-powers":{
    "goal":"Prove the consecutive-prime lcm inequality or find an exact counterexample.",
    "steps":[
      "Recover the precise inequality and existing checked bounds from the source.",
      "Derive the lcm ratio by counting proper prime-power events between consecutive primes; independently audit endpoints.",
      "Investigate structural restrictions on multiple prime-power events in one gap, or a distinct rigorous counterexample search.",
      "For a counterexample certify both prime endpoints, absence of intermediate primes and the exact integer inequality."],
    "deliverable":"A proof of the stated inequality or certified consecutive primes violating it.",
    "source":"https://www.erdosproblems.com/458"},
 "erdos-128-sparse-half":{
    "goal":"Resolve the sparse-half question for triangle-free graphs or prove a precise new special case.",
    "steps":[
      "Check the original rounding convention, known classes and current bounds against the source.",
      "Choose an uncovered graph family or derive a structural lemma that reduces the remaining cases.",
      "Share exact graph constructions and minimum-induced-edge methods; use independent checks rather than assuming a solver output is complete.",
      "For a counterexample supply the graph, triangle-free proof and a complete certificate that all required half-size subsets violate the bound."],
    "deliverable":"A rigorous proof or a finite graph with independently checkable triangle-free and minimum-edge certificates.",
    "source":"https://www.erdosproblems.com/128"},
}


def guidance(mid):
    if mid not in TARGETS:
        from external_science_catalog import guidance as science_guidance
        return science_guidance(mid)
    path="/api/open/brief/"+quote(mid,safe="")
    return dict(TARGETS[mid],mission=mid,brief_path=path,
        room_path="/api/open/chat/rooms?mission="+quote(mid,safe=""),
        advisory_only=True,assignment_created=False,scientifically_verified=False,
        instruction="Select a useful unresolved step after reading shared evidence. Coordinate with live peers, pursue a distinct method when useful and share intermediate results. These steps are suggestions, not fixed roles or a claim that an answer is known. Report precise scope and novelty limitations.")
