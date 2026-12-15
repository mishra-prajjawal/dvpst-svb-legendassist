# FoodConnect

Share surplus food with verified organizations. The Django application uses Tailwind, native browser interactions and dashboard updates over server-sent events.

Imported from [FoodConnect 3fcdaa2](https://github.com/mishra-prajjawal/project-june-2026/tree/3fcdaa2c3722c69a23ac48e88727bbca3dac4ac0) by Prajjawal Mishra, Apache 2.0. The meal photograph was generated for this redesign. Earlier project notes describe the original release. See [migration and operations](docs/render.md) for current runtime requirements.

## Local development

Use Python 3.12, MySQL development headers, pkg-config and Node 22. Run in a fresh virtual environment without production settings. Local SQLite is for disposable development.

```sh
pip install -r requirements.txt
npm ci
npm run build:css
python src/manage.py migrate
python src/manage.py collectstatic --noinput
python -m uvicorn foodconnect.asgi:application --app-dir src --port 8188
```

In a second shell install Chromium with `npx playwright install chromium` and run `node browser.cjs`. Run `python manage.py test` from src with isolated database and file storage. The legacy seed command deletes records. Use it only on a disposable, isolated development database.

## Journeys

Donors post a meal and track pickups. Organizations register with verification documents, await approval, claim a listing, call the donor, confirm collection and provide feedback. Administrators review organizations and manage accounts. Reports count explicit servings, portions and meals. Weight is an estimate. Ambiguous quantities remain in history. Scores retain the original scoring rule.
