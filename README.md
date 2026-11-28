# Case log

A small API for a first-line support case. You open a case in English or Russian, add a note, and move it from open to waiting to closed. The notes stay on the case.

This is one project on purpose. It is the short list from the 23 November 2026 reading of junior remote Python roles: Python, FastAPI, PostgreSQL, tests, Git, Docker, and an English README.

## Run it

Docker is the path that matches the postings.

```bash
docker compose up --build
```

The page is on port 8000. Open http://127.0.0.1:8000. The page is called Catalog, and it shows how many cases you have. Python builds the list, the forms, and the delete window. The list filters by the same names as each case: open, waiting, closed, and low, normal, high. The order is priority: low, then normal, then high. Each row shows its name, then the status and priority under it, and the date sits on the right. Open a row and those same names change the status and the priority. Under the search, open, waiting, and closed sit on the left, and low, normal, and high sit on the right. The pencil opens the edit page. A note is edited in the same place as its text, and delete is a trash icon. Search has a loupe. As you type, notes appear for a match in the name, what happened, or the note. Click a note and the edit page opens on it. Long text stays inside the field, matching words are marked, and × clears the search. Enter saves a note. Close and Undo stay on the case, and those changes save without reloading the page. The row stays where it is. After you save a case, the list scrolls to that case. If a field is empty, the words you typed stay and the error sits on that field. Postgres is on port 5432, user `caselog`, password `caselog`, database `caselog`.

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/cases \
  -H 'content-type: application/json' \
  -d '{"title":"Player cannot log in","language":"en","summary":"Error 12 after the password."}'
```

Open http://127.0.0.1:8000/docs for the same routes in a browser.

## Tests

The tests are the check. A blank title, an unknown language, a note on a missing case, and a status outside open / waiting / closed all fail. A note is stored on its case. `app/db.py` creates both tables when the server starts. The list counts that case’s notes with `notes.case_id`, and that column is indexed. `cases.status` is indexed too, because the list can filter on it.

```bash
docker compose run --rm test
```

That command uses the database `caselog_test` and empties its tables. The cases you created in `caselog` stay.

Without Docker, from this folder, with PostgreSQL already running:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL=postgresql://caselog:caselog@127.0.0.1:5432/caselog_test
pytest
uvicorn app.main:app --reload
```

Create the role and the database first if they are missing:

```bash
sudo -u postgres psql -c "CREATE ROLE caselog LOGIN PASSWORD 'caselog';"
sudo -u postgres createdb -O caselog caselog_test
```

## Routes

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/health` | Checks that Postgres answers. |
| POST | `/cases` | Opens a case. Status starts at `open`. `language` is optional and defaults to `en`. `priority` is optional and defaults to `normal`. |
| GET | `/cases` | Lists cases, low priority then normal then high. Optional `status`, `q`, and `sort=new`. Each row includes `note_count` and `priority`. |
| GET | `/notes` | Every note, in that same status order. `q` searches the note, the title, and the summary. |
| GET | `/cases/{id}` | One case and its notes. |
| PATCH | `/cases/{id}` | Changes the title, status, and summary. `language` changes only when it is sent. |
| DELETE | `/cases/{id}` | Deletes the case and its notes. |
| POST | `/cases/{id}/notes` | Adds a note. Optional `status` updates the case in the same call. |
| DELETE | `/cases/{id}/notes/{note_id}` | Deletes that note. The case stays. |
| GET | `/new` | The page that opens a case. |
| GET | `/cases/{id}/edit` | The page that changes a case and adds a note. |

There is no login. The password in Compose is for the local database only.

## Cloudflare

The API image is a Cloudflare Container. The page is served by that container. `DATABASE_URL` is a secret, so the database address is not in the image.

```bash
npm install
cf auth login
cf deploy --secrets-file .dev.vars
```

Copy `.dev.vars.example` to `.dev.vars` and set `DATABASE_URL` before that deploy. Postgres has to be reachable from Cloudflare.
