"""Locked resolution policy and deterministic resolution judge.

The judge produces an explainable rubric. The policy is the authority: a
high judge score cannot bypass a review threshold or a rejection gate.
"""

from __future__ import annotations

from typing import Any

REJECT_CONFIDENCE = 0.50
REJECT_TRUST = 0.45
REPLACE_TRUST_DELTA = 0.15
REPLACE_CONFIDENCE_DELTA = 0.10
REVIEW_DELTA = 0.10


def provenance_report(candidate: dict[str, Any]) -> dict[str, Any]:
    provenance = candidate.get("provenance", {})
    source = provenance.get("source")
    author = provenance.get("author")
    method = provenance.get("collection_method")
    trust = float(provenance.get("source_trust", 0.0))
    present = {
        "source": bool(source),
        "author": bool(author),
        "collection_method": bool(method),
        "source_trust": trust > 0,
    }
    coverage = sum(1 for value in present.values() if value) / len(present)
    confidence = float(candidate.get("confidence", 0.0))
    reject = confidence < REJECT_CONFIDENCE or trust < REJECT_TRUST
    flags = []
    if not author:
        flags.append("missing_author")
    if trust < REJECT_TRUST:
        flags.append("low_source_trust")
    if confidence < REJECT_CONFIDENCE:
        flags.append("low_confidence")
    return {
        "coverage": round(coverage, 2),
        "present": present,
        "trust_score": round(trust, 2),
        "confidence": round(confidence, 2),
        "flags": flags,
        "reject_recommended": reject,
        "recommendation": "reject" if reject else "accept_for_resolution",
    }


def judge_report(
    candidate: dict[str, Any],
    conflict_report: dict[str, Any],
    temporal_report: dict[str, Any],
    provenance: dict[str, Any],
) -> dict[str, Any]:
    assertion = candidate.get("assertion", {})
    values = [assertion.get("entity"), assertion.get("attribute"), assertion.get("value")]
    factual = 0.98 if all(values) else 0.45
    temporal_summary = temporal_report.get("summary")
    temporal = {
        "temporal_successor": 1.0,
        "disjoint": 0.98,
        "no_conflict": 0.96,
        "simultaneous": 0.68,
        "future": 0.80,
    }.get(temporal_summary, 0.75)
    provenance_quality = min(1.0, (provenance["trust_score"] + provenance["coverage"]) / 2)
    scope = candidate.get("scope", {})
    scope_quality = 0.98
    if not scope.get("project"):
        scope_quality -= 0.25
    if not scope.get("environment"):
        scope_quality -= 0.15
    calibration = 0.95 if 0.5 <= float(candidate.get("confidence", 0)) <= 0.99 else 0.62
    scores = {
        "factual_grounding": round(factual, 2),
        "temporal_consistency": round(temporal, 2),
        "provenance_quality": round(provenance_quality, 2),
        "scope_consistency": round(scope_quality, 2),
        "confidence_calibration": round(calibration, 2),
    }
    weights = {
        "factual_grounding": 0.25,
        "temporal_consistency": 0.25,
        "provenance_quality": 0.20,
        "scope_consistency": 0.15,
        "confidence_calibration": 0.15,
    }
    overall = round(sum(scores[key] * weights[key] for key in scores), 3)

    if provenance.get("reject_recommended"):
        recommendation = "REJECT"
    elif temporal_summary == "temporal_successor":
        recommendation = "REPLACE"
    elif temporal_summary == "disjoint":
        recommendation = "COEXIST"
    elif conflict_report.get("has_conflict"):
        recommendation = "REVIEW"
    else:
        recommendation = "CREATE"
    return {
        "scores": scores,
        "weights": weights,
        "overall": overall,
        "recommended_action": recommendation,
        "confidence": round(min(0.99, max(0.55, overall)), 2),
        "explanation": (
            f"Deterministic rubric: {temporal_report.get('summary')} temporal relation, "
            f"{provenance['trust_score']:.2f} source trust, {provenance['coverage']:.0%} provenance coverage."
        ),
    }


def _advantage(candidate: dict[str, Any], existing: dict[str, Any]) -> tuple[float, float]:
    candidate_trust = float(candidate.get("provenance", {}).get("source_trust", 0))
    existing_trust = float(existing.get("provenance", {}).get("source_trust", 0))
    return (
        candidate_trust - existing_trust,
        float(candidate.get("confidence", 0)) - float(existing.get("confidence", 0)),
    )


def decide_policy(
    candidate: dict[str, Any],
    conflict_report: dict[str, Any],
    temporal_report: dict[str, Any],
    provenance: dict[str, Any],
    judge: dict[str, Any],
) -> dict[str, Any]:
    conflicts = conflict_report.get("conflicts", [])
    duplicates = conflict_report.get("duplicates", [])
    target_ids = [item["id"] for item in conflicts]

    if duplicates and not conflicts:
        return {
            "decision": "MERGE",
            "reason": "The candidate repeats an existing assertion in an overlapping scope and time window.",
            "target_ids": [duplicates[0]["id"]],
            "new_status": "merged",
            "old_status": None,
            "judge_score": judge["overall"],
        }

    if provenance.get("reject_recommended"):
        return {
            "decision": "REJECT",
            "reason": (
                "The candidate is below the locked confidence or source-trust threshold "
                "and cannot become active memory."
            ),
            "target_ids": target_ids,
            "new_status": "rejected",
            "old_status": None,
            "judge_score": judge["overall"],
        }

    if not conflicts:
        status = temporal_report.get("candidate_status", "active")
        return {
            "decision": "CREATE",
            "reason": "No same-scope conflicting assertion was found.",
            "target_ids": [],
            "new_status": status,
            "old_status": None,
            "judge_score": judge["overall"],
        }

    if temporal_report.get("summary") == "temporal_successor":
        return {
            "decision": "REPLACE",
            "reason": (
                "The candidate is a temporally later, authoritative successor. "
                "The old fact becomes historically valid; the candidate becomes current."
            ),
            "target_ids": target_ids,
            "new_status": "active",
            "old_status": "historical",
            "infer_valid_until": True,
            "judge_score": judge["overall"],
        }

    if temporal_report.get("summary") == "disjoint":
        return {
            "decision": "COEXIST",
            "reason": (
                "The facts occupy different context scopes. They remain independently valid "
                "rather than overwriting each other."
            ),
            "target_ids": target_ids,
            "new_status": "active",
            "old_status": None,
            "judge_score": judge["overall"],
        }

    if temporal_report.get("summary") == "future":
        return {
            "decision": "COEXIST",
            "reason": "The candidate is future-dated and does not invalidate the current fact.",
            "target_ids": target_ids,
            "new_status": "future",
            "old_status": None,
            "judge_score": judge["overall"],
        }

    # A precision refinement is a MODIFY when the candidate value extends the
    # existing value with a more specific suffix, e.g. 3.12 -> 3.12.4.
    for existing in conflicts:
        old_value = str(existing.get("value", ""))
        new_value = str(candidate.get("value", ""))
        if old_value and new_value.startswith(old_value + "."):
            return {
                "decision": "MODIFY",
                "reason": (
                    "The candidate refines the existing assertion with a more precise value. "
                    "The existing fact is preserved as history; the refined value becomes current."
                ),
                "target_ids": [existing["id"]],
                "new_status": "active",
                "old_status": "historical",
                "infer_valid_until": True,
                "judge_score": judge["overall"],
            }

    trust_delta, confidence_delta = min(
        (_advantage(candidate, item) for item in conflicts),
        key=lambda pair: (pair[0], pair[1]),
    )
    if trust_delta >= REPLACE_TRUST_DELTA and confidence_delta >= REPLACE_CONFIDENCE_DELTA:
        return {
            "decision": "REPLACE",
            "reason": (
                "The candidate has a decisive provenance and confidence advantage over the "
                "existing current fact."
            ),
            "target_ids": target_ids,
            "new_status": "active",
            "old_status": "superseded",
            "infer_valid_until": True,
            "judge_score": judge["overall"],
        }

    return {
        "decision": "REVIEW",
        "reason": (
            "Both facts are current, their scopes overlap, and neither has a decisive "
            "trust or confidence advantage. Human approval is required."
        ),
        "target_ids": target_ids,
        "new_status": "needs_review",
        "old_status": "needs_review",
        "judge_score": judge["overall"],
    }
