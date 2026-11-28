def test_home_has_an_add_button(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Add case" in response.text
    assert 'id="search"' in response.text
    assert "Search notes" not in response.text
    assert ">Search</button>" not in response.text
    assert 'name="language"' not in response.text
    assert "Open a row with the arrow" not in response.text


def test_notes_can_be_searched_and_sorted_by_status(client):
    client.post(
        "/cases",
        json={"title": "Closed payout", "language": "en", "summary": "Old problem."},
    )
    client.post("/cases/1/notes", json={"body": "Paid.", "status": "closed"})
    client.post(
        "/cases",
        json={"title": "Open login", "language": "en", "summary": "Cannot sign in."},
    )
    client.post("/cases/2/notes", json={"body": "Asked for the password."})
    client.post(
        "/cases",
        json={"title": "Waiting refund", "language": "ru", "summary": "Ждет возврат."},
    )
    client.post("/cases/3/notes", json={"body": "Asked for the receipt.", "status": "waiting"})

    listed = client.get("/notes")
    assert listed.status_code == 200
    assert [row["status"] for row in listed.json()] == ["open", "waiting", "closed"]

    found = client.get("/notes", params={"q": "receipt"})
    assert [row["body"] for row in found.json()] == ["Asked for the receipt."]

    cases = client.get("/cases", params={"q": "login"})
    assert [row["title"] for row in cases.json()] == ["Open login"]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_create_and_read_a_case(client):
    created = client.post(
        "/cases",
        json={
            "title": "  Player cannot log in  ",
            "language": "en",
            "summary": "The client shows error 12 after the password.",
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Player cannot log in"
    assert body["language"] == "en"
    assert body["status"] == "open"
    assert body["id"] == 1

    fetched = client.get(f"/cases/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["notes"] == []

    listed = client.get("/cases")
    assert listed.status_code == 200
    assert listed.json()[0]["note_count"] == 0

    implied = client.post(
        "/cases",
        json={"title": "No language picked", "summary": "The page does not ask."},
    )
    assert implied.status_code == 201
    assert implied.json()["language"] == "en"


def test_note_joins_to_the_case_and_can_close_it(client):
    case_id = client.post(
        "/cases",
        json={
            "title": "Выплата не пришла",
            "language": "ru",
            "summary": "Клиент ждал вывод два дня.",
        },
    ).json()["id"]

    noted = client.post(
        f"/cases/{case_id}/notes",
        json={"body": "Asked for the transaction id.", "status": "waiting"},
    )
    assert noted.status_code == 201
    assert noted.json()["case"]["status"] == "waiting"
    assert noted.json()["note"]["case_id"] == case_id

    closed = client.post(
        f"/cases/{case_id}/notes",
        json={"body": "Payout arrived. Closed the case.", "status": "closed"},
    )
    assert closed.status_code == 201

    open_cases = client.get("/cases", params={"status": "open"})
    assert open_cases.json() == []
    closed_cases = client.get("/cases", params={"status": "closed"})
    assert len(closed_cases.json()) == 1
    assert closed_cases.json()[0]["note_count"] == 2

    full = client.get(f"/cases/{case_id}").json()
    assert [note["body"] for note in full["notes"]] == [
        "Asked for the transaction id.",
        "Payout arrived. Closed the case.",
    ]


def test_the_page_creates_and_confirms_a_delete(client):
    opened = client.post("/cases/form", data={"title": "From the page", "summary": "Typed in the form."})
    assert opened.status_code == 200
    assert "From the page" in opened.text

    case_id = client.get("/cases").json()[-1]["id"]
    confirm = client.get(f"/cases/{case_id}/delete")
    assert confirm.status_code == 200
    assert "Delete this case?" in confirm.text

    kept = client.get(f"/cases/{case_id}/delete", follow_redirects=False)
    assert kept.status_code == 200
    gone = client.post(f"/cases/{case_id}/delete", follow_redirects=False)
    assert gone.status_code == 303
    assert client.get(f"/cases/{case_id}").status_code == 404


def test_edit_page_updates_an_existing_case(client):
    case_id = client.post(
        "/cases",
        json={"title": "Old title", "language": "en", "summary": "Old summary."},
    ).json()["id"]
    assert client.get("/new").status_code == 200
    page = client.get(f"/cases/{case_id}/edit")
    assert page.status_code == 200
    assert "Save" in page.text

    updated = client.patch(
        f"/cases/{case_id}",
        json={
            "title": "  New title  ",
            "language": "ru",
            "status": "waiting",
            "summary": "Changed.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "New title"
    assert updated.json()["status"] == "waiting"
    assert updated.json()["language"] == "ru"

    missing = client.patch(
        "/cases/99",
        json={
            "title": "Missing",
            "language": "en",
            "status": "open",
            "summary": "Nobody home.",
        },
    )
    assert missing.status_code == 404


def test_delete_note_removes_only_that_note(client):
    case_id = client.post(
        "/cases",
        json={"title": "Two notes", "language": "en", "summary": "One stays."},
    ).json()["id"]
    keep = client.post(
        f"/cases/{case_id}/notes", json={"body": "Keep me."}
    ).json()["note"]["id"]
    drop = client.post(
        f"/cases/{case_id}/notes", json={"body": "Drop me."}
    ).json()["note"]["id"]

    deleted = client.delete(f"/cases/{case_id}/notes/{drop}")
    assert deleted.status_code == 204
    left = client.get(f"/cases/{case_id}").json()
    assert [note["body"] for note in left["notes"]] == ["Keep me."]
    assert left["status"] == "open"

    missing = client.delete(f"/cases/{case_id}/notes/{drop}")
    assert missing.status_code == 404

    other = client.post(
        "/cases",
        json={"title": "Other case", "language": "en", "summary": "Not this note."},
    ).json()["id"]
    wrong_case = client.delete(f"/cases/{other}/notes/{keep}")
    assert wrong_case.status_code == 404
    assert client.get(f"/cases/{case_id}").json()["notes"][0]["id"] == keep


def test_delete_case_removes_the_case_and_its_notes(client):
    keep = client.post(
        "/cases",
        json={"title": "Keep this", "language": "en", "summary": "Stays on the list."},
    ).json()["id"]
    case_id = client.post(
        "/cases",
        json={"title": "Remove this", "language": "ru", "summary": "Goes away."},
    ).json()["id"]
    client.post(f"/cases/{case_id}/notes", json={"body": "A note on the removed case."})

    deleted = client.delete(f"/cases/{case_id}")
    assert deleted.status_code == 204
    assert client.get(f"/cases/{case_id}").status_code == 404
    assert client.get("/notes", params={"q": "removed case"}).json() == []
    titles = [row["title"] for row in client.get("/cases").json()]
    assert "Remove this" not in titles
    assert "Keep this" in titles
    assert client.delete(f"/cases/{case_id}").status_code == 404
    assert client.get(f"/cases/{keep}").status_code == 200


def test_blank_title_and_unknown_language_are_rejected(client):
    blank = client.post(
        "/cases",
        json={"title": "   ", "language": "en", "summary": "A real summary."},
    )
    assert blank.status_code == 422

    language = client.post(
        "/cases",
        json={"title": "Login", "language": "kz", "summary": "A real summary."},
    )
    assert language.status_code == 422


def test_missing_case_and_bad_status_are_rejected(client):
    missing = client.post("/cases/99/notes", json={"body": "Nobody home."})
    assert missing.status_code == 404

    case_id = client.post(
        "/cases",
        json={"title": "Lag", "language": "en", "summary": "High ping in the lobby."},
    ).json()["id"]
    bad_status = client.post(
        f"/cases/{case_id}/notes",
        json={"body": "Still looking.", "status": "done"},
    )
    assert bad_status.status_code == 422
    still_open = client.get(f"/cases/{case_id}").json()
    assert still_open["status"] == "open"
    assert still_open["notes"] == []


def test_the_list_filters_highlights_and_clears_search(client):
    first = client.post(
        "/cases",
        json={"title": "Older login", "summary": "Cannot sign in.", "priority": "low"},
    ).json()
    made = client.post(f"/cases/{first['id']}/notes", json={"body": "Asked for the password."}).json()
    note_id = made["note"]["id"]
    second = client.post(
        "/cases",
        json={"title": "Newer payout", "summary": "Waiting on the bank.", "priority": "high"},
    ).json()
    assert first["priority"] == "low"
    assert second["priority"] == "high"

    page = client.get("/", params={"q": "password"})
    assert "<mark>password</mark>" in page.text
    assert 'class="matches"' in page.text
    assert "Asked for the password." in page.text
    live = client.get("/", params={"q": "password"}, headers={"x-search": "1"})
    assert live.status_code == 200
    assert 'class="matches"' in live.text
    assert "<mark>password</mark>" in live.text
    assert "Older login" in live.text
    assert f"/cases/{first['id']}/edit?" in live.text
    assert f"#note-{note_id}" in live.text
    assert "open=" not in live.text
    assert "<html" not in live.text.lower()
    opened = client.get("/", params={"q": "password", "open": first["id"]})
    assert 'class="matches"' not in opened.text
    assert f'id="note-{note_id}"' in opened.text
    assert f'id="case-{first["id"]}"' in opened.text
    assert f'data-id="{first["id"]}"' in opened.text and " open>" in opened.text
    assert client.get("/", headers={"x-search": "1"}).text == ""
    assert 'class="clear-search" href="/" aria-label="Clear search"' in page.text
    assert "1 note" in page.text
    assert "Nothing matches this search." in client.get("/", params={"q": "no-such-word"}).text

    kept = client.get("/", params={"q": "password", "status": "open", "sort": "new"})
    assert 'class="clear-search" href="/?status=open&amp;sort=new"' in kept.text

    newest = client.get("/", params={"sort": "new"})
    assert newest.text.index("Newer payout") < newest.text.index("Older login")
    assert client.get("/cases", params={"sort": "new"}).json()[0]["title"] == "Newer payout"
    titles = [row["title"] for row in client.get("/cases").json()]
    assert titles.index("Older login") < titles.index("Newer payout")
    home = client.get("/")
    assert "<h1>Catalog</h1>" in home.text
    assert "By priority" not in home.text
    assert "Newest" not in home.text
    assert 'href="/?priority=low"' in home.text
    assert 'class="loupe"' in home.text
    assert "2 cases" in home.text
    titled = client.post(
        "/cases",
        json={"title": "Alpha beacon", "summary": "No shared word.", "priority": "low"},
    ).json()
    client.post(f"/cases/{titled['id']}/notes", json={"body": "Plain text."})
    by_title = client.get("/", params={"q": "beacon"}, headers={"x-search": "1"})
    assert "Plain text." in by_title.text
    assert "<mark>beacon</mark>" in by_title.text
    alone = client.post(
        "/cases",
        json={"title": "Lonely signal", "summary": "Only the case.", "priority": "high"},
    ).json()
    by_summary = client.get("/", params={"q": "Lonely"}, headers={"x-search": "1"})
    assert "Only the case." in by_summary.text
    assert alone["id"]
    assert "No notes match." in client.get("/", params={"q": "zzznone"}, headers={"x-search": "1"}).text
    assert f'/cases/{first["id"]}/edit?' in home.text
    assert 'aria-label="Edit"' in home.text
    assert 'class="trash"' in home.text
    assert 'class="text-open summary-crop crop"' in home.text
    assert 'class="text-window"' in home.text
    actions = home.text.split('class="case-actions"', 1)[1].split("</span>", 1)[0]
    assert 'class="trash"' in actions
    assert 'class="note-write"' in home.text
    assert "localStorage" in home.text
    assert ">Delete</a>" not in home.text
    assert 'data-field="status" data-note' not in home.text
    assert ">Close<" not in home.text

    closed_only = client.get("/", params={"status": "closed"})
    assert "No closed cases." in closed_only.text
    assert "Older login" not in closed_only.text

    opened = client.get("/", params={"open": first["id"]})
    assert f'data-id="{first["id"]}"' in opened.text and " open>" in opened.text
    assert f"open%3D{first['id']}" in opened.text

    rejected = client.post(
        "/cases",
        json={"title": "Bad priority", "summary": "No.", "priority": "urgent"},
    )
    assert rejected.status_code == 422


def test_close_from_the_list_can_be_undone(client):
    case_id = client.post(
        "/cases",
        json={"title": "Close me", "summary": "From the list."},
    ).json()["id"]
    note_id = client.post(f"/cases/{case_id}/notes", json={"body": "Still open."}).json()["note"]["id"]

    waiting = client.post(f"/cases/{case_id}/status", data={"status": "waiting", "open": case_id})
    assert waiting.status_code == 200
    closed = client.post(f"/cases/{case_id}/status", data={"status": "closed", "open": case_id})
    assert "Case closed." in closed.text
    assert 'type="hidden" name="status" value="waiting"' in closed.text
    assert f'data-id="{case_id}"' in closed.text and " open>" in closed.text
    assert client.get(f"/cases/{case_id}").json()["status"] == "closed"

    client.post(f"/cases/{case_id}/status", data={"status": "waiting", "open": case_id})
    assert client.get(f"/cases/{case_id}").json()["status"] == "waiting"

    note = client.post(
        f"/cases/{case_id}/notes/{note_id}/status",
        data={"status": "closed", "open": case_id},
    )
    assert "Note closed." in note.text
    body = client.get(f"/cases/{case_id}").json()
    assert body["status"] == "waiting"
    assert body["notes"][0]["status"] == "closed"

    client.post(
        f"/cases/{case_id}/notes/{note_id}/status",
        data={"status": "open", "open": case_id},
    )
    restored = client.get(f"/cases/{case_id}").json()
    assert restored["notes"][0]["status"] == "open"
    assert restored["priority"] == "normal"

    client.post(f"/cases/{case_id}/priority", data={"priority": "high", "open": case_id})
    assert client.get(f"/cases/{case_id}").json()["priority"] == "high"
    page = client.get("/")
    assert 'class="field-label">Status' not in page.text
    assert page.text.count(f'action="/cases/{case_id}/status"') == 1
    assert "status-pill" in page.text

    saved = client.post(
        f"/cases/{case_id}/status",
        data={"status": "closed"},
        headers={"x-save": "1"},
        follow_redirects=False,
    )
    assert saved.status_code == 200
    assert saved.json()["status"] == "closed"
    assert saved.json()["undo"]["status"] == "waiting"
    assert client.get(f"/cases/{case_id}").json()["status"] == "closed"

    kept = client.patch(
        f"/cases/{case_id}",
        json={"title": "Close me", "status": "waiting", "summary": "From the list."},
    )
    assert kept.json()["priority"] == "high"


def test_failed_saves_keep_the_text_and_notes_can_be_edited(client):
    blank = client.post(
        "/cases/form",
        data={"title": "   ", "summary": "Kept this.", "priority": "normal"},
    )
    assert blank.status_code == 422
    assert 'name="summary"' in blank.text
    assert "Kept this." in blank.text
    assert "Write a title." in blank.text

    case_id = client.post(
        "/cases",
        json={"title": "Editable", "summary": "Original."},
    ).json()["id"]
    missing = client.post(
        f"/cases/{case_id}/edit",
        data={"title": "", "summary": "Still here", "status": "waiting", "priority": "low", "back": "/"},
    )
    assert missing.status_code == 422
    assert "Still here" in missing.text
    assert "Write a title." in missing.text
    assert 'value="low"' in missing.text

    note_id = client.post(f"/cases/{case_id}/notes", json={"body": "Old note."}).json()["note"]["id"]
    saved = client.post(
        f"/cases/{case_id}/notes/{note_id}",
        data={"body": "New words", "return_to": "/"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert client.get(f"/cases/{case_id}").json()["notes"][0]["body"] == "New words"

    empty = client.post(
        f"/cases/{case_id}/notes/{note_id}",
        data={"body": "   ", "return_to": "/"},
        headers={"x-save": "1"},
        follow_redirects=False,
    )
    assert empty.status_code == 422
    assert empty.json()["error"] == "Write a note."
    assert client.get(f"/cases/{case_id}").json()["notes"][0]["body"] == "New words"

    page = client.get("/", params={"open": case_id})
    assert page.text.count("control-line") >= 2
    assert "outline-offset" not in page.text
    assert "scrollIntoView" in page.text
    moved = client.post(
        f"/cases/{case_id}/edit",
        data={"title": "Editable", "summary": "Original.", "status": "closed", "priority": "low", "back": "/?status=open"},
        follow_redirects=False,
    )
    assert moved.status_code == 303
    assert f"open={case_id}" in moved.headers["location"]
    assert "status=open" not in moved.headers["location"]

    client.post(f"/cases/{case_id}/status", data={"status": "waiting"})
    client.post(f"/cases/{case_id}/priority", data={"priority": "high"})
    typed = client.post(
        f"/cases/{case_id}/edit",
        data={"title": "Typed title", "summary": "Typed summary."},
        headers={"x-save": "1"},
        follow_redirects=False,
    )
    assert typed.status_code == 200
    assert typed.json()["title"] == "Typed title"
    assert typed.json()["summary"] == "Typed summary."
    assert typed.json()["status"] == "waiting"
    assert typed.json()["priority"] == "high"
    blank_inline = client.post(
        f"/cases/{case_id}/edit",
        data={"title": "   ", "summary": "Typed summary."},
        headers={"x-save": "1"},
        follow_redirects=False,
    )
    assert blank_inline.status_code == 422
    assert blank_inline.json()["errors"]["title"] == "Write a title."
    assert client.get(f"/cases/{case_id}").json()["title"] == "Typed title"
