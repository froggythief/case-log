import re
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

ALMATY = timezone(timedelta(hours=5), "Asia/Almaty")
STATUSES = ("open", "waiting", "closed")
PRIORITIES = ("low", "normal", "high")

STYLE = """
:root {
  color-scheme: dark;
  --bg: #12110f;
  --card: #1c1a17;
  --line: #3a342c;
  --text: #f4efe6;
  --muted: #b3aa9e;
  --accent: #e7b15a;
  --ink: #1a140c;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0;
  font: 16px/1.5 "Segoe UI", system-ui, sans-serif;
  color: var(--text);
  background:
    radial-gradient(ellipse 70% 40% at 50% -8%, #3a2e1c 0%, transparent 55%),
    var(--bg);
}
main { max-width: 40rem; margin: 0 auto; padding: 2.5rem 1rem 4rem; }
header { display: flex; gap: 0.75rem; align-items: center; }
header .titles { flex: 1; min-width: 0; }
h1 { margin: 0; font-size: 2rem; letter-spacing: -0.03em; }
h2 { margin: 1.4rem 0 0.2rem; font-size: 1.05rem; }
.icon {
  display: grid; place-items: center; width: 2.4rem; height: 2.4rem;
  border-radius: 999px; text-decoration: none; flex: none;
}
#add { background: var(--accent); color: var(--ink); font-size: 1.6rem; line-height: 1; }
#back { background: transparent; color: var(--accent); font-size: 1.4rem; border: 1px solid var(--line); }
.panel, .list {
  background: var(--card); border: 1px solid var(--line); border-radius: 14px; margin-top: 0.8rem;
}
.panel { padding: 1rem 1.1rem 1.1rem; }
.list { overflow: hidden; }
label { display: block; margin-top: 0.8rem; color: var(--muted); font-size: 0.82rem; }
input, select, textarea, button { font: inherit; color: var(--text); }
input, select, textarea {
  width: 100%; margin-top: 0.3rem; padding: 0.55rem 0.7rem;
  background: #12110f; border: 1px solid var(--line); border-radius: 10px;
  resize: none;
}
input:focus, select:focus, textarea:focus { outline: 2px solid var(--accent); border-color: transparent; }
.search-line { position: relative; margin-top: 0.3rem; }
.search-line input {
  margin-top: 0; padding-left: 2.2rem; padding-right: 2.4rem;
  overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
}
.loupe {
  position: absolute; left: 0.7rem; top: 50%; transform: translateY(-50%);
  color: var(--muted); pointer-events: none;
}
.clear-search {
  position: absolute; right: 0.35rem; top: 50%; transform: translateY(-50%);
  width: 1.7rem; height: 1.7rem;
  display: grid; place-items: center; text-decoration: none;
  color: var(--muted); font-size: 1.15rem; line-height: 1; border-radius: 999px;
}
.clear-search:hover { color: var(--text); background: #2a261f; }
button.save, .panel button[type="submit"] {
  margin-top: 1rem; padding: 0.55rem 1rem; background: var(--accent); color: var(--ink);
  border: 0; border-radius: 999px; font-weight: 650; cursor: pointer;
}
.chip-row { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem; margin-top: 0.7rem; }
.chips { display: flex; flex-wrap: wrap; gap: 0.4rem; }
#priority-filters { margin-left: auto; }
.chips a {
  text-decoration: none; color: var(--muted); border: 1px solid var(--line);
  border-radius: 999px; padding: 0.12rem 0.7rem; font-size: 0.85rem;
}
.chips a.on { color: var(--ink); background: var(--accent); border-color: var(--accent); }
.case {
  border-top: 1px solid var(--line);
  max-height: 80rem; overflow: hidden;
  transition: opacity .2s ease, max-height .24s ease, border-color .2s ease;
}
.case:first-child { border-top: 0; }
.case.is-gone { opacity: 0; max-height: 0; border-top-color: transparent; pointer-events: none; }
.case-head {
  display: flex; gap: 0.45rem; align-items: flex-start; padding: 0.55rem 0.7rem; cursor: pointer;
}
summary.case-head { list-style: none; }
summary.case-head::-webkit-details-marker { display: none; }
.title-block {
  flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; gap: 0.12rem;
}
.case-head h3 {
  width: 100%; margin: 0; font-size: 1rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.head-pills { display: flex; gap: 0.35rem; }
.when { display: block; color: var(--muted); font-size: 0.75rem; }
.arrow { width: 1rem; color: var(--accent); flex: none; }
details[open] .arrow { transform: rotate(90deg); }
.case-actions { display: flex; gap: 0.55rem; align-items: center; flex: none; }
.edit { color: var(--muted); font-size: 0.85rem; text-decoration: none; }
.pill {
  font-size: 0.75rem; padding: 0.12rem 0.55rem; border-radius: 999px;
  border: 1px solid currentColor; flex: none;
}
.pill.open { color: #8fd0a8; background: #17261c; }
.pill.waiting { color: #e7b15a; background: #2c2416; }
.pill.closed { color: #a39c94; background: #262320; }
.pill.low { color: #a39c94; background: #262320; }
.pill.normal { color: #d9d3c8; background: #262320; }
.pill.high { color: #e7a08a; background: #2c1c18; }
button.pill { cursor: pointer; font: inherit; }
.case.is-editing .status-pill, .case.is-editing .priority-pill { display: none; }
.pencil {
  display: grid; place-items: center; padding: 0.1rem; margin: 0;
  border: 0; background: transparent;
  color: var(--muted); cursor: pointer; flex: none; text-decoration: none;
}
.pencil:hover { color: var(--accent); }
summary.pencil { list-style: none; }
summary.pencil::-webkit-details-marker { display: none; }
.crop { display: block; max-width: 14rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
button.crop, button.note-read {
  border: 0; background: transparent; padding: 0; margin: 0;
  font: inherit; color: inherit; text-align: left; cursor: pointer;
}
button.summary-crop { color: var(--muted); }
button.summary-crop:hover, button.note-read:hover { color: var(--text); }
.inline-edit[hidden] { display: none !important; }
.case-fields { display: flex; flex-direction: column; gap: 0.35rem; margin-bottom: 0.55rem; }
.case-fields input, .case-fields textarea { margin-top: 0.25rem; }
.case-preview { display: flex; flex-direction: column; gap: 0.45rem; margin-top: 0.8rem; }
.preview-line { display: flex; gap: 0.45rem; align-items: center; }
.preview-line strong { flex: 1; min-width: 0; font-size: 1.15rem; }
.row-controls { display: flex; flex-direction: column; align-items: flex-start; gap: 0.45rem; margin-bottom: 0.55rem; }
.control-line { display: flex; }
.switch { display: flex; flex-wrap: wrap; gap: 0.3rem; }
.switch button.pill, .switch label.pill { position: relative; cursor: pointer; transition: background-color .16s ease, color .16s ease, opacity .16s ease; }
.switch button.pill:not(.on), .switch label.pill:not(:has(input:checked)) { opacity: 0.45; }
.switch input { position: absolute; opacity: 0; width: 1px; height: 1px; }
form.is-saving { opacity: 0.65; }
.field-error { display: block; margin-top: 0.25rem; color: #e7a08a; font-size: 0.8rem; }
label.bad input, label.bad textarea { border-color: #e7a08a; }
.trash {
  display: grid; place-items: center; padding: 0.1rem; margin: 0;
  border: 0; background: transparent;
  color: #e7a08a; text-decoration: none; flex: none;
}
.trash:hover { color: #f0c2b0; }
.edit-delete { display: flex; justify-content: flex-end; margin-top: 1.4rem; }
.text-window {
  position: fixed; inset: 0; z-index: 30;
  display: grid; place-items: center;
  background: rgba(8, 7, 6, 0.72);
  padding: 1rem;
}
.text-window[hidden] { display: none !important; }
.text-window .sheet {
  width: min(36rem, 100%);
  max-height: min(80vh, 36rem);
  overflow: auto;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 1.1rem 1.15rem 1rem;
}
.text-window .full-text { margin: 0; white-space: pre-wrap; color: var(--text); }
.window-actions { display: flex; justify-content: flex-end; align-items: center; gap: 0.75rem; margin-top: 1rem; }
.text-close {
  border: 0; background: transparent; color: var(--muted);
  font-size: 1.4rem; line-height: 1; cursor: pointer; padding: 0;
}
.text-close:hover { color: var(--text); }
.case-when { margin-left: auto; white-space: nowrap; text-align: right; }
.details { padding: 0 0.9rem 0.9rem 2.7rem; color: var(--muted); }
.details p { margin: 0; }
.notes { list-style: none; margin: 0.4rem 0 0; padding: 0; }
.notes li { padding: 0.35rem 0 0.35rem 0.9rem; position: relative; }
.note-line { display: flex; align-items: center; gap: 0.45rem; }
.note-inplace { flex: 0 1 auto; min-width: 0; display: flex; align-items: center; }
.note-read { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.note-line .note-read { flex: 0 1 14rem; max-width: 14rem; }
.note-write { flex: 1; min-width: 0; margin: 0; padding: 0.15rem 0.45rem; }
.note-line .field-error { display: none; margin: 0; }
.text-window .field-error { display: block; margin-top: 0.45rem; }
.text-window .field-error:empty { display: none; }
.text-window textarea.note-write { display: block; width: 100%; min-height: 10rem; margin: 0; flex: none; resize: none; }
.note-line time { margin-left: auto; white-space: nowrap; }
.stat { margin: 0.85rem 0 0; color: var(--muted); font-size: 0.9rem; }
.matches {
  list-style: none; margin: 0.8rem 0 0; padding: 0;
  background: var(--card); border: 1px solid var(--line); border-radius: 14px; overflow: hidden;
}
.matches a {
  display: flex; gap: 0.6rem; align-items: center; padding: 0.55rem 0.8rem;
  text-decoration: none; color: var(--text); border-top: 1px solid var(--line);
}
.matches li:first-child a { border-top: 0; }
.matches .note-read { flex: 1; }
.match-title {
  color: var(--muted); font-size: 0.8rem; flex: none; max-width: 38%;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.matches time { margin-left: auto; color: var(--muted); font-size: 0.75rem; white-space: nowrap; }
.case-head { align-items: center; }
.notes li::before {
  content: ""; position: absolute; left: 0; top: 0.85rem; width: 0.35rem; height: 0.35rem;
  border-radius: 99px; background: #5c564e;
}
a.delete-note, a.delete-case, button.delete-case {
  margin: 0; padding: 0.1rem 0.5rem; background: transparent; color: #e7a08a;
  border: 1px solid #5c4038; border-radius: 999px; font-size: 0.75rem;
  text-decoration: none; cursor: pointer; flex: none;
}
.choices { display: flex; flex-wrap: wrap; gap: 0.35rem; margin-top: 0.45rem; }
.choices button, .undo-line button {
  margin: 0; padding: 0.12rem 0.6rem; border-radius: 999px; cursor: pointer;
  border: 1px solid var(--line); background: transparent; color: var(--muted); font-size: 0.75rem;
}
.choices button.on { color: var(--ink); background: var(--accent); border-color: var(--accent); }
.choices button.close { color: #e7a08a; border-color: #5c4038; }
.choices button.close.on { color: var(--ink); background: #e7a08a; border-color: #e7a08a; }
.field-label { display: block; margin-top: 0.7rem; color: var(--muted); font-size: 0.75rem; }
mark { background: #e7b15a; color: #1a140c; border-radius: 3px; padding: 0 0.12rem; }
.empty { margin: 0; padding: 0.9rem 1rem; color: var(--muted); }
.undo-line {
  display: flex; gap: 0.6rem; align-items: center; margin: 0.8rem 0 0; color: var(--accent);
  animation: rise .18s ease;
}
@keyframes rise { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: none; } }
.undo-line form { margin: 0; }
#message { min-height: 1.2rem; margin: 0.7rem 0 0; }
#message.ok { color: #8fd0a8; }
#message.bad { color: #e7a08a; }
.confirm { min-height: 70vh; display: grid; place-items: center; }
.confirm-window {
  width: min(22rem, 100%); background: var(--card); border: 1px solid var(--line);
  border-radius: 14px; padding: 1.1rem 1.15rem 1rem;
}
.confirm-window h2 { margin: 0; font-size: 1.15rem; }
.confirm-window p { margin: 0.45rem 0 0; color: var(--muted); }
.confirm-actions { display: flex; justify-content: flex-end; gap: 0.5rem; margin-top: 1rem; align-items: center; }
.confirm-actions a, .confirm-actions button {
  margin: 0; padding: 0.4rem 0.85rem; border-radius: 999px; cursor: pointer;
  font: inherit; text-decoration: none;
}
.confirm-actions a { background: transparent; color: var(--text); border: 1px solid var(--line); }
.confirm-actions button { background: #e7a08a; color: var(--ink); border: 0; font-weight: 650; }
"""


def e(value) -> str:
    return escape("" if value is None else str(value), quote=True)


def when(value) -> str:
    if isinstance(value, str) and value:
        text = value.replace("Z", "+00:00")
        try:
            value = datetime.fromisoformat(text)
        except ValueError:
            return ""
    if not isinstance(value, datetime):
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(ALMATY).strftime("%-d %b, %H:%M")


def highlight(text, q: str) -> str:
    shown = escape("" if text is None else str(text))
    needle = q.strip()
    if not needle:
        return shown
    pattern = re.compile(re.escape(escape(needle)), re.IGNORECASE)
    return pattern.sub(r"<mark>\g<0></mark>", shown)


def list_url(
    *,
    q: str = "",
    status: str = "",
    sort: str = "status",
    priority: str = "",
    open_id: int = 0,
    undo: int = 0,
    was: str = "",
    undo_note: int = 0,
    note_was: str = "",
) -> str:
    params: dict[str, str] = {}
    if q.strip():
        params["q"] = q
    if status in STATUSES:
        params["status"] = status
    if priority in PRIORITIES:
        params["priority"] = priority
    if sort == "new":
        params["sort"] = "new"
    if open_id:
        params["open"] = str(open_id)
    if undo and was in STATUSES:
        params["undo"] = str(undo)
        params["was"] = was
    if undo_note and note_was in STATUSES:
        params["undo_note"] = str(undo_note)
        params["note_was"] = note_was
    if not params:
        return "/"
    return "/?" + urlencode(params)


def _safe_list_query(query: str) -> bool:
    for key, val in parse_qsl(query, keep_blank_values=True):
        if key == "q" and len(val) <= 200:
            continue
        if key == "status" and val in STATUSES:
            continue
        if key == "sort" and val in {"status", "new"}:
            continue
        if key == "priority" and val in PRIORITIES:
            continue
        if key in {"open", "undo", "undo_note"} and val.isdigit():
            continue
        if key in {"was", "note_was"} and val in STATUSES:
            continue
        return False
    return True


def _list_back(value: str) -> str | None:
    parts = urlsplit(value.strip())
    if parts.scheme or parts.netloc or parts.path != "/" or not _safe_list_query(parts.query):
        return None
    return "/" if not parts.query else f"/?{parts.query}"


def safe_back(value: str, fallback: str) -> str:
    listed = _list_back(value)
    if listed is not None:
        return listed
    parts = urlsplit(value.strip())
    if parts.scheme or parts.netloc:
        return fallback
    segments = parts.path.split("/")
    if len(segments) == 4 and segments[1] == "cases" and segments[2].isdigit() and segments[3] == "edit":
        items = parse_qsl(parts.query, keep_blank_values=True)
        if not items:
            return parts.path
        if len(items) == 1 and items[0][0] == "back" and _list_back(items[0][1]) is not None:
            return f"{parts.path}?back={quote(items[0][1], safe='')}"
    return fallback


def _with_back(path: str, back: str) -> str:
    return f"{path}?back={quote(back, safe='')}"


def _stamp(value) -> str:
    if not isinstance(value, datetime):
        return "0"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return str(int(value.timestamp()))


def _shell(heading: str, body: str, *, back: str | None, extra: str = "") -> str:
    back_link = f'<a id="back" class="icon" href="{e(back)}" aria-label="Back">←</a>' if back else ""
    add_link = "" if back else '<a id="add" class="icon" href="/new" aria-label="Add case">+</a>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{e(heading)}</title>
  <style>{STYLE}</style>
</head>
<body>
  <main>
    <header>
      {back_link}
      <div class="titles"><h1>{e(heading)}</h1></div>
      {add_link}
    </header>
    {body}
  </main>
  {extra}
</body>
</html>
"""


def _message(text: str, kind: str) -> str:
    if not text:
        return '<p id="message"></p>'
    return f'<p id="message" class="{e(kind)}">{e(text)}</p>'


def _count(notes: list) -> str:
    count = len(notes)
    return "1 note" if count == 1 else f"{count} notes"


def _hidden(q: str, status: str, sort: str, open_id: int, priority: str = "") -> str:
    return (
        f'<input type="hidden" name="q" value="{e(q)}" />'
        f'<input type="hidden" name="filter" value="{e(status)}" />'
        f'<input type="hidden" name="priority_filter" value="{e(priority)}" />'
        f'<input type="hidden" name="sort" value="{e(sort)}" />'
        f'<input type="hidden" name="open" value="{open_id}" />'
    )


def _switch(action: str, hidden: str, current: str, field: str, options: list[tuple[str, str]]) -> str:
    buttons = []
    for value, label in options:
        chosen = " on" if value == current else ""
        buttons.append(
            f'<button type="submit" name="{field}" value="{e(value)}" class="pill {e(value)}{chosen}">{e(label)}</button>'
        )
    return (
        f'<form class="switch" data-field="{e(field)}" action="{e(action)}" method="post">'
        f"{hidden}{''.join(buttons)}</form>"
    )


LOUPE = (
    '<svg class="loupe" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">'
    '<circle cx="10.5" cy="10.5" r="6.25" fill="none" stroke="currentColor" stroke-width="2"/>'
    '<path d="M15.2 15.2 L20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>'
    "</svg>"
)


TRASH = (
    '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">'
    '<path fill="currentColor" d="M9 3h6l1 2h5v2H3V5h5l1-2zm-2 6h2v10H7V9zm4 0h2v10h-2V9zm4 0h2v10h-2V9z"/>'
    "</svg>"
)


PENCIL = (
    '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">'
    '<path fill="currentColor" d="M3 17.25V21h3.75L17.81 9.94l-3.75-3.75L3 17.25z'
    "M20.71 7.04a1 1 0 0 0 0-1.41l-2.34-2.34a1 1 0 0 0-1.41 0l-1.83 1.83 3.75 3.75 1.83-1.83z\"/>"
    "</svg>"
)


def _field_error(text: str) -> str:
    if not text:
        return ""
    return f'<span class="field-error">{e(text)}</span>'


def _pill_radios(name: str, current: str, options: tuple[str, ...] | list[str]) -> str:
    items = []
    for value in options:
        checked = " checked" if value == current else ""
        items.append(
            f'<label class="pill {e(value)}">'
            f'<input type="radio" name="{e(name)}" value="{e(value)}"{checked}>'
            f"{e(value)}</label>"
        )
    return f'<div class="switch">{"".join(items)}</div>'


def _text_window(window_id: str, text_html: str, trash_href: str = "", full_attr: str = "") -> str:
    trash = (
        f'<a class="trash" href="{e(trash_href)}" aria-label="Delete">{TRASH}</a>' if trash_href else ""
    )
    return (
        f'<div class="text-window" id="{e(window_id)}" hidden>'
        f'<div class="sheet" role="dialog" aria-label="Text">'
        f'<p class="full-text"{full_attr}>{text_html}</p>'
        f'<div class="window-actions">{trash}'
        f'<button type="button" class="text-close" aria-label="Close">×</button>'
        "</div></div></div>"
    )


def _note_form(
    case_id: int,
    note: dict,
    return_to: str,
    q: str,
    draft: str | None,
    error: str,
    trash_href: str,
    trash_in_window: bool,
) -> str:
    value = note["body"] if draft is None else draft
    shown = highlight(note["body"], q) if draft is None else e(value)
    opened = "" if error else " hidden"
    trash = (
        f'<a class="trash" href="{e(trash_href)}" aria-label="Delete">{TRASH}</a>' if trash_in_window else ""
    )
    return (
        f'<form class="note-inplace" data-field="body" action="/cases/{case_id}/notes/{note["id"]}" method="post">'
        f'<input type="hidden" name="return_to" value="{e(return_to)}" />'
        f'<button type="button" class="text-open note-read" data-window="note-text-{note["id"]}" data-note-text="{note["id"]}">{shown}</button>'
        f'<div class="text-window" id="note-text-{note["id"]}"{opened}>'
        f'<div class="sheet" role="dialog" aria-label="Text">'
        f'<textarea class="note-write" name="body" data-note-full="{note["id"]}">{e(value)}</textarea>'
        f"{_field_error(error) or '<span class=\"field-error\"></span>'}"
        f'<div class="window-actions">{trash}'
        f'<button type="button" class="text-close" aria-label="Close">×</button>'
        "</div></div></div>"
        '<button type="submit" hidden>Save</button>'
        "</form>"
    )


def _notes(
    case_id: int,
    notes: list[dict],
    q: str,
    back: str,
    *,
    controls: bool,
    status: str,
    sort: str,
    return_to: str,
    note_draft: dict | None = None,
    trash_in_window: bool = False,
) -> str:
    del controls, status, sort
    note_draft = note_draft or {}
    if not notes:
        return "<ul class=\"notes\"><li><div class=\"note-line\"><span>No notes.</span></div></li></ul>"
    rows = []
    for note in notes:
        href = _with_back(f"/cases/{case_id}/notes/{note['id']}/delete", back)
        draft = note_draft.get("body") if note_draft.get("id") == note["id"] else None
        error = note_draft.get("error", "") if note_draft.get("id") == note["id"] else ""
        editing = " is-editing" if error else ""
        line_trash = "" if trash_in_window else f'<a class="trash" href="{e(href)}" aria-label="Delete">{TRASH}</a>'
        rows.append(
            "<li>"
            f'<div class="note-line{editing}" id="note-{note["id"]}">'
            f"{_note_form(case_id, note, return_to, q, draft, error, href, trash_in_window)}"
            f'<button type="button" class="pencil note-pencil" aria-label="Edit">{PENCIL}</button>'
            f"{line_trash}"
            f'<time class="when">{e(when(note["created_at"]))}</time>'
            "</div>"
            "</li>"
        )
    return '<ul class="notes">' + "".join(rows) + "</ul>"


def _chips(q: str, status: str, sort: str, priority: str) -> str:
    filters = [("", "All")] + [(name, name) for name in STATUSES]
    filter_links = []
    for value, label in filters:
        href = list_url(q=q, status=value, sort=sort, priority=priority)
        chosen = " on" if value == status else ""
        filter_links.append(f'<a class="{chosen}" href="{e(href)}">{e(label)}</a>')
    rank_links = []
    for name in PRIORITIES:
        href = list_url(q=q, status=status, sort=sort, priority="" if name == priority else name)
        chosen = " on" if name == priority else ""
        rank_links.append(f'<a class="{chosen}" href="{e(href)}">{e(name)}</a>')
    return (
        '<div class="chip-row">'
        f'<div class="chips" id="status-filters">{"".join(filter_links)}</div>'
        f'<div class="chips" id="priority-filters">{"".join(rank_links)}</div>'
        "</div>"
    )


def _undo(q: str, status: str, sort: str, open_id: int, undo: int, was: str, undo_note: int, note_was: str, priority: str = "") -> str:
    hidden = _hidden(q, status, sort, open_id or undo, priority)
    if undo and was in STATUSES:
        return (
            '<div class="undo-line">Case closed. '
            f'<form class="undo-form" data-field="status" action="/cases/{undo}/status" method="post">{hidden}'
            f'<input type="hidden" name="status" value="{e(was)}" />'
            '<button type="submit">Undo</button></form></div>'
        )
    if undo_note and note_was in STATUSES and open_id:
        return (
            '<div class="undo-line">Note closed. '
            f'<form class="undo-form" data-field="status" action="/cases/{open_id}/notes/{undo_note}/status" method="post">{hidden}'
            f'<input type="hidden" name="status" value="{e(note_was)}" />'
            '<button type="submit">Undo</button></form></div>'
        )
    return ""


def _tally(shown: int, total: int) -> str:
    owned = "case" if total == 1 else "cases"
    if shown == total:
        return f"{total} {owned}"
    visible = "case" if shown == 1 else "cases"
    return f"{shown} {visible} of {total}"


def _empty(q: str, status: str, priority: str = "") -> str:
    if q.strip():
        text = "Nothing matches this search."
    elif status == "open":
        text = "No open cases."
    elif status == "waiting":
        text = "No waiting cases."
    elif status == "closed":
        text = "No closed cases."
    elif priority == "low":
        text = "No low cases."
    elif priority == "normal":
        text = "No normal cases."
    elif priority == "high":
        text = "No high cases."
    else:
        text = "No cases."
    return f'<p class="empty">{e(text)}</p>'


SAVE_SCRIPT = """
<script>
(function () {
  function rowFor(id) {
    return document.querySelector('.case[data-id="' + id + '"]');
  }

  function select(form, value) {
    if (!form) return;
    form.querySelectorAll("button").forEach(function (button) {
      button.classList.toggle("on", button.value === value);
    });
  }

  function pill(row, kind, value) {
    var node = row.querySelector("." + kind + "-pill");
    if (!node) return;
    node.className = "pill " + kind + "-pill " + value;
    node.textContent = value;
  }

  function showUndo(data, form) {
    var slot = document.getElementById("undo");
    if (!slot) return;
    slot.replaceChildren();
    if (!data.undo || !data.undo.status) return;
    var line = document.createElement("div");
    line.className = "undo-line";
    line.append(data.note_id ? "Note closed. " : "Case closed. ");
    var undoForm = document.createElement("form");
    undoForm.className = "undo-form";
    undoForm.method = "post";
    undoForm.dataset.field = "status";
    undoForm.action = data.note_id
      ? "/cases/" + data.case_id + "/notes/" + data.note_id + "/status"
      : "/cases/" + data.case_id + "/status";
    form.querySelectorAll('input[type="hidden"]').forEach(function (input) {
      if (input.name === "status" || input.name === "priority") return;
      undoForm.appendChild(input.cloneNode(true));
    });
    var status = document.createElement("input");
    status.type = "hidden";
    status.name = "status";
    status.value = data.undo.status;
    var button = document.createElement("button");
    button.type = "submit";
    button.textContent = "Undo";
    undoForm.append(status, button);
    line.append(undoForm);
    slot.append(line);
  }

  function apply(data, form) {
    var row = rowFor(data.case_id);
    if (form.dataset.field === "case" && row) {
      if (data.title) {
        var heading = row.querySelector("h3");
        if (heading) heading.textContent = data.title;
      }
      if (data.summary) {
        var crop = row.querySelector(".summary-crop");
        if (crop) {
          crop.hidden = false;
          crop.textContent = data.summary;
        }
        var summaryFull = row.querySelector("[data-summary-full]");
        if (summaryFull) summaryFull.textContent = data.summary;
      }
      var panel = row.querySelector(".inline-edit");
      if (panel) panel.hidden = true;
      row.classList.remove("is-editing");
      return;
    }
    if (data.priority && row) {
      pill(row, "priority", data.priority);
      select(row.querySelector('form[data-field="priority"]'), data.priority);
    }
    if (data.body && data.note_id) {
      var text = document.querySelector('[data-note-text="' + data.note_id + '"]');
      if (text) text.textContent = data.body;
      var noteFull = document.querySelector('[data-note-full="' + data.note_id + '"]');
      if (noteFull) noteFull.value = data.body;
      var line = form.closest(".note-line");
      if (line) {
        line.classList.remove("is-editing");
        var box = line.querySelector(".text-window");
        if (box) box.hidden = true;
      }
    } else if (data.note_id && data.status) {
      select(document.querySelector('form[data-note="' + data.note_id + '"]'), data.status);
    } else if (data.status && row) {
      row.dataset.status = data.status;
      pill(row, "status", data.status);
      select(row.querySelector('form.switch[data-field="status"]'), data.status);
    }
    if (form.dataset.field === "status") showUndo(data, form);
  }

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement) || !form.dataset.field) return;
    event.preventDefault();
    var body = new FormData(form);
    if (event.submitter && event.submitter.name) body.set(event.submitter.name, event.submitter.value);
    form.classList.add("is-saving");
    fetch(form.action, { method: "POST", headers: { "X-Save": "1" }, body: body })
      .then(function (response) {
        return response.json().then(function (data) {
          if (!response.ok) {
            if (data.errors) {
              Object.keys(data.errors).forEach(function (name) {
                var input = form.querySelector('[name="' + name + '"]');
                var slot = input && input.parentElement.querySelector(".field-error");
                if (slot) slot.textContent = data.errors[name];
              });
              return;
            }
            var err = form.querySelector(".field-error");
            if (err) err.textContent = data.error || "Not saved.";
            return;
          }
          form.querySelectorAll(".field-error").forEach(function (slot) { slot.textContent = ""; });
          forget(form);
          apply(data, form);
        });
      })
      .catch(function () {
        var slot = document.getElementById("undo");
        if (slot) slot.textContent = "Not saved.";
      })
      .finally(function () { form.classList.remove("is-saving"); });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey) return;
    var field = event.target;
    if (!field || field.tagName !== "TEXTAREA") return;
    var form = field.closest("#case-form, #note-form, form.case-fields, form[data-field='body']");
    if (!form) return;
    event.preventDefault();
    if (form.requestSubmit) form.requestSubmit();
    else form.submit();
  });

  document.addEventListener("click", function (event) {
    var notePencil = event.target.closest(".note-pencil");
    if (notePencil) {
      event.preventDefault();
      var line = notePencil.closest(".note-line");
      var opener = line && line.querySelector(".text-open");
      var box = opener && document.getElementById(opener.getAttribute("data-window"));
      if (!box) return;
      document.querySelectorAll(".text-window").forEach(function (open) { open.hidden = true; });
      box.hidden = false;
      var area = box.querySelector("textarea");
      if (area) area.focus();
      return;
    }
    var link = event.target.closest("a.pencil");
    if (!link) return;
    event.preventDefault();
    event.stopPropagation();
    window.location.href = link.href;
  }, true);

  document.addEventListener("click", function (event) {
    var pencil = event.target.closest(".pencil");
    if (!pencil || pencil.tagName === "A" || !pencil.closest("summary.case-head, .case-preview")) return;
    event.preventDefault();
    event.stopPropagation();
    var row = pencil.closest("details.case");
    if (row) {
      row.open = true;
      var panel = row.querySelector(".inline-edit");
      var crop = row.querySelector(".summary-crop");
      if (!panel) return;
      var show = panel.hidden;
      panel.hidden = !show;
      row.classList.toggle("is-editing", show);
      if (crop) crop.hidden = show;
      if (show) {
        var title = panel.querySelector("input[name=title]");
        if (title) title.focus();
      }
      return;
    }
    var pageForm = document.querySelector("#case-form");
    var preview = document.querySelector(".case-preview");
    if (!pageForm) return;
    var open = pageForm.hasAttribute("hidden");
    if (open) pageForm.removeAttribute("hidden");
    else pageForm.setAttribute("hidden", "");
    if (preview) preview.hidden = open;
    if (open) {
      var input = pageForm.querySelector("input[name=title]");
      if (input) input.focus();
    }
  });

  var search = document.getElementById("search");
  var matches = document.getElementById("matches");
  if (search && matches) {
    var wait = 0;
    search.addEventListener("input", function () {
      clearTimeout(wait);
      var typed = search.value;
      wait = setTimeout(function () {
        if (!typed.trim()) {
          matches.innerHTML = "";
          return;
        }
        var params = new URLSearchParams(new FormData(search.form));
        params.set("q", typed);
        fetch("/?" + params.toString(), { headers: { "X-Search": "1" } })
          .then(function (response) { return response.text(); })
          .then(function (html) {
            if (search.value === typed) matches.innerHTML = html;
          });
      }, 80);
    });
  }

    var target = null;
  if (location.hash.length > 1) target = document.getElementById(location.hash.slice(1));
  if (target && target.classList.contains("note-line")) {
    var opener = target.querySelector(".text-open");
    var box = opener && document.getElementById(opener.getAttribute("data-window"));
    if (box) {
      box.hidden = false;
      var area = box.querySelector("textarea");
      if (area) area.focus();
    }
  }
  if (!target) target = document.querySelector("details.case[open]");
  if (target && target.scrollIntoView) target.scrollIntoView({ block: "center", behavior: "smooth" });

  document.addEventListener("click", function (event) {
    var opener = event.target.closest(".text-open");
    if (opener) {
      var box = document.getElementById(opener.getAttribute("data-window"));
      document.querySelectorAll(".text-window").forEach(function (open) { open.hidden = true; });
      if (box) box.hidden = false;
      return;
    }
    if (event.target.classList.contains("text-window") || event.target.closest(".text-close")) {
      var open = event.target.closest(".text-window");
      if (open) open.hidden = true;
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape") return;
    document.querySelectorAll(".text-window").forEach(function (open) { open.hidden = true; });
  });

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement) || form.dataset.field) return;
    forget(form);
  }, true);

  rememberWriting();
})();

function writingKey(el) {
  if (!el || (el.name !== "title" && el.name !== "summary" && el.name !== "body")) return "";
  if (el.type === "hidden") return "";
  var form = el.form;
  if (!form) return "";
  var action = form.getAttribute("action") || "";
  if (action === "/cases/form") return "caselog:new:" + el.name;
  var parts = action.split("/").filter(Boolean);
  if (parts[0] !== "cases") return "";
  if (parts.length === 3 && parts[2] === "edit") return "caselog:case:" + parts[1] + ":" + el.name;
  if (parts.length === 4 && parts[2] === "notes" && parts[3] === "form") return "caselog:case:" + parts[1] + ":new-note";
  if (parts.length === 4 && parts[2] === "notes" && el.name === "body") return "caselog:note:" + parts[3];
  return "";
}

function forget(form) {
  if (!form) return;
  form.querySelectorAll("input, textarea").forEach(function (el) {
    var key = writingKey(el);
    if (!key) return;
    try { localStorage.removeItem(key); } catch (err) {}
  });
}

function rememberWriting() {
  document.querySelectorAll("input, textarea").forEach(function (el) {
    var key = writingKey(el);
    if (!key) return;
    try {
      var saved = localStorage.getItem(key);
      if (saved !== null && saved !== el.value) {
        el.value = saved;
        var preview = el.form && el.form.querySelector(".note-read");
        if (preview) preview.textContent = saved;
      }
    } catch (err) {}
    el.addEventListener("input", function () {
      try {
        if (el.value) localStorage.setItem(key, el.value);
        else localStorage.removeItem(key);
      } catch (err) {}
      var preview = el.form && el.form.querySelector(".note-read");
      if (preview && el.name === "body") preview.textContent = el.value;
    });
  });
}
</script>
"""


def _match_list(notes: list[dict], q: str, status: str, sort: str, priority: str) -> str:
    if not q.strip():
        return ""
    if not notes:
        return '<p class="empty matches-empty">No notes match.</p>'
    rows = []
    for note in notes:
        note_id = note.get("note_id")
        back = list_url(q=q, status=status, sort=sort, priority=priority)
        href = _with_back(f"/cases/{int(note['case_id'])}/edit", back)
        if note_id:
            href += f"#note-{int(note_id)}"
        rows.append(
            "<li>"
            f'<a href="{e(href)}">'
            f'<span class="note-read">{highlight(note["body"], q)}</span>'
            f'<span class="match-title">{highlight(note["title"], q)}</span>'
            f'<time class="when">{e(when(note["created_at"]))}</time>'
            "</a></li>"
        )
    return '<ul class="matches">' + "".join(rows) + "</ul>"


def render_list(
    cases: list[dict],
    q: str,
    *,
    matches: list[dict] | None = None,
    status: str = "",
    sort: str = "status",
    priority: str = "",
    open_id: int = 0,
    undo: int = 0,
    was: str = "",
    undo_note: int = 0,
    note_was: str = "",
    total: int = 0,
) -> str:
    picked = priority if priority in PRIORITIES else ""
    if not cases:
        rows = _empty(q, status, picked)
    else:
        blocks = []
        for case in cases:
            case_status = e(case["status"])
            case_priority = e(case.get("priority") or "normal")
            opened = " open" if case["id"] == open_id else ""
            back = list_url(q=q, status=status, sort=sort, priority=picked, open_id=case["id"])
            edit = _with_back(f"/cases/{case['id']}/edit", back)
            delete = _with_back(f"/cases/{case['id']}/delete", back)
            hidden = _hidden(q, status, sort, case["id"], picked)
            status_switch = _switch(
                f"/cases/{case['id']}/status",
                hidden,
                case["status"],
                "status",
                [("open", "open"), ("waiting", "waiting"), ("closed", "closed")],
            )
            priority_switch = _switch(
                f"/cases/{case['id']}/priority",
                hidden,
                case.get("priority") or "normal",
                "priority",
                [(name, name) for name in PRIORITIES],
            )
            blocks.append(
                f"""<details class="case" id="case-{case["id"]}" data-id="{case["id"]}" data-status="{case_status}" data-created="{_stamp(case["created_at"])}"{opened}>
<summary class="case-head">
  <span class="arrow" aria-hidden="true">▸</span>
  <span class="title-block">
    <h3>{highlight(case["title"], q)}</h3>
    <span class="head-pills">
      <span class="pill status-pill {case_status}">{case_status}</span>
      <span class="pill priority-pill {case_priority}">{case_priority}</span>
    </span>
  </span>
  <time class="when case-when">{e(when(case["created_at"]))} · {e(_count(case["notes"]))}</time>
  <span class="case-actions">
    <a class="pencil" href="{edit}" aria-label="Edit">{PENCIL}</a>
    <a class="trash" href="{delete}" aria-label="Delete">{TRASH}</a>
  </span>
</summary>
<div class="details">
  <button type="button" class="text-open summary-crop crop" data-window="case-text-{case["id"]}">{highlight(case["summary"], q)}</button>
  {_text_window(f"case-text-{case['id']}", highlight(case["summary"], q), "", " data-summary-full")}
  <div class="row-controls">
    <div class="control-line">{status_switch}</div>
    <div class="control-line">{priority_switch}</div>
  </div>
  {_notes(case["id"], case["notes"], q, back, controls=False, status=status, sort=sort, return_to=back)}
</div>
</details>"""
            )
        rows = '<div class="list">' + "".join(blocks) + "</div>"
    clear = list_url(q="", status=status, sort=sort, priority=picked)
    body = f"""
<p class="stat">{e(_tally(len(cases), total))}</p>
<form id="search-form" class="panel" action="/" method="get">
  <div class="search-line">
    {LOUPE}
    <input id="search" name="q" value="{e(q)}" aria-label="Search" />
    <a class="clear-search" href="{e(clear)}" aria-label="Clear search">×</a>
  </div>
  {_chips(q, status, sort, picked)}
  <input type="hidden" name="status" value="{e(status)}" />
  <input type="hidden" name="priority" value="{e(picked)}" />
  <input type="hidden" name="sort" value="{e(sort if sort == "new" else "")}" />
</form>
<div id="matches">{"" if open_id else _match_list(matches or [], q, status, sort, picked)}</div>
<div id="undo">{_undo(q, status, sort, open_id, undo, was, undo_note, note_was, picked)}</div>
{rows}"""
    return _shell("Catalog", body, back=None, extra=SAVE_SCRIPT)


def render_new(
    title: str = "",
    summary: str = "",
    priority: str = "normal",
    errors: dict | None = None,
) -> str:
    errors = errors or {}
    title_class = "bad" if errors.get("title") else ""
    summary_class = "bad" if errors.get("summary") else ""
    body = f"""
<form id="case-form" class="panel" action="/cases/form" method="post">
  <label class="{title_class}">Title <input name="title" value="{e(title)}" />{_field_error(errors.get("title", ""))}</label>
  <div class="control-line">{_pill_radios("priority", priority, PRIORITIES)}</div>
  {_field_error(errors.get("priority", ""))}
  <label class="{summary_class}">What happened <textarea name="summary" rows="4">{e(summary)}</textarea>{_field_error(errors.get("summary", ""))}</label>
  <button class="save" type="submit">Add case</button>
</form>"""
    return _shell("New case", body, back="/", extra=SAVE_SCRIPT)


def render_edit(
    case: dict,
    *,
    ok: str = "",
    errors: dict | None = None,
    values: dict | None = None,
    back: str = "/",
    note_draft: dict | None = None,
    note_body: str = "",
) -> str:
    errors = errors or {}
    values = values or {}
    title = values.get("title", case["title"])
    summary = values.get("summary", case["summary"])
    status = values.get("status", case["status"])
    priority = values.get("priority", case.get("priority") or "normal")
    here = _with_back(f"/cases/{case['id']}/edit", back)
    notes = _notes(
        case["id"],
        case["notes"],
        "",
        back,
        controls=False,
        status="",
        sort="status",
        return_to=here,
        note_draft=note_draft,
        trash_in_window=True,
    )
    title_class = "bad" if errors.get("title") else ""
    summary_class = "bad" if errors.get("summary") else ""
    note_class = "bad" if errors.get("body") else ""
    body = f"""
<form id="case-form" class="panel" action="/cases/{case["id"]}/edit" method="post">
  <input type="hidden" name="back" value="{e(back)}" />
  <label class="{title_class}">Title <input name="title" value="{e(title)}" />{_field_error(errors.get("title", ""))}</label>
  <div class="row-controls">
    <div class="control-line">{_pill_radios("status", status, STATUSES)}</div>
    <div class="control-line">{_pill_radios("priority", priority, PRIORITIES)}</div>
  </div>
  {_field_error(errors.get("status", ""))}
  {_field_error(errors.get("priority", ""))}
  <label class="{summary_class}">What happened <textarea name="summary" rows="4">{e(summary)}</textarea>{_field_error(errors.get("summary", ""))}</label>
  <div class="window-actions">
    <button class="save" type="submit">Save</button>
    <a id="delete-case" class="trash" href="{e(_with_back(f"/cases/{case['id']}/delete", here))}" aria-label="Delete case">{TRASH}</a>
  </div>
  {_message(ok, "ok")}
</form>
<h2>Notes</h2>
{notes}
<form id="note-form" class="panel" action="/cases/{case["id"]}/notes/form" method="post">
  <input type="hidden" name="back" value="{e(back)}" />
  <label class="{note_class}">Note <input name="body" value="{e(note_body)}" placeholder="Write a note" />{_field_error(errors.get("body", ""))}</label>
  <button type="submit">Add note</button>
</form>"""
    return _shell("Edit case", body, back=back, extra=SAVE_SCRIPT)


def render_confirm(title: str, text: str, action: str, back: str, carry: str | None = None) -> str:
    hidden = f'<input type="hidden" name="back" value="{e(carry)}" />' if carry is not None else ""
    body = f"""
<div class="confirm">
  <div class="confirm-window">
    <h2>{e(title)}</h2>
    <p>{e(text)}</p>
    <form class="confirm-actions" action="{e(action)}" method="post">
      {hidden}
      <a href="{e(back)}">Cancel</a>
      <button type="submit">Delete</button>
    </form>
  </div>
</div>"""
    return _shell("Delete", body, back=back)
