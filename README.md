# PAXA

An assistant that reads your inbox, runs your calendar and keeps your tasks. Your day appears as a 3D dial, with PAXA in the middle.

- **Email:** summarises unread mail and drafts replies. A draft is sent only after you approve it.
- **Calendar:** shows your day, books events and refuses clashes. You pick which event to delete.
- **Tasks:** add, tick off or schedule them. Each task you add also goes on Google Calendar: at its time, or all day today when it has none.
- **Inbox summary:** every 5 minutes PAXA summarises your top unread emails and turns urgent ones into tasks. This runs only while the server is awake.
- **Sample data:** visitors without the password get a made-up inbox and calendar, never yours.

## Run it

```
python -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
venv\Scripts\python -m uvicorn main:app
```

Fill in `.env`, then open http://127.0.0.1:8000.

To connect Google, save your OAuth client as `credentials.json` and run `venv\Scripts\python google_login.py`.

## Deploy

`render.yaml` describes the Render service. Set `GROQ_API_KEY` and `GOOGLE_TOKEN_CONTENT` (the contents of `token.json`) there. Render generates `PAXA_PASSWORD`; copy it from the service's Environment page.

On a free Render service the disk is wiped at each restart. Set `DATABASE_URL` to a Postgres database to keep tasks.

## Test

```
venv\Scripts\python -m pip install -r requirements-dev.txt
venv\Scripts\python -m pytest tests
venv\Scripts\python tests/live_routing.py
```

The last command uses the real AI with sample data.

## Layout

`main.py` is the API, `core/` holds routing and sign-in, `agents/` the mail, calendar and task agents, `services/` Google, sample data and storage, and `web/` the frontend. `web/vendor/three.min.js` is three.js 0.188 bundled with esbuild to the parts `scene.js` imports.
