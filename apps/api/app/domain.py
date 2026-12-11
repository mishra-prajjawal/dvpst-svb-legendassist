"""Evidence-bound decisions with no infrastructure dependencies."""
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Stage(StrEnum):
    APPLICATION = "APPLICATION"
    FINAL_DOCUMENTS = "FINAL_DOCUMENTS"


class Status(StrEnum):
    STUDYING = "STUDYING"
    RESULTS_PENDING = "RESULTS_PENDING"
    COMPLETION_CONFIRMED = "COMPLETION_CONFIRMED"
    AWARDED = "AWARDED"
    UNKNOWN = "UNKNOWN"


class QualificationLevel(StrEnum):
    BACHELOR = "BACHELOR"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class JobInput(Model):
    schema_version: Literal[1] = 1
    source_institution_id: UUID
    destination_institution_id: UUID
    stage: Stage
    academic_status: Status
    qualification_level: QualificationLevel | None = None


class Outcome(StrEnum):
    AVAILABLE = "ROUTE_AVAILABLE"
    REQUIREMENTS = "ROUTE_WITH_REQUIREMENTS"
    WAIT = "WAIT_FOR_AWARD"
    ASK = "ASK_ADMISSIONS"


class RuleDetail(Model):
    kind: Literal["issue", "accept", "exclude", "requirement", "award_required"]
    meaning: Literal["COMPLETION", "AWARD"]
    name: str = Field(min_length=1, max_length=120)
    statuses: tuple[Status, ...] | None = None


class Evidence(Model):
    id: UUID
    sourceVersionId: UUID
    title: str
    institution: str
    url: str
    retrievedAt: datetime
    scopeLabel: str
    passage: str
    language: str = "en"


class Rule(Model):
    role: Literal["issuer", "recipient"]
    scope: str
    effective_at: datetime | None
    evidence: Evidence
    detail: RuleDetail


class Action(Model):
    kind: Literal["REQUEST_DOCUMENT", "OPEN_REQUIREMENTS", "CONTACT_ADMISSIONS"]
    url: str | None = None


class Document(Model):
    officialName: str
    meaning: str
    issuer: str


class MaterialCondition(Model):
    text: str
    evidenceIds: list[UUID]


class Step(Model):
    id: str
    title: str
    detail: str
    evidenceIds: list[UUID]


class PublicContext(Model):
    sourceName: str
    destinationName: str
    stage: Stage


class PlanContext(PublicContext):
    academicStatus: Status


class PlanContent(Model):
    schemaVersion: Literal[1] = 1
    outcome: Outcome
    document: Document | None = None
    primaryAction: Action
    materialConditions: list[MaterialCondition] = Field(default_factory=list)
    steps: list[Step] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    scopeSummary: str
    checkedAt: datetime
    engineVersion: Literal["2.0"] = "2.0"


class Plan(PlanContent):
    context: PlanContext
    clarification: Literal["BACHELOR_DEGREE"] | None = None


def valid_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        return bool(parts.scheme == "https" and parts.hostname and parts.username is None
                    and parts.password is None and "\\" not in url and not any(c.isspace() for c in url))
    except ValueError:
        return False


def eligible(rule: Rule, status: Status) -> bool | None:
    if status == Status.UNKNOWN or rule.detail.statuses is None:
        return None
    return status in rule.detail.statuses


def resolve(request: JobInput, source: str, destination: str,
            rules: list[Rule], now: datetime, *, international: bool = False) -> Plan:
    applicable_scopes = {"GENERAL"}
    if international and request.qualification_level == QualificationLevel.BACHELOR:
        applicable_scopes.add("INTERNATIONAL_BACHELOR")
    applicable = [rule for rule in rules if rule.scope in applicable_scopes
                  and (rule.effective_at is None or rule.effective_at <= now)]
    relevant = [rule for rule in applicable if now - timedelta(hours=24) <= rule.evidence.retrievedAt <= now
                and valid_url(rule.evidence.url)]
    plan = Plan(
        outcome=Outcome.ASK,
        context=PlanContext(sourceName=source, destinationName=destination,
                            stage=request.stage, academicStatus=request.academic_status),
        primaryAction=Action(kind="CONTACT_ADMISSIONS"),
        scopeSummary=("We couldn’t verify a document for application review. Ask the program what academic record "
                      "it accepts with your application."
                      if request.stage == Stage.APPLICATION else
                      "We couldn’t verify a final document. Check the conditions in your offer for proof of conferral, "
                      "who must send it, and the deadline."),
        checkedAt=now,
    )
    if international and request.qualification_level is None and request.stage == Stage.APPLICATION:
        scoped = [rule for rule in rules if rule.scope == "INTERNATIONAL_BACHELOR" and rule.role == "recipient"
                  and rule.detail.kind == "accept" and rule.detail.meaning == "COMPLETION"
                  and (rule.effective_at is None or rule.effective_at <= now)
                  and now - timedelta(hours=24) <= rule.evidence.retrievedAt <= now and valid_url(rule.evidence.url)]
        issuers = [rule for rule in relevant if rule.role == "issuer" and rule.detail.kind == "issue"
                   and rule.detail.meaning == "COMPLETION" and eligible(rule, request.academic_status) is True]
        if len(applicable) == len(relevant) and scoped and issuers and any(
            eligible(rule, request.academic_status) is True for rule in scoped
        ):
            return plan.model_copy(update={"clarification": "BACHELOR_DEGREE",
                                           "scopeSummary": "Confirm the level of your previous degree.",
                                           "evidence": [issuers[0].evidence, scoped[0].evidence]})
    if len(applicable) != len(relevant):
        return plan.model_copy(update={"evidence": [rule.evidence for rule in relevant]})
    recipients = [rule for rule in relevant if rule.role == "recipient"]
    award_rules = [rule for rule in recipients if rule.detail.kind == "award_required"]
    if award_rules and request.stage == Stage.FINAL_DOCUMENTS and request.academic_status in (
        Status.STUDYING, Status.RESULTS_PENDING, Status.COMPLETION_CONFIRMED,
    ):
        award = award_rules[0].evidence
        if any(rule.detail.kind == "accept" and rule.detail.meaning == "COMPLETION" for rule in recipients):
            return plan.model_copy(update={"evidence": [rule.evidence for rule in recipients]})
        return plan.model_copy(update={
            "outcome": Outcome.WAIT, "evidence": [award],
            "primaryAction": Action(kind="OPEN_REQUIREMENTS", url=award.url),
            "scopeSummary": "The destination requires proof that the degree has been awarded.",
        })
    for issuer in relevant:
        if issuer.role != "issuer" or issuer.detail.kind != "issue" or eligible(issuer, request.academic_status) is False:
            continue
        matching = [rule for rule in recipients if rule.detail.meaning == issuer.detail.meaning]
        accepted = [rule for rule in matching if rule.detail.kind == "accept"
                    and eligible(rule, request.academic_status) is not False]
        excluded = any(rule.detail.kind == "exclude" and rule.detail.meaning == issuer.detail.meaning
                       and eligible(rule, request.academic_status) is not False for rule in relevant)
        if not accepted or excluded:
            continue
        requirements = [rule for rule in matching if rule.detail.kind == "requirement"]
        uncertain = [rule for rule in [issuer, *accepted] if eligible(rule, request.academic_status) is None]
        conditions = [MaterialCondition(text=rule.evidence.passage, evidenceIds=[rule.evidence.id])
                      for rule in [*requirements, *uncertain]]
        return plan.model_copy(update={
            "outcome": Outcome.REQUIREMENTS if conditions else Outcome.AVAILABLE,
            "document": Document(officialName=issuer.detail.name, meaning=issuer.detail.meaning, issuer=source),
            "primaryAction": Action(kind="REQUEST_DOCUMENT", url=issuer.evidence.url),
            "materialConditions": conditions,
            "steps": [Step(id="issuer-instructions", title="Open the issuer’s instructions",
                           detail=issuer.evidence.passage, evidenceIds=[issuer.evidence.id])],
            "evidence": [rule.evidence for rule in [issuer, *accepted, *requirements]],
            "scopeSummary": "Check the requirements for this document before you submit it.",
        })
    return plan.model_copy(update={"evidence": [rule.evidence for rule in relevant]})


def with_discovered_sources(plan: Plan, sources: list[tuple[str, Evidence]]) -> Plan:
    if plan.outcome != Outcome.ASK or plan.clarification or not sources:
        return plan
    recipient = next((evidence for role, evidence in sources if role == "recipient"), None)
    scope = ("Check which published instructions apply to your program before submitting your records."
             if recipient else "These instructions cover requesting a record. The receiving institution’s requirements still need verification.")
    return plan.model_copy(update={
        "scopeSummary": scope,
        "primaryAction": Action(kind="OPEN_REQUIREMENTS", url=(recipient or sources[0][1]).url),
        "steps": [Step(id=f"discovered-{role}", title=(f"What {evidence.institution} asks you to submit" if role == "recipient"
                                                        else f"How to request records from {evidence.institution}"),
                       detail=evidence.passage, evidenceIds=[evidence.id]) for role, evidence in sources],
        "evidence": [*(evidence for _, evidence in sources), *plan.evidence],
    })
