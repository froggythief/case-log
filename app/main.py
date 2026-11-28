from contextlib import asynccontextmanager
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit

from fastapi import FastAPI, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, ValidationError, field_validator

from app.db import db, init_db
from app.pages import _match_list, list_url, render_confirm, render_edit, render_list, render_new, safe_back

Status = Literal["open", "waiting", "closed"]
Language = Literal["en", "ru"]
Priority = Literal["low", "normal", "high"]


def _clean(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    return cleaned


class CaseIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    language: Language = "en"
    summary: str = Field(min_length=1, max_length=4000)
    priority: Priority = "normal"

    @field_validator("title", "summary")
    @classmethod
    def not_blank(cls, value: str) -> str:
        return _clean(value)


class CaseUpdate(CaseIn):
    status: Status
    language: Language | None = None
    priority: Priority | None = None


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    status: Status | None = None

    @field_validator("body")
    @classmethod
    def not_blank(cls, value: str) -> str:
        return _clean(value)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Case log", lifespan=lifespan)


@app.get("/", response_class=HTMLResponse)
def home(
    request: Request,
    q: str = "",
    status: str = "",
    sort: str = "",
    priority: str = "",
    open: int = 0,
    undo: int = 0,
    was: str = "",
    undo_note: int = 0,
    note_was: str = "",
):
    chosen = status if status in ("open", "waiting", "closed") else ""
    rank = priority if priority in ("low", "normal", "high") else ""
    order = "new" if sort == "new" else "status"
    if request.headers.get("x-search") == "1":
        return HTMLResponse(_match_list(_matching_notes(q, chosen or None, rank or None), q, chosen, order, rank))
    cases, total, matches = _catalog(chosen or None, q, order, rank or None)
    return render_list(
        cases,
        q,
        matches=matches,
        status=chosen,
        sort=order,
        priority=rank,
        total=total,
        open_id=open,
        undo=undo,
        was=was if was in ("open", "waiting", "closed") else "",
        undo_note=undo_note,
        note_was=note_was if note_was in ("open", "waiting", "closed") else "",
    )


@app.get("/new", response_class=HTMLResponse)
def new_case_page():
    return render_new()


@app.post("/cases/form", response_class=HTMLResponse)
def create_case_form(
    title: str = Form(""),
    summary: str = Form(""),
    priority: str = Form("normal"),
):
    try:
        create_case(CaseIn(title=title, summary=summary, priority=priority))
    except ValidationError as exc:
        return HTMLResponse(
            render_new(title=title, summary=summary, priority=priority, errors=_errors(exc)),
            status_code=422,
        )
    return RedirectResponse("/", status_code=303)


def _errors(exc: ValidationError) -> dict[str, str]:
    messages = {
        "title": "Write a title.",
        "summary": "Write what happened.",
        "body": "Write a note.",
        "status": "Choose a status.",
        "priority": "Choose a priority.",
    }
    found: dict[str, str] = {}
    for item in exc.errors():
        name = str(item["loc"][-1]) if item["loc"] else ""
        if name in messages:
            found[name] = messages[name]
    return found


def _return_to_case(back: str, case_id: int, status: str, priority: str = "") -> str:
    back = safe_back(back, "/")
    query = dict(parse_qsl(urlsplit(back).query))
    chosen = query.get("status", "")
    if chosen not in ("", status):
        chosen = ""
    rank = query.get("priority", "")
    if rank not in ("low", "normal", "high"):
        rank = ""
    if priority and rank and rank != priority:
        rank = ""
    return list_url(
        q=query.get("q", ""),
        status=chosen if chosen in ("open", "waiting", "closed") else "",
        sort="new" if query.get("sort") == "new" else "status",
        priority=rank,
        open_id=case_id,
    )


def _edit_url(case_id: int, back: str, **extra: int) -> str:
    params: dict[str, str | int] = {"back": safe_back(back, "/")}
    params.update(extra)
    return f"/cases/{case_id}/edit?{urlencode(params)}"


@app.get("/cases/{case_id}/edit", response_class=HTMLResponse)
def edit_case_page(case_id: int, saved: int = 0, noted: int = 0, back: str = "/"):
    message = "Saved." if saved else "Note saved." if noted else ""
    return render_edit(get_case(case_id), ok=message, back=safe_back(back, "/"))


@app.post("/cases/{case_id}/edit", response_class=HTMLResponse)
def save_case_form(
    case_id: int,
    request: Request,
    title: str = Form(""),
    summary: str = Form(""),
    status: str = Form(""),
    priority: str = Form(""),
    back: str = Form("/"),
):
    back = safe_back(back, "/")
    inline = request.headers.get("x-save") == "1"
    if inline and not status and not priority:
        try:
            cleaned = CaseIn(title=title, summary=summary)
        except ValidationError as exc:
            return JSONResponse(
                {"ok": False, "case_id": case_id, "errors": _errors(exc)},
                status_code=422,
            )
        with db() as conn:
            _case_or_404(conn, case_id)
            row = conn.execute(
                """
                UPDATE cases
                SET title = %s, summary = %s
                WHERE id = %s
                RETURNING id, title, summary, status, priority
                """,
                (cleaned.title, cleaned.summary, case_id),
            ).fetchone()
        return JSONResponse(
            {
                "ok": True,
                "case_id": case_id,
                "note_id": None,
                "title": row["title"],
                "summary": row["summary"],
                "status": row["status"],
                "priority": row["priority"],
                "body": None,
                "undo": None,
            }
        )
    try:
        update_case(
            case_id,
            CaseUpdate(title=title, summary=summary, status=status, priority=priority),
        )
    except ValidationError as exc:
        if inline:
            return JSONResponse(
                {"ok": False, "case_id": case_id, "errors": _errors(exc)},
                status_code=422,
            )
        return HTMLResponse(
            render_edit(
                get_case(case_id),
                errors=_errors(exc),
                values={"title": title, "summary": summary, "status": status, "priority": priority},
                back=back,
            ),
            status_code=422,
        )
    return RedirectResponse(_return_to_case(back, case_id, status, priority), status_code=303)


@app.post("/cases/{case_id}/notes/form", response_class=HTMLResponse)
def add_note_form(case_id: int, body: str = Form(""), back: str = Form("/")):
    back = safe_back(back, "/")
    try:
        add_note(case_id, NoteIn(body=body))
    except ValidationError as exc:
        return HTMLResponse(
            render_edit(get_case(case_id), errors=_errors(exc), back=back, note_body=body),
            status_code=422,
        )
    return RedirectResponse(_edit_url(case_id, back, noted=1), status_code=303)


@app.post("/cases/{case_id}/notes/{note_id}")
def save_note_form(
    request: Request,
    case_id: int,
    note_id: int,
    body: str = Form(""),
    return_to: str = Form("/"),
):
    return_to = safe_back(return_to, f"/cases/{case_id}/edit")
    try:
        saved = update_note(case_id, note_id, NoteIn(body=body))
    except ValidationError:
        if request.headers.get("x-save") == "1":
            return JSONResponse(
                {"ok": False, "error": "Write a note.", "note_id": note_id},
                status_code=422,
            )
        case = get_case(case_id)
        parts = urlsplit(return_to)
        back = "/"
        if parts.path == f"/cases/{case_id}/edit":
            back = safe_back(dict(parse_qsl(parts.query)).get("back", "/"), "/")
        return HTMLResponse(
            render_edit(
                case,
                back=back,
                note_draft={"id": note_id, "body": body, "error": "Write a note."},
            ),
            status_code=422,
        )
    if request.headers.get("x-save") == "1":
        return {
            "ok": True,
            "case_id": case_id,
            "note_id": note_id,
            "body": saved["body"],
            "status": None,
            "priority": None,
            "undo": None,
        }
    return RedirectResponse(return_to, status_code=303)


@app.get("/cases/{case_id}/delete", response_class=HTMLResponse)
def delete_case_page(case_id: int, back: str = "/"):
    get_case(case_id)
    return render_confirm(
        "Delete this case?",
        "The notes on it go too.",
        f"/cases/{case_id}/delete",
        safe_back(back, "/"),
    )


@app.post("/cases/{case_id}/delete")
def delete_case_form(case_id: int):
    delete_case(case_id)
    return RedirectResponse("/", status_code=303)


@app.get("/cases/{case_id}/notes/{note_id}/delete", response_class=HTMLResponse)
def delete_note_page(case_id: int, note_id: int, back: str = "/"):
    case = get_case(case_id)
    if not any(note["id"] == note_id for note in case["notes"]):
        raise HTTPException(status_code=404, detail="Note not found")
    back = safe_back(back, "/")
    return render_confirm(
        "Delete this note?",
        "This note will be removed.",
        f"/cases/{case_id}/notes/{note_id}/delete",
        _edit_url(case_id, back),
        carry=back,
    )


@app.post("/cases/{case_id}/notes/{note_id}/delete")
def delete_note_form(case_id: int, note_id: int, back: str = Form("/")):
    delete_note(case_id, note_id)
    return RedirectResponse(_edit_url(case_id, back), status_code=303)


def _inline(request: Request, payload: dict, redirect: RedirectResponse):
    if request.headers.get("x-save") == "1":
        return payload
    return redirect


def _back_to_list(
    q: str,
    filter_value: str,
    sort: str,
    open_id: int,
    undo: int = 0,
    was: str = "",
    undo_note: int = 0,
    note_was: str = "",
    priority: str = "",
):
    return RedirectResponse(
        list_url(
            q=q,
            status=filter_value if filter_value in ("open", "waiting", "closed") else "",
            sort="new" if sort == "new" else "status",
            priority=priority if priority in ("low", "normal", "high") else "",
            open_id=open_id,
            undo=undo,
            was=was,
            undo_note=undo_note,
            note_was=note_was,
        ),
        status_code=303,
    )


@app.post("/cases/{case_id}/status")
def set_case_status(
    request: Request,
    case_id: int,
    status: str = Form(""),
    q: str = Form(""),
    filter: str = Form(""),
    sort: str = Form("status"),
    open: int = Form(0),
    priority_filter: str = Form(""),
):
    if status not in ("open", "waiting", "closed"):
        raise HTTPException(status_code=422, detail="Bad status")
    with db() as conn:
        previous = _case_or_404(conn, case_id)["status"]
        conn.execute("UPDATE cases SET status = %s WHERE id = %s", (status, case_id))
    undo = case_id if status == "closed" and previous != "closed" else 0
    return _inline(
        request,
        {
            "ok": True,
            "case_id": case_id,
            "note_id": None,
            "status": status,
            "priority": None,
            "undo": {"status": previous} if undo else None,
        },
        _back_to_list(
            q,
            filter,
            sort,
            open or case_id,
            undo=undo,
            was=previous if undo else "",
            priority=priority_filter,
        ),
    )


@app.post("/cases/{case_id}/priority")
def set_case_priority(
    request: Request,
    case_id: int,
    priority: str = Form(""),
    q: str = Form(""),
    filter: str = Form(""),
    sort: str = Form("status"),
    open: int = Form(0),
    priority_filter: str = Form(""),
):
    if priority not in ("low", "normal", "high"):
        raise HTTPException(status_code=422, detail="Bad priority")
    with db() as conn:
        _case_or_404(conn, case_id)
        conn.execute("UPDATE cases SET priority = %s WHERE id = %s", (priority, case_id))
    kept = priority_filter if priority_filter in ("low", "normal", "high") and priority_filter == priority else ""
    return _inline(
        request,
        {
            "ok": True,
            "case_id": case_id,
            "note_id": None,
            "status": None,
            "priority": priority,
            "undo": None,
        },
        _back_to_list(q, filter, sort, open or case_id, priority=kept),
    )


@app.post("/cases/{case_id}/notes/{note_id}/status")
def set_note_status(
    request: Request,
    case_id: int,
    note_id: int,
    status: str = Form(""),
    q: str = Form(""),
    filter: str = Form(""),
    sort: str = Form("status"),
    open: int = Form(0),
    priority_filter: str = Form(""),
):
    if status not in ("open", "waiting", "closed"):
        raise HTTPException(status_code=422, detail="Bad status")
    with db() as conn:
        _case_or_404(conn, case_id)
        row = conn.execute(
            "SELECT status FROM notes WHERE id = %s AND case_id = %s",
            (note_id, case_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Note not found")
        conn.execute(
            "UPDATE notes SET status = %s WHERE id = %s AND case_id = %s",
            (status, note_id, case_id),
        )
    undo_note = note_id if status == "closed" and row["status"] != "closed" else 0
    return _inline(
        request,
        {
            "ok": True,
            "case_id": case_id,
            "note_id": note_id,
            "status": status,
            "priority": None,
            "undo": {"status": row["status"]} if undo_note else None,
        },
        _back_to_list(
            q,
            filter,
            sort,
            open or case_id,
            undo_note=undo_note,
            note_was=row["status"] if undo_note else "",
            priority=priority_filter,
        ),
    )


@app.get("/health")
def health():
    try:
        with db() as conn:
            conn.execute("SELECT 1")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is not reachable") from exc
    return {"ok": True}


@app.post("/cases", status_code=201)
def create_case(body: CaseIn):
    with db() as conn:
        row = conn.execute(
            """
            INSERT INTO cases (title, language, summary, priority)
            VALUES (%s, %s, %s, %s)
            RETURNING id, title, language, status, priority, summary, created_at
            """,
            (body.title, body.language, body.summary, body.priority),
        ).fetchone()
    return row


def _like(text: str) -> str:
    return f"%{text.strip()}%"


_STATUS_ORDER = "CASE c.status WHEN 'open' THEN 0 WHEN 'waiting' THEN 1 ELSE 2 END"
_PRIORITY_ORDER = "CASE c.priority WHEN 'low' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END"


def _search_clause(q: str) -> tuple[str, tuple[str, ...]]:
    cleaned = q.strip()
    if not cleaned:
        return "", ()
    pattern = _like(cleaned)
    return (
        """(
            c.title ILIKE %s OR c.summary ILIKE %s
            OR EXISTS (
                SELECT 1 FROM notes n
                WHERE n.case_id = c.id AND n.body ILIKE %s
            )
        )""",
        (pattern, pattern, pattern),
    )


def _catalog(status, q: str, sort: str, priority):
    with db() as conn:
        listed = _list_cases(status, q, sort, priority, conn)
        notes = _notes_by_case(conn, [row["id"] for row in listed])
        total = _count_cases(conn)
        matches = _matching_notes(q, status, priority, conn)
    cases = [{**row, "notes": notes.get(row["id"], [])} for row in listed]
    return cases, total, matches


def _notes_by_case(conn, case_ids: list[int]) -> dict[int, list]:
    if not case_ids:
        return {}
    rows = conn.execute(
        """
        SELECT id, case_id, body, status, created_at
        FROM notes
        WHERE case_id = ANY(%s)
        ORDER BY id
        """,
        (case_ids,),
    ).fetchall()
    grouped: dict[int, list] = {}
    for note in rows:
        grouped.setdefault(note["case_id"], []).append(note)
    return grouped


def _matching_notes(q: str, status: str | None, priority: str | None, conn=None):
    cleaned = q.strip()
    if not cleaned:
        return []
    pattern = _like(cleaned)
    filters: list[str] = []
    filter_params: list[str] = []
    if status:
        filters.append("c.status = %s")
        filter_params.append(status)
    if priority:
        filters.append("c.priority = %s")
        filter_params.append(priority)
    extra = (" AND " + " AND ".join(filters)) if filters else ""
    matched = """(
        c.title ILIKE %s OR c.summary ILIKE %s
        OR EXISTS (
            SELECT 1 FROM notes hit
            WHERE hit.case_id = c.id AND hit.body ILIKE %s
        )
    )"""
    params = [pattern, pattern, pattern, *filter_params, pattern, pattern, pattern, *filter_params]
    statement = f"""
            SELECT id, case_id, body, created_at, title, note_id
            FROM (
                SELECT n.id, n.case_id, n.body, n.created_at, c.title, c.priority, n.id AS note_id
                FROM notes n
                JOIN cases c ON c.id = n.case_id
                WHERE {matched}{extra}
                UNION ALL
                SELECT c.id, c.id, c.summary, c.created_at, c.title, c.priority, NULL::integer
                FROM cases c
                WHERE {matched}{extra}
                  AND NOT EXISTS (SELECT 1 FROM notes n WHERE n.case_id = c.id)
            ) found
            ORDER BY CASE priority WHEN 'low' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, id
            """

    def run(connection):
        return connection.execute(statement, tuple(params)).fetchall()

    if conn is not None:
        return run(conn)
    with db() as connection:
        return run(connection)


def _count_cases(conn=None) -> int:
    def run(connection):
        row = connection.execute("SELECT COUNT(*) AS total FROM cases").fetchone()
        return int(row["total"])

    if conn is not None:
        return run(conn)
    with db() as connection:
        return run(connection)


def _list_cases(
    status: Status | None = None,
    q: str = "",
    sort: str = "status",
    priority: Priority | None = None,
    conn=None,
):
    clauses: list[str] = []
    params: list[str] = []
    if status is not None:
        clauses.append("c.status = %s")
        params.append(status)
    if priority is not None:
        clauses.append("c.priority = %s")
        params.append(priority)
    search, search_params = _search_clause(q)
    if search:
        clauses.append(search)
        params.extend(search_params)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order = "c.created_at DESC, c.id DESC" if sort == "new" else f"{_PRIORITY_ORDER}, c.id"
    statement = f"""
            SELECT c.id, c.title, c.language, c.status, c.priority, c.summary, c.created_at,
                   (SELECT COUNT(*) FROM notes n WHERE n.case_id = c.id) AS note_count
            FROM cases c
            {where}
            ORDER BY {order}
            """

    def run(connection):
        return connection.execute(statement, tuple(params)).fetchall()

    if conn is not None:
        return run(conn)
    with db() as connection:
        return run(connection)


@app.get("/cases")
def list_cases(
    status: Status | None = Query(default=None),
    q: str = "",
    sort: str = "",
    priority: Priority | None = Query(default=None),
):
    return _list_cases(status, q, "new" if sort == "new" else "status", priority)


@app.get("/notes")
def list_notes(q: str = ""):
    search, search_params = _search_clause(q)
    where = f"WHERE {search}" if search else ""
    with db() as conn:
        rows = conn.execute(
            f"""
            SELECT n.id, n.case_id, n.body, n.created_at,
                   c.title, c.status, c.language
            FROM notes n
            JOIN cases c ON c.id = n.case_id
            {where}
            ORDER BY {_STATUS_ORDER}, n.id
            """,
            search_params,
        ).fetchall()
    return rows


def _case_or_404(conn, case_id: int):
    row = conn.execute(
        """
        SELECT id, title, language, status, priority, summary, created_at
        FROM cases
        WHERE id = %s
        """,
        (case_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return row


@app.get("/cases/{case_id}")
def get_case(case_id: int):
    with db() as conn:
        case = _case_or_404(conn, case_id)
        notes = conn.execute(
            """
            SELECT id, case_id, body, status, created_at
            FROM notes
            WHERE case_id = %s
            ORDER BY id
            """,
            (case_id,),
        ).fetchall()
    return {**case, "notes": notes}


@app.patch("/cases/{case_id}")
def update_case(case_id: int, body: CaseUpdate):
    with db() as conn:
        _case_or_404(conn, case_id)
        row = conn.execute(
            """
            UPDATE cases
            SET title = %s, language = COALESCE(%s, language), status = %s,
                priority = COALESCE(%s, priority), summary = %s
            WHERE id = %s
            RETURNING id, title, language, status, priority, summary, created_at
            """,
            (body.title, body.language, body.status, body.priority, body.summary, case_id),
        ).fetchone()
    return row


@app.delete("/cases/{case_id}", status_code=204)
def delete_case(case_id: int):
    with db() as conn:
        _case_or_404(conn, case_id)
        conn.execute("DELETE FROM cases WHERE id = %s", (case_id,))


@app.post("/cases/{case_id}/notes", status_code=201)
def add_note(case_id: int, body: NoteIn):
    with db() as conn:
        _case_or_404(conn, case_id)
        note = conn.execute(
            """
            INSERT INTO notes (case_id, body, status)
            VALUES (%s, %s, %s)
            RETURNING id, case_id, body, status, created_at
            """,
            (case_id, body.body, body.status or "open"),
        ).fetchone()
        if body.status is not None:
            conn.execute(
                "UPDATE cases SET status = %s WHERE id = %s",
                (body.status, case_id),
            )
        case = _case_or_404(conn, case_id)
    return {"note": note, "case": case}


def update_note(case_id: int, note_id: int, body: NoteIn):
    with db() as conn:
        _case_or_404(conn, case_id)
        row = conn.execute(
            """
            UPDATE notes
            SET body = %s
            WHERE id = %s AND case_id = %s
            RETURNING id, case_id, body, status, created_at
            """,
            (body.body, note_id, case_id),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Note not found")
    return row


@app.delete("/cases/{case_id}/notes/{note_id}", status_code=204)
def delete_note(case_id: int, note_id: int):
    with db() as conn:
        _case_or_404(conn, case_id)
        deleted = conn.execute(
            """
            DELETE FROM notes
            WHERE id = %s AND case_id = %s
            RETURNING id
            """,
            (note_id, case_id),
        ).fetchone()
        if deleted is None:
            raise HTTPException(status_code=404, detail="Note not found")
