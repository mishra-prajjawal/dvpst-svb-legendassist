# Publish the Credevia example

Run `bash tests/deploy-example.sh` for the offline deployment check. It uses
local command doubles and does not call Vercel or Railway. The example build
has two HTML pages, a stylesheet, and an icon. The fictional example sits at
`/` and `/example`. Use `/example#unclear` to link directly to the
[Red Tape Replay](red-tape-replay.md). Its privacy page sits at `/privacy`.

1. In the connected Vercel scope, create the Credevia project. Enable
   Standard Protection and Protection Bypass for Automation. Confirm which
   HTTPS domain is the public production domain. Record the existing
   production deployment ID if there is one.
2. In [repository environment settings](https://github.com/mishra-prajjawal/dvpst-svb-legendassist/settings/environments),
   create `production`. Limit deployments to the exact `main` branch and
   add the owner as a required reviewer. Set `VERCEL_ORG_ID`,
   `VERCEL_PROJECT_ID`, and `PRODUCTION_WEB_ORIGIN` as environment variables.
   Add `VERCEL_TOKEN` and `VERCEL_AUTOMATION_BYPASS_SECRET` as environment
   secrets. Use the minimum Vercel scope that can deploy and promote.
3. Once the example PR is reviewed and merged, set `APPROVED_EXAMPLE_SHA`
   to the full `main` SHA. Run **Release approved example** on `main` with
   that SHA and approve the protected job. The job tests the generated URL
   before promotion and checks the public URL and serving deployment after
   promotion. A failure leaves publication incomplete.
4. If a post-promotion check fails, restore the previous Vercel deployment
   or remove the public domain assignment for the first release.

No API, database, provider key, or contact email is needed for this example.
