# Credevia Engineering Standard Operating Procedure

## 1. Mission and scope

Credevia is a narrowly scoped document-resolution system. All engineering decisions must preserve its core product experience, security guarantees, performance objectives, and brand identity.

Agents must prioritize correctness, simplicity, maintainability, resource efficiency, privacy, and measurable outcomes over feature expansion or unnecessary architectural complexity.

Do not introduce functionality outside the approved product scope without explicit owner authorization.

## 2. Sources of truth

The following documents are normative:

- `agentdocs/PRD.md`
- Applicable v4 specifications.
- v4.1 `docs/specs/AUTH_SESSION_SECURITY.md`
- `agentdocs/specs/DEPLOYMENT_SECURITY.md` for deployment and release security.
- Approved master release gates.

Before making changes:

1. Read the relevant product specification.
2. Read the associated research entry and source evidence.
3. Review known bugs, previous code reviews, and unresolved findings in `patchmonkey/`.
4. Review recent changelogs, architectural decisions, and development state.
5. Identify dependencies, affected components, security implications, and acceptance criteria.

Where specifications conflict, follow an explicitly documented superseding decision. Do not silently resolve material specification conflicts through assumptions.

Archived documentation is historical reference only. Do not reintroduce obsolete settings, requirements, or architectural decisions.

## 3. Non-negotiable product boundaries

The following requirements govern the approved implementation scope.

- Permit limited test-user password authentication with independently isolated, revocable sessions.
- Implement first-party device fingerprinting, pseudonymous device identifiers, and hashed network identifiers exclusively for security, session anomaly detection, rate limiting, and abuse prevention.
- Prohibit cross-site tracking, advertising identifiers, behavioral profiling, and unnecessary collection of device characteristics.
- Permit approved, privacy-preserving PostHog and Sentry integrations.
- Prohibit personal document uploads and individual account registration until separately authorized.
- Prohibit monetization, subscriptions, and paid upgrades.
- Permit authenticated, scoped, and budget-controlled MCP functionality.
- Prohibit arbitrary model endpoints and user-controlled inference URLs.
- Prohibit unsafe HTML rendering and unapproved executable content.
- Prohibit unsupported product, performance, security, and compliance claims.
- Permit deployment and external API consumption within explicitly approved infrastructure, release gates, and financial budgets.

Fail closed wherever authorization, privacy, financial limits, or data integrity cannot be established. Security signals must never independently establish resource ownership or replace authenticated sessions.

## 4. Engineering architecture

Implement functionality as small, independently reviewable vertical slices, each accompanied by appropriate tests and documentation.

### Architectural responsibilities

- **Domain:** Pure, strongly typed business logic with explicit invariants and minimal infrastructure dependencies.
- **API:** Thin transport layer responsible for request validation, serialization, and protocol-level concerns.
- **Service:** Owns business orchestration, transactions, authorization, resource budgets, and application invariants.
- **Adapters:** Own external I/O, infrastructure integration, persistence, and provider-specific behavior.

### Infrastructure invariants

- PostgreSQL is the authoritative source of persistent application state and authorization decisions.
- Valkey and Kafka must never independently authorize persistent writes.
- Backblaze B2 object references must resolve to immutable object versions.
- Background jobs, retries, and asynchronous operations must preserve authorization, idempotency, and transaction integrity.
- Concurrent operations must be evaluated for race conditions, deadlocks, inconsistent state, and duplicate execution.
- OpenAPI contracts and generated or maintained clients must remain synchronized and checked for drift.

Do not introduce unnecessary dependencies, abstractions, infrastructure services, or generated boilerplate.

## 5. Continuous engineering state

Every agent is responsible for leaving the repository in a state that another agent or human can understand, reproduce, and continue without relying on conversation history.

Maintain current records of:

- Development progress and implementation decisions.
- Completed, pending, and blocked work.
- Project-level changelogs.
- Test execution results and regression snapshots.
- Raw and aggregated engineering analytics.
- Benchmark methodology and performance measurements.
- Security findings and privacy assessments.
- Migration history and source evidence identifiers.
- Known limitations and unresolved technical debt.
- Next recommended actions.

Update these records throughout development, particularly at meaningful implementation checkpoints and before handing work to another agent.

Documentation is part of the implementation, not an optional post-development task.

## 6. Repository documentation standards

Maintain the following separation of responsibilities:

| Location | Responsibility |
|---|---|
| `agentdocs/` | Agent-facing specifications, research, development reports, engineering analytics, test snapshots, and implementation state. |
| `docs/` | Repository-level documentation, architectural decisions, integration guides, migration documentation, and repository changelogs. |
| `patchmonkey/` | Code review findings, known bugs, regression risks, outstanding patches, and remediation history. |
| `.skills/` | Portable, reusable agent skills and standardized engineering workflows. |
| `AGENTS.md` | Canonical repository-wide engineering instructions. |
| `CLAUDE.md` | Claude-specific instructions and compatibility guidance consistent with `AGENTS.md`. |

### Documentation requirements

- Maintain one authoritative source for each requirement.
- Cross-reference existing documentation instead of duplicating large sections.
- Record dates, relevant commit identifiers, implementation status, and supporting evidence.
- Clearly distinguish verified facts, assumptions, proposals, and unresolved questions.
- Mark superseded documentation explicitly.
- Never fabricate historical records, benchmark results, or test outcomes.

Raw engineering artifacts must be sanitized before persistence. Do not commit sensitive data or unnecessarily large generated artifacts.

### PatchMonkey protocol

Before beginning development, consult `patchmonkey/` for existing findings relevant to the affected components.

Every material finding should record:

- Unique finding identifier.
- Severity and status.
- Affected component and source location.
- Reproduction procedure.
- Root cause, if established.
- Proposed or implemented remediation.
- Regression test reference.
- Relevant commit or pull request.
- Verification evidence.

Resolved findings must retain their history rather than being silently deleted.

## 7. Cross-agent state and skill standardization

Reusable agent capabilities must be maintained in `.skills/`.

Each skill must contain a `SKILL.md` entry point and may include supporting scripts, references, templates, fixtures, and validation utilities.

Suggested structure:

```text
.skills/
  <skill-name>/
    SKILL.md
    scripts/
    references/
    templates/
    tests/
```

Skills must be:

- Agent-agnostic wherever practical.
- Reproducible across supported environments.
- Version-controlled and reviewable.
- Explicit about prerequisites, inputs, outputs, limitations, and side effects.
- Free of credentials, identifying information, and environment-specific secrets.
- Compatible with a repository-managed linking utility for supported coding agents.

Where supported, use repository-managed symlinks or compatible adapters to expose skills to Codex, Claude Code, Devin, and other coding agents.

The linking utility must be idempotent and must not silently overwrite existing user or agent configuration.

Do not create duplicate copies of canonical skills merely to accommodate different coding agents.

## 8. Development lifecycle

Every implementation must follow this lifecycle:

### Phase 1 — Context acquisition

Read the applicable specifications, research, changelogs, previous reviews, and known bugs.

Establish:

- Scope and expected behavior.
- Acceptance criteria.
- Security and privacy boundaries.
- Performance requirements.
- Dependencies and affected interfaces.
- Expected failure modes.
- Testing and rollback strategy.

### Phase 2 — Implementation

Implement the smallest complete vertical slice that satisfies the approved requirements.

- Preserve architectural boundaries.
- Maintain backward compatibility where required.
- Keep commits small, coherent, and reviewable.
- Add appropriate tests alongside implementation.
- Avoid unrelated refactoring.
- Cite reused source code, research, and applicable licenses.

### Phase 3 — Continuous validation

Run relevant checks throughout development rather than deferring validation until completion.

Record actual results and update implementation state, known findings, and documentation.

### Phase 4 — Quality assurance

Perform the complete applicable QA process described in Section 9.

Resolve blocking findings and verify fixes through regression tests.

### Phase 5 — Pre-PR synchronization

Immediately before raising a pull request:

- Update `AGENTS.md` and `CLAUDE.md` where implementation changes affect repository-wide instructions.
- Synchronize specifications, changelogs, migration notes, research references, and privacy inventories.
- Update the status of relevant `patchmonkey/` findings.
- Consolidate test evidence and performance measurements.
- Perform a clean-environment validation run.
- Prepare the pull request with complete supporting evidence.

Routine development state belongs in `agentdocs/`, not in repeated incidental modifications to `AGENTS.md` or `CLAUDE.md`.

### Phase 6 — Independent review

After creating the pull request, conduct a second review using a fresh Docker environment and an independent reviewer or review pass.

The review must examine the proposed changes, not merely repeat the implementation agent's conclusions.

Repeat relevant tests, verify reproducibility, identify regressions, and record findings.

Do not merge changes with unresolved blocking findings.

## 9. Quality assurance and testing

Every application component, utility, service, or business-logic modification must undergo rigorous testing proportional to its risk and impact.

White-box testing is mandatory for critical application logic.

### Required testing categories

| Test category | Objective |
|---|---|
| Unit | Validate isolated logic, invariants, and edge cases. |
| Integration | Verify interactions between components and infrastructure. |
| Functional | Confirm specified behavior and acceptance criteria. |
| Regression | Prevent reintroduction of previously resolved defects. |
| End-to-end | Validate critical user journeys through the application. |
| Contract | Prevent OpenAPI, client, and integration contract drift. |
| Authorization | Verify session isolation, access control, and permission boundaries. |
| Concurrency | Detect races, deadlocks, duplicate execution, and transaction conflicts. |
| Security | Validate input handling, resource abuse prevention, and security boundaries. |
| Privacy | Detect unintended collection, exposure, logging, or persistence of sensitive data. |
| Accessibility | Validate applicable UI accessibility requirements. |
| Performance | Measure latency, throughput, memory, CPU, and resource consumption. |
| Simulation | Validate system behavior under realistic, constrained, and adverse operating conditions. |

### Mandatory validation

Run all applicable:

- Linting and formatting checks.
- Static type checking.
- Unit and integration test suites.
- SQL authorization and race-condition tests.
- Relevant Playwright and accessibility tests.
- Privacy canary tests.
- API and client contract validation.
- Resource-constrained performance and simulation tests.

Any excluded or skipped test must be explicitly documented with its justification and associated risk.

## 10. Performance and resource efficiency

Credevia must be designed for resource-constrained environments without compromising correctness, security, or privacy.

### Target operating envelope in docker sandbox with internet access enabled to communicate with PSQL DB and Valkey, and Kafka if implemented. To target standard user behavior based on use cases and hence verify optimization requirements(P2, P1 is robust solution that works and doesn't easily break is actually prod worthy.).

| Metric | Target |
|---|---|
| CPU allocation | 1 vCPU |
| RAM allocation | 500 MB |
| Concurrent users | At least 1,000 |
| Local application latency | P99 ≤ 13 ms under the defined normal operating workload |
| External network latency | Independently measured and reported |
| Resource efficiency | Measured and evaluated against established baselines |

These are engineering acceptance targets, not claims of achieved capacity.

### Benchmarking protocol

Performance testing must:

- Enforce CPU and memory limits rather than merely observe unrestricted execution.
- Use representative user journeys and request distributions.
- Distinguish concurrent users, concurrent in-flight requests, and requests per second.
- Include warm-up, steady-state, burst, and sustained-load scenarios.
- Exercise database operations, authorization, caching, and relevant application logic.
- Include realistic data volumes and session behavior.
- Run the load generator outside the constrained application container.
- Report infrastructure dependencies and their separate resource consumption.
- Identify external provider and network latency independently.
- Preserve production-equivalent authorization and security checks.

Do not disable essential application functionality to achieve benchmark targets.

### Required performance measurements

Record:

- P50, P95, P99, and maximum observed latency.
- Throughput and request completion rates.
- Error rates, timeouts, and rejected requests.
- CPU utilization and throttling.
- Baseline, average, and peak memory consumption.
- Memory growth and potential leaks.
- Database query latency and connection utilization.
- Queue depth and processing latency, where applicable.
- Cache effectiveness, where applicable.
- Estimated and measured operational costs, clearly distinguished.
- Load characteristics, configuration, dataset size, test duration, and commit identifier.

Evaluate P99 against each defined normal-workload benchmark run rather than averaging away poor results.

If a performance target cannot be met, document the bottleneck, supporting measurements, and proposed remediation. Do not silently relax the target or misrepresent benchmark results.

Performance exceptions require explicit owner approval.

## 11. Clean-environment verification

All release-relevant changes must be reproducible in a clean Docker environment.

The verification environment must:

- Be built from the exact candidate commit.
- Avoid reliance on local application state or developer-machine configuration.
- Install dependencies from approved manifests and lockfiles.
- Use synthetic fixtures and non-sensitive environment placeholders.
- Apply database migrations against an isolated database.
- Validate application startup and dependency readiness.
- Execute the applicable test and regression suites.
- Enforce resource limits during performance validation.
- Record environment configuration and actual execution results.

Use isolated or mocked external services unless real integration testing is explicitly authorized.

A successful local development run is not a substitute for clean-environment QA.

## 12. Security, privacy, and operational safety

Never place the following in Git, prompts, documentation, examples, issue descriptions, test artifacts, or logs:

- Real `.env` files.
- Passwords, tokens, API keys, or credentials.
- Personal or student documents.
- Production database dumps.
- Identifying telemetry.
- Sensitive session identifiers.
- Private user information.

Use synthetic fixtures, sanitized data, and environment-variable placeholders.

Enforce the principle of least privilege across application components and infrastructure integrations.

Security and authorization decisions must remain effective under concurrency, retries, failures, and partial infrastructure outages.

Do not deploy, provision paid services, consume external credits, or enable optional integrations without explicit authorization.

Maintain an up-to-date privacy inventory covering data collection, processing, transmission, storage, access, and retention.

Security controls must not rely on repository secrecy.

## 13. Pull request requirements

A pull request may be raised only after all applicable pre-PR QA gates pass.

Every pull request must include:

- Purpose and implementation scope.
- Relevant specification and research references.
- Architectural and security implications.
- Changes to public or internal contracts.
- Migration and rollback considerations.
- Actual test results, including skipped or failed checks.
- Performance measurements and test conditions.
- Privacy and cost implications.
- Known limitations and unresolved non-blocking findings.
- Relevant `patchmonkey/` references.
- Documentation updates.
- Any decisions made without explicit owner guidance.

Do not report unexecuted tests as successful.

Do not conceal failures, suppress meaningful warnings, or weaken tests to obtain a passing result.

Blocking failures must be resolved or explicitly waived by the owner before proceeding.

## 14. Release gates

Before deployment or public release:

1. Follow `agentdocs/specs/DEPLOYMENT_SECURITY.md`.
2. Verify all applicable master release gates.
3. Complete security, privacy, authorization, and performance reviews.
4. Verify database migration and rollback procedures.
5. Confirm operational budgets and infrastructure authorization.
6. Resolve blocking review findings.
7. Obtain required owner approval.

Do not publish draft policy placeholders, unsupported compliance statements, or claims of GDPR/CCPA certification.

Passing development QA does not independently authorize deployment or public release.

## 15. Engineering accountability

Agents must maintain a verifiable distinction between:

- Implemented and proposed functionality.
- Executed and unexecuted tests.
- Measured and estimated performance.
- Verified findings and hypotheses.
- Approved and unapproved decisions.

If requirements are ambiguous, dependencies are unavailable, or constraints cannot be satisfied, document the limitation and escalate material decisions rather than silently changing requirements.

Every engineering cycle must leave the repository more understandable, reproducible, maintainable, and reliable than it was before.

**Implementation is not complete until correctness, security, documentation, reproducibility, and applicable quality gates have been verified.**
