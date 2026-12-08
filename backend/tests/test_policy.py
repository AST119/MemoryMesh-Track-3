from __future__ import annotations

from app.policy import decide_policy, judge_report, provenance_report

from conftest import sample_memory


def candidate(**overrides):
    base = sample_memory(
        "candidate",
        value="3.12",
        valid_from="2025-06-01T00:00:00Z",
        valid_until=None,
        transition=True,
        confidence=0.97,
        provenance={
            "source": "Release notes",
            "source_type": "release_note",
            "author": "Release Engineering",
            "collection_method": "release_note_parse",
            "source_uri": "internal://release",
            "retrieved_at": "2025-06-01T00:00:00Z",
            "source_trust": 0.96,
        },
    )
    base["assertion"] = {
        "entity": base["entity"],
        "attribute": base["attribute"],
        "value": base["value"],
        "polarity": "affirm",
        "transition": True,
    }
    base.update(overrides)
    return base


def conflict(existing, overlaps=True):
    return {
        "id": "conf_1",
        "has_conflict": True,
        "conflicts": [existing],
        "duplicates": [],
        "context_key": "key",
    }


def temporal(summary="temporal_successor", status="active"):
    return {
        "summary": summary,
        "candidate_status": status,
        "historical_ids": ["mem_old"],
        "relations": [],
    }


def test_temporal_successor_replaces():
    new = candidate()
    old = sample_memory("mem_old")
    report = conflict(old)
    temp = temporal()
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "REPLACE"
    assert decision["old_status"] == "historical"


def test_low_trust_rejects():
    new = candidate(
        confidence=0.42,
        provenance={
            "source": "Anonymous blog",
            "source_type": "blog",
            "author": None,
            "collection_method": "web_scrape",
            "source_uri": "https://example.invalid",
            "retrieved_at": "2025-06-01T00:00:00Z",
            "source_trust": 0.18,
        },
    )
    old = sample_memory("mem_old")
    report = conflict(old)
    temp = temporal("simultaneous")
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "REJECT"


def test_disjoint_scope_coexists():
    new = candidate()
    old = sample_memory("mem_old")
    old["scope"] = {**old["scope"], "environment": "staging"}
    report = conflict(old)
    temp = temporal("disjoint")
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "COEXIST"


def test_equal_trust_requires_review():
    new = candidate(confidence=0.9)
    old = sample_memory("mem_old", confidence=0.9)
    old["provenance"] = {**old["provenance"], "source_trust": 0.9}
    report = conflict(old)
    temp = temporal("simultaneous")
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "REVIEW"
    assert decision["new_status"] == "needs_review"


def test_duplicate_merges():
    new = candidate(value="3.10")
    old = sample_memory("mem_old", value="3.10")
    report = {
        "has_conflict": False,
        "conflicts": [],
        "duplicates": [old],
        "context_key": "key",
    }
    temp = temporal("no_conflict")
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "MERGE"


def test_precision_refinement_modifies():
    new = candidate(value="3.12.4")
    old = sample_memory("mem_old", value="3.12")
    report = conflict(old)
    temp = temporal("simultaneous")
    prov = provenance_report(new)
    judge = judge_report(new, report, temp, prov)
    decision = decide_policy(new, report, temp, prov, judge)
    assert decision["decision"] == "MODIFY"
