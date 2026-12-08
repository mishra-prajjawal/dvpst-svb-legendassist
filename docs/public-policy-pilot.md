# Public university policy pilot

The pilot contains two university identities and two rules derived from
official public pages. It exercises the normal institution picker,
authenticated job, and source-linked plan. Use **Completed all requirements**
as a fictional academic status for either case.

| Awarding institution | Destination | Stage | Expected result with fresh evidence |
| --- | --- | --- | --- |
| University of Oxford | University of Twente | Applying now | Ask admissions which document they accept. The plan can show Oxford’s published confirmation letter policy. |
| University of Oxford | University of Twente | Sending final documents | Wait for formal proof of the degree award and open Twente’s requirements. |

Rules were reviewed against the pages on 2026-12-08. Oxford describes when
it can issue a digital Degree Confirmation Letter. Twente’s master’s
enrolment instructions require a graduation statement to report an official
graduation that has already taken place. The SQL contains short paraphrases,
recorded source URLs, and the fixed time of review. The app’s existing
24-hour freshness limit applies. After expiry, the case falls back to asking
admissions until the source is reviewed again. [Oxford degree certificates and letters](https://www.ox.ac.uk/students/graduation/certificates) · [Twente master’s enrolment documents](https://www.utwente.nl/en/education/student-services/upcoming-students/enrolment/admission-enrolment-documents/)

Run `VERIFY_PUBLIC_POLICY_PILOT=1 make verify-web` to seed a disposable
local database, exercise both cases through the API, and run the existing
browser suite. The [Modal preview](staging-rehearsal.md#modal-full-preview)
includes the pilot. The [fixture](../data/public-policy-pilot.sql) records
the manually reviewed snapshot used for both modes.

The preview validates two cases using preloaded evidence. Exa discovery,
source verification and extraction on a cold request, provider-cost
settlement, a broader institution registry, and the reviewed release case
set are pending. The next product leg covers the bounded discovery path.
