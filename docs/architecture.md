# FoodConnect architecture

SvelteKit renders the first page on the server. The browser hydrates it and
keeps the active tab, filters, chat and form values local. A single Node 24
server hosts both the frontend and the versioned API.

## Request flow

1. The server reads the session and the current simulation mode.
2. The page receives a role-specific projection of the data.
3. A button posts the requested action with the current CSRF token.
4. The server authorizes the action and applies a conditional database write.
5. The write clears cached views for that mode. Server-Sent Events tell open
   dashboards to fetch their updated projection.

## Deployment

The Render demo runs one process and stores fictional data in memory.
A restart creates a new simulation. The local registration database is a
separate SQLite file. Each mode has its own session and CSRF cookies.

## Assistance

The free guide compares quantity and time remaining. Optional OpenAI Decisions
classifies the question. Responses streams text. A suggestion can navigate to a
tab. Only explicit authenticated actions can change a donation.
