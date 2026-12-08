# Private staging rehearsal and rollback

This runbook covers synthetic staging on Railway, Vercel, and a dedicated
Aiven database. Use the GitHub staging environment instructions in
`user_chat/github-actions-setup.md`. Public release still requires both
performance gates, reviewed evidence, privacy review, and approval.

## Bootstrap the isolated database

In a dedicated stage database, the Aiven administrator creates
`credevia_migrate`, `credevia_read`, and `credevia_api` as `NOLOGIN` roles.
Create `credevia_staging_migrator` and `credevia_staging_api` as separate
password logins with no administrative role attributes. Manage their
passwords through the account's normal secret mechanism. Have the stage
administrator apply these grants:

```sql
ALTER DATABASE credevia_staging OWNER TO credevia_staging_migrator;
GRANT credevia_migrate TO credevia_staging_migrator;
GRANT credevia_read TO credevia_staging_migrator WITH ADMIN OPTION;
GRANT credevia_api TO credevia_staging_api;
```

Use the direct Aiven PostgreSQL hostname with its CA and `verify-full`.
The migration job checks the database and role names, replays all migrations,
and seeds two synthetic institutions. Run only on the isolated stage database.
If the hosted database has a different default `public` schema owner, have
the Aiven administrator revoke public CREATE there before the job. Confirm
the runtime role cannot create schemas or objects and cannot assume the
migration role. Stop if the protected runner cannot reach the database
through approved ingress.

## Rehearse and recover

- Record the candidate SHA, Railway deployment ID, Vercel deployment URL,
  previous stage target IDs if present, and the budget ledger case ID. Treat
  failed readiness, an unprotected preview, failed cross-owner access tests,
  or a broken browser journey as rehearsal failures. Keep independent
  telemetry and external providers disabled.
- On a stage with a prior working release, use Railway's rollback to that
  recorded deployment and reassign the protected Vercel alias to the
  recorded preview. Repeat readiness, protection, and synthetic smoke on
  that pair. On first deployment record that no previous deployment
  exists. An app rollback leaves the additive database schema in place
  only when the earlier app version is compatible.
- Restore a synthetic backup to a separate database with traffic blocked.
  When earlier deletions cannot be reconciled, purge private and shared
  state with the isolated restore SQL verified by `VERIFY_RECOVERY=1`.
  Check that sessions, plans, and shares remain unavailable and reviewed
  evidence survives before using a restored database. Never restore over
  an active database as part of this rehearsal.
- At the end of the approved window stop the Railway stage deployment,
  remove the stage alias if it is disposable, disable staging dispatch,
  and rotate or remove the temporary test access settings. Reconcile the
  platform usage before a retry.

[Railway rollback](https://docs.railway.com/deployments/deployment-actions) ·
[Vercel deployment aliases](https://vercel.com/docs/cli/alias)
