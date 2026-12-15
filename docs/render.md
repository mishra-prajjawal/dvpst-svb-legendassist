# Single-service Render presentation

Use the root render.yaml Blueprint from a repository you control or create a Docker web service using the root Dockerfile. Select the free plan. Set DEMO_ONLY=true and ENABLE_AI=false. Set the health check path to /health/. No database, volume, worker or API key is needed. The process reads PORT and derives ORIGIN from RENDER_EXTERNAL_HOSTNAME. For a custom domain set ORIGIN to its exact HTTPS origin and use only that host.

Open /login/?demo=true and choose a profile. All visitors share disposable data. Anyone in the demo can use administrator actions and reset the simulation. Use only synthetic information. Restarting the process reseeds the data. Keep one instance because cache, event delivery, demo sessions and SQLite are local to it. This configuration is for a presentation. It does not provide durable hosting.
