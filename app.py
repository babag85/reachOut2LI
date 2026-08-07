from __future__ import annotations

import csv
import html
import io
import sqlite3
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

import pandas as pd

from db import (
    CATEGORIES,
    CONTACT_FIELDS,
    STATUSES,
    add_contact,
    all_contacts,
    delete_contact,
    get_contact,
    init_db,
    list_contacts,
    save_messages,
    update_contact_score,
    update_status,
)
from exports import to_csv_bytes, to_xlsx_bytes
from messages import generate_messages
from scoring import score_contact


HOST = "127.0.0.1"
PORT = 8501


def esc(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def option_tags(options: list[str], selected: str = "", include_all: bool = False) -> str:
    tags = ['<option value="">All</option>'] if include_all else []
    for option in options:
        attr = " selected" if option == selected else ""
        tags.append(f'<option value="{esc(option)}"{attr}>{esc(option)}</option>')
    return "\n".join(tags)


def redirect(location: str = "/") -> tuple[int, dict[str, str], bytes]:
    return 303, {"Location": location}, b""


def form_value(fields: dict[str, Any], name: str) -> str:
    value = fields.get(name, "")
    if isinstance(value, list):
        return str(value[0] if value else "")
    return str(value or "")


def parse_post(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    content_type = handler.headers.get("Content-Type", "")
    content_length = int(handler.headers.get("Content-Length", "0"))
    body = handler.rfile.read(content_length)

    if content_type.startswith("multipart/form-data"):
        import cgi

        env = {
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": content_type,
            "CONTENT_LENGTH": str(content_length),
        }
        form = cgi.FieldStorage(fp=io.BytesIO(body), environ=env, keep_blank_values=True)
        fields: dict[str, Any] = {}
        for key in form:
            item = form[key]
            if isinstance(item, list):
                fields[key] = item
            elif item.filename:
                fields[key] = {
                    "filename": item.filename,
                    "content": item.file.read(),
                }
            else:
                fields[key] = item.value
        return fields

    decoded = body.decode("utf-8", errors="replace")
    return {key: values[0] if values else "" for key, values in parse_qs(decoded, keep_blank_values=True).items()}


def contact_from_fields(fields: dict[str, Any]) -> dict[str, str]:
    return {field: form_value(fields, field).strip() for field in CONTACT_FIELDS}


def import_rows(file_info: dict[str, Any]) -> int:
    filename = str(file_info.get("filename", "") or "").lower()
    content = file_info.get("content", b"")
    if not content:
        return 0

    if filename.endswith(".xlsx") or filename.endswith(".xls"):
        df = pd.read_excel(io.BytesIO(content)).fillna("")
    else:
        text = content.decode("utf-8-sig", errors="replace")
        df = pd.read_csv(io.StringIO(text)).fillna("")

    normalized_columns = {str(column).strip().lower(): column for column in df.columns}
    created = 0
    for _, row in df.iterrows():
        contact = {}
        for field in CONTACT_FIELDS:
            source_column = normalized_columns.get(field)
            contact[field] = "" if source_column is None else str(row[source_column]).strip()
        if not any(contact.values()):
            continue
        score, category, _ = score_contact(contact)
        add_contact(contact, score, category)
        created += 1
    return created


def render_page(message: str = "", status: str = "", category: str = "", query: str = "") -> bytes:
    contacts = list_contacts(status=status, category=category, query=query)
    cards = "\n".join(render_contact_card(dict(contact)) for contact in contacts)
    total = len(all_contacts())
    message_html = f'<div class="notice">{esc(message)}</div>' if message else ""
    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>LinkedIn Outreach Assistant</title>
  <style>
    :root {{
      color-scheme: light;
      --bg: #f7f8fb;
      --surface: #ffffff;
      --ink: #1d2433;
      --muted: #667085;
      --line: #d9deea;
      --accent: #0b6bcb;
      --accent-ink: #ffffff;
      --soft: #eef6ff;
      --good: #1f7a4d;
      --warn: #a05a00;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Arial, Helvetica, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.4;
    }}
    header {{
      background: #ffffff;
      border-bottom: 1px solid var(--line);
      padding: 22px 28px;
      position: sticky;
      top: 0;
      z-index: 3;
    }}
    h1 {{ margin: 0 0 4px; font-size: 24px; }}
    h2 {{ margin: 0 0 14px; font-size: 18px; }}
    p {{ margin: 0; }}
    main {{
      display: grid;
      grid-template-columns: minmax(320px, 410px) minmax(0, 1fr);
      gap: 22px;
      padding: 22px 28px 40px;
    }}
    section, .contact {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 8px;
    }}
    section {{ padding: 18px; margin-bottom: 18px; }}
    label {{ display: block; font-size: 13px; font-weight: 700; margin: 12px 0 5px; }}
    input, select, textarea {{
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 9px 10px;
      font: inherit;
      background: #fff;
    }}
    textarea {{ min-height: 86px; resize: vertical; }}
    button, .button {{
      border: 0;
      border-radius: 6px;
      padding: 9px 12px;
      background: var(--accent);
      color: var(--accent-ink);
      font-weight: 700;
      text-decoration: none;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 38px;
    }}
    .secondary {{ background: #e8edf5; color: var(--ink); }}
    .danger {{ background: #b42318; color: #fff; }}
    .row {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }}
    .filters {{ display: grid; grid-template-columns: 1fr 1fr minmax(180px, 1.2fr) auto; gap: 10px; align-items: end; }}
    .notice {{
      background: #eaf7ef;
      border: 1px solid #b8e0c4;
      color: #155d33;
      border-radius: 8px;
      padding: 10px 12px;
      margin-bottom: 16px;
    }}
    .guardrail {{
      background: #fff8e7;
      border: 1px solid #f1cf86;
      color: #5f3d00;
      border-radius: 8px;
      padding: 12px;
      margin-top: 10px;
      font-size: 14px;
    }}
    .contact {{ padding: 16px; margin-bottom: 14px; }}
    .contact-head {{ display: flex; justify-content: space-between; gap: 12px; align-items: start; }}
    .name {{ font-size: 18px; font-weight: 800; }}
    .meta {{ color: var(--muted); margin-top: 3px; }}
    .pill-row {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: 10px; }}
    .pill {{
      background: var(--soft);
      color: #164a7a;
      border-radius: 999px;
      padding: 4px 9px;
      font-size: 12px;
      font-weight: 700;
    }}
    .score {{ background: #ecfdf3; color: var(--good); }}
    .status {{ background: #f2f4f7; color: #344054; }}
    .messages {{
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }}
    .draft {{
      background: #fbfcff;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px;
      white-space: pre-wrap;
      min-height: 90px;
      font-size: 13px;
    }}
    .draft-title {{ font-weight: 800; margin-bottom: 5px; color: #344054; }}
    .empty {{ padding: 28px; text-align: center; color: var(--muted); }}
    @media (max-width: 980px) {{
      main {{ grid-template-columns: 1fr; padding: 16px; }}
      header {{ padding: 18px 16px; }}
      .filters, .messages {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <header>
    <h1>LinkedIn Outreach Assistant</h1>
    <p>Manual contact scoring, draft preparation, and status tracking. {total} contact{"s" if total != 1 else ""} stored locally.</p>
  </header>
  <main>
    <aside>
      {message_html}
      <section>
        <h2>Add Contact</h2>
        <form method="post" action="/add">
          <div class="row">
            <div><label>First name</label><input name="first_name"></div>
            <div><label>Last name</label><input name="last_name"></div>
          </div>
          <label>Title</label><input name="title">
          <label>Company</label><input name="company">
          <label>LinkedIn URL</label><input name="linkedin_url">
          <div class="row">
            <div><label>Email</label><input name="email"></div>
            <div><label>Location</label><input name="location"></div>
          </div>
          <label>Source</label><input name="source" placeholder="event, referral, search, list">
          <label>Notes</label><textarea name="notes" placeholder="Relevant keywords, reason to contact, shared context"></textarea>
          <div class="actions"><button type="submit">Add and score</button></div>
        </form>
      </section>
      <section>
        <h2>Import CSV/XLSX</h2>
        <form method="post" action="/import" enctype="multipart/form-data">
          <input type="file" name="file" accept=".csv,.xlsx,.xls">
          <div class="actions"><button type="submit">Import contacts</button></div>
        </form>
        <p class="meta">Use columns like first_name, last_name, title, company, linkedin_url, email, location, source, notes.</p>
      </section>
      <section>
        <h2>Export</h2>
        <div class="actions">
          <a class="button secondary" href="/export.csv">Download CSV</a>
          <a class="button secondary" href="/export.xlsx">Download XLSX</a>
        </div>
        <div class="guardrail">This tool only prepares and tracks outreach. It never sends, connects, scrapes, stores LinkedIn credentials, or automates LinkedIn activity.</div>
      </section>
    </aside>
    <div>
      <section>
        <h2>Contacts</h2>
        <form class="filters" method="get" action="/">
          <div><label>Status</label><select name="status">{option_tags(STATUSES, status, include_all=True)}</select></div>
          <div><label>Category</label><select name="category">{option_tags(CATEGORIES, category, include_all=True)}</select></div>
          <div><label>Search</label><input name="query" value="{esc(query)}" placeholder="name, role, company, notes"></div>
          <button type="submit">Filter</button>
        </form>
      </section>
      {cards or '<div class="empty">No contacts yet. Add one manually or import a CSV/XLSX file.</div>'}
    </div>
  </main>
</body>
</html>"""
    return page.encode("utf-8")


def render_contact_card(contact: dict[str, Any]) -> str:
    name = f"{contact.get('first_name', '')} {contact.get('last_name', '')}".strip() or "Unnamed contact"
    title = contact.get("title", "")
    company = contact.get("company", "")
    role = " at ".join([part for part in [title, company] if part])
    link = contact.get("linkedin_url", "")
    link_html = f' · <a href="{esc(link)}" target="_blank" rel="noreferrer">LinkedIn</a>' if link else ""
    messages_html = ""
    if contact.get("connection_message") or contact.get("long_message") or contact.get("follow_up_message"):
        messages_html = f"""
        <div class="messages">
          <div class="draft"><div class="draft-title">Connection</div>{esc(contact.get("connection_message", ""))}</div>
          <div class="draft"><div class="draft-title">Longer Message</div>{esc(contact.get("long_message", ""))}</div>
          <div class="draft"><div class="draft-title">Follow-Up</div>{esc(contact.get("follow_up_message", ""))}</div>
        </div>
        """
    return f"""
    <article class="contact">
      <div class="contact-head">
        <div>
          <div class="name">{esc(name)}</div>
          <div class="meta">{esc(role or "No role yet")}{link_html}</div>
          <div class="meta">{esc(contact.get("location", ""))}</div>
        </div>
        <form method="post" action="/status">
          <input type="hidden" name="id" value="{esc(contact.get("id"))}">
          <select name="status" onchange="this.form.submit()">{option_tags(STATUSES, str(contact.get("status", "")))}</select>
        </form>
      </div>
      <div class="pill-row">
        <span class="pill score">Score {esc(contact.get("relevance_score"))}</span>
        <span class="pill">{esc(contact.get("category"))}</span>
        <span class="pill status">{esc(contact.get("status"))}</span>
      </div>
      <p class="meta" style="margin-top:10px;">{esc(contact.get("notes", ""))}</p>
      {messages_html}
      <div class="actions">
        <form method="post" action="/prepare"><input type="hidden" name="id" value="{esc(contact.get("id"))}"><button type="submit">Prepare messages</button></form>
        <form method="post" action="/rescore"><input type="hidden" name="id" value="{esc(contact.get("id"))}"><button class="secondary" type="submit">Rescore</button></form>
        <form method="post" action="/delete" onsubmit="return confirm('Delete this contact?');"><input type="hidden" name="id" value="{esc(contact.get("id"))}"><button class="danger" type="submit">Delete</button></form>
      </div>
    </article>
    """


def handle_get(path: str, query_params: dict[str, list[str]]) -> tuple[int, dict[str, str], bytes]:
    if path == "/export.csv":
        return 200, {
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": 'attachment; filename="linkedin_outreach_contacts.csv"',
        }, to_csv_bytes(all_contacts())
    if path == "/export.xlsx":
        return 200, {
            "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "Content-Disposition": 'attachment; filename="linkedin_outreach_contacts.xlsx"',
        }, to_xlsx_bytes(all_contacts())

    status = query_params.get("status", [""])[0]
    category = query_params.get("category", [""])[0]
    query = query_params.get("query", [""])[0]
    message = query_params.get("message", [""])[0]
    return 200, {"Content-Type": "text/html; charset=utf-8"}, render_page(message, status, category, query)


def handle_post(path: str, fields: dict[str, Any]) -> tuple[int, dict[str, str], bytes]:
    if path == "/add":
        contact = contact_from_fields(fields)
        score, category, _ = score_contact(contact)
        add_contact(contact, score, category)
        return redirect("/?message=Contact%20added%20and%20scored")

    if path == "/import":
        file_info = fields.get("file", {})
        created = import_rows(file_info if isinstance(file_info, dict) else {})
        return redirect(f"/?message={quote(f'Imported {created} contacts')}")

    if path == "/prepare":
        contact_id = int(form_value(fields, "id"))
        row = get_contact(contact_id)
        if row:
            data = dict(row)
            connection, long_message, follow_up = generate_messages(data)
            save_messages(contact_id, connection, long_message, follow_up)
        return redirect("/?message=Messages%20prepared")

    if path == "/rescore":
        contact_id = int(form_value(fields, "id"))
        row = get_contact(contact_id)
        if row:
            score, category, _ = score_contact(dict(row))
            update_contact_score(contact_id, score, category)
        return redirect("/?message=Contact%20rescored")

    if path == "/status":
        contact_id = int(form_value(fields, "id"))
        update_status(contact_id, form_value(fields, "status"))
        return redirect("/?message=Status%20updated")

    if path == "/delete":
        delete_contact(int(form_value(fields, "id")))
        return redirect("/?message=Contact%20deleted")

    return redirect("/")


class OutreachHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.safe_handle("GET")

    def do_POST(self) -> None:
        self.safe_handle("POST")

    def safe_handle(self, method: str) -> None:
        try:
            parsed = urlparse(self.path)
            if method == "POST":
                status, headers, body = handle_post(parsed.path, parse_post(self))
            else:
                status, headers, body = handle_get(parsed.path, parse_qs(parsed.query))
        except Exception:
            traceback.print_exc()
            status = 500
            headers = {"Content-Type": "text/plain; charset=utf-8"}
            body = b"Something went wrong. Check the terminal for details."

        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))


def main() -> None:
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), OutreachHandler)
    print(f"Local outreach assistant running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    server.serve_forever()


if __name__ == "__main__":
    main()
