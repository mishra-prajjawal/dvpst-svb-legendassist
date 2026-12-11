# Red Tape Replay

Open `/example#unclear` in the preview to replay one fictional document choice. The student completed a University of Delhi course, is waiting for the diploma, and has a final-year statement of marks. The receipt records the step, those preset choices, and the source rule. Try the fix at the same step and choose the document already on hand. The route works with JavaScript disabled and makes no checker, analytics, or upload requests.

Item 5 on page 1 gives three alternatives for the migration certificate application’s academic-credentials step. The replay paraphrases those alternatives and links to the PDF. It recreates a hypothetical unclear prompt. We have no evidence that the current University of Delhi portal uses that prompt or that a student encountered it. [University of Delhi migration certificate guidelines, item 5](https://www.du.ac.in/uploads/new-web/forms/04102021_Guidelines-and-procedure_online-migration-portal.pdf#page=1)

## Usability pilot

Give three volunteers the same fictional case and the linked instructions. Ask each which document they would submit and where they found the rule. Record whether they select the final-year statement of marks unaided, and where they hesitate. Use the observed confusion in the replay if it recurs. [GOV.UK usability benchmarking](https://www.gov.uk/service-manual/measuring-success/usability-benchmarking-a-website-or-whole-service)

Then have 4–6 volunteers try matched cases, alternating which version they see first. Record correct unaided completions, time to the first correct choice, and the reason for hesitation using anonymous task rows. Use fictional records, seek separate permission before recording anyone, and report raw counts as a small pilot. No volunteer sessions or results have been recorded as of 2026-12-11.

## Live checker

For an institution without a reviewed rule for the stage, operators can configure a verified official search host in `policy_targets`. Exa searches that host for a stage-specific page and fetches one exact URL. OpenAI selects short verbatim passages. The checker validates the URL and quotes, keeps immutable evidence versions, and reuses the discovered excerpt for up to 24 hours. The result leads to published instructions with the relevant excerpts. The scoped, reviewed rules still govern any decision that a substitute is accepted.

The protected preview configures the IIT Bombay Academic Office and Stanford Graduate Admissions as search hosts. Their document answers come from retrieved pages. The Delhi receipt is independently linked to the one public source so replay requires no provider call. [IIT Bombay Academic Office](https://acad.iitb.ac.in/) · [Stanford Graduate Admissions](https://gradadmissions.stanford.edu/)
