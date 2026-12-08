import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from app.domain import Evidence, JobInput, Rule, RuleDetail, resolve

fixture = json.load(open("/tmp/decisions.json", encoding="utf-8"))
now = datetime.now(timezone.utc)
kinds = dict(zip(fixture["evidence"], ("issue", "accept", "requirement", "award_required", "exclude")))
for case in fixture["cases"]:
    request = JobInput(source_institution_id=uuid4(), destination_institution_id=uuid4(),
                       stage=case["stage"], academic_status=case["status"])
    rules = []
    for name in case["evidence"]:
        row = fixture["evidence"][name]
        rules.append(Rule(role=row["role"], scope="GENERAL", effective_at=None,
                          detail=RuleDetail(kind=kinds[name], name="Completion letter",
                                            meaning="AWARD" if kinds[name] == "award_required" else "COMPLETION",
                                            statuses=(request.academic_status,)),
                          evidence=Evidence(id=uuid4(), sourceVersionId=uuid4(), title="Synthetic",
                                            institution=row["role"], url="https://example.invalid/doc",
                                            retrievedAt=now, scopeLabel="GENERAL", passage=row["passage"])))
    decision = resolve(request, "A", "B", rules, now)
    assert decision.outcome == case["outcome"], (case["id"], decision.outcome)
    if case["id"] == "supported-substitute":
        assert resolve(request, "A", "B", rules, now + timedelta(hours=25)).outcome == "ASK_ADMISSIONS"
print("Five decision fixtures and stale-evidence fallback passed")
