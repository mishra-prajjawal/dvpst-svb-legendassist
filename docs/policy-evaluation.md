# Policy decision evaluation

The local provider smoke emits one sanitized `policy_evaluation` report
with decision and action types, public source URLs, and cited conditions.
The evaluator compares it with `data/fixtures/pilot-evaluation.json`.
Record the observed report separately from the expectations so that
an outdated or incorrect decision cannot rewrite its expected label.

```sh
python3 scripts/policy-evaluation.py data/fixtures/pilot-evaluation.json path/to/test.log
python3 scripts/policy-evaluation.py path/to/reviewed-cases.json path/to/test.log --release
```

Release mode requires at least 50 separately reviewed, distinct input
profiles. The reviewer records `review_id`, `input_profile`, expected next
action, optional expected document or action URL, and the exact official
sources for material conditions. Keep the profiles fictional. The release
gate checks 90% next-action accuracy, zero unsupported unconditional
decisions, 80% recall across eligible supported routes, and full coverage of
labeled material claims. It also rejects undeclared sources and conditions
without a reviewed label. The six pilot cases are a smoke baseline.

## Review queue for expanding the cases

These scenarios are based on public pages checked on 2026-12-08. Review the
stated institution, application stage, degree level, and required conditions
before adding each to the scored release fixture.

- **Pre-award issuer restriction.** Test Oregon before award and after award
  as distinct facts. The registrar defers verification until award and
  identifies the official transcript as evidence after that point.
  [University of Oregon degree verification](https://registrar.uoregon.edu/graduation/degree-verification)
- **Recipient stage and delivery.** Test Yale GSAS at application, after an
  accepted offer with award pending, and after award. Initial uploads can
  be unofficial. The final transcript needs direct authenticated delivery
  and award evidence, which may be provided by a companion certificate.
  [Yale GSAS transcript requirements](https://gsas.yale.edu/admissions/phdmasters-application-process/admissions-frequently-asked-questions/transcript-faqs)
- **Graduate policy outside a bachelor’s scope.** Test a Toronto bachelor’s
  applicant against the graduate-only letter instructions. The displayed
  master’s prerequisites include posted grades, recommendation for
  graduation, and no outstanding fees. Use an undergraduate source before
  recommending a Toronto bachelor’s document.
  [Toronto School of Graduate Studies](https://www.sgs.utoronto.ca/current-students/program-completion/graduation-convocation/)
- **Faculty and stage boundary.** Test separately for an ongoing applicant
  in Tokyo Engineering’s International Admission Programs and an applicant
  whose department is unknown. The scoped program accepts some
  expected-graduation documents at application and requests final records at
  enrolment. Check the issuer independently before recommending a substitute.
  [Tokyo Engineering application documents](https://t-cens.t.u-tokyo.ac.jp/guidance_information/?id=documents)
- **Processed exam record and named recipient.** Test the UNAM application
  both before and after receipt of the approved exam record. The registrar
  procedure requires the letter to name a recipient and be requested in
  person. Confirm that the destination accepts this document for its stage.
  [UNAM degree-in-process confirmation](https://case.unam.mx/tramites/constancia-de-titulo-o-grado-en-tramite)
- **Letter availability and official graduation date.** Test Melbourne’s
  digital and alternate ordering routes separately. Where the destination
  requires a formal award date, verify the exact letter contents and the
  recipient’s acceptance. [Melbourne evidence of qualification](https://students.unimelb.edu.au/course-admin/academic-transcripts-and-statements/evidence-of-qualification)
