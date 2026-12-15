// Offline local operator action. Never expose role assignment through signup.
import { context, demoOnly } from "./src/lib/server/store.js";
if (demoOnly || !process.argv[2])
  throw new Error("Run node admin.mjs USERNAME on a local registration database.");
const { db } = context({ get: () => null });
const result = db.run(
  "update users set role='Admin',verified=1 where name=? and role='Donor' and not exists (select 1 from meals where donor=users.id)",
  process.argv[2]
);
if (!result.changes) throw new Error("Choose a new local donor with no listings.");
console.log("Admin enabled. Sign in again.");
