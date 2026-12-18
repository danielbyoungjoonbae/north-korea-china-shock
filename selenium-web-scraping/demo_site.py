"""Local example firm directory for browser-automation examples."""
from contextlib import contextmanager
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent
RECORDS = json.loads((ROOT / "example" / "records.json").read_text(encoding="utf-8"))
BY_ID = {record["id"]: record for record in RECORDS}

STYLE = """
*{box-sizing:border-box}body{margin:0;background:#f5f7fa;color:#1d3040;font:16px system-ui}
main{max-width:820px;margin:72px auto;padding:40px;background:white;border:1px solid #d9e1e7;border-radius:12px}
header{border-bottom:1px solid #d9e1e7;padding-bottom:20px;margin-bottom:28px}
h1{margin:0 0 12px;font-size:32px}p{line-height:1.5;color:#536879}form{display:flex;gap:12px}
input{flex:1;border:1px solid #a8bac7;border-radius:6px;padding:12px;font:inherit}
button,a.download{background:#246680;color:white;border:0;padding:12px 18px;border-radius:6px;font:inherit;text-decoration:none;cursor:pointer}
a{color:#246680}li{padding:12px 0;border-bottom:1px solid #e5e9ed}
table{width:100%;border-collapse:collapse;margin:20px 0 28px}th,td{text-align:left;padding:10px;border-bottom:1px solid #e5e9ed}
"""


def page(title, body):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><style>{STYLE}</style></head><body>
<main><header><h1>{escape(title)}</h1><p>Publicly documented factory names and synthetic report values for a Selenium example.</p></header>
{body}</main></body></html>"""


SEARCH_PAGE = page("Example firm directory", """
<form id="search-form"><input name="search" aria-label="Firm name" placeholder="Enter a firm name" required>
<button type="submit" class="btn_search">Search</button></form>
<section id="results" data-state="idle" aria-live="polite"></section>
<script>
const form = document.querySelector('#search-form');
const results = document.querySelector('#results');
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  results.dataset.state = 'loading';
  results.textContent = 'Searching…';
  try {
    const query = form.elements.search.value;
    const response = await fetch('/api/search?q=' + encodeURIComponent(query));
    if (!response.ok) throw new Error('Search failed');
    const records = await response.json();
    const list = document.createElement('ul');
    for (const record of records) {
      const item = document.createElement('li');
      const link = document.createElement('a');
      link.href = '/firm/' + encodeURIComponent(record.id);
      link.textContent = record.name;
      item.append(link, ' · ' + record.category);
      list.append(item);
    }
    results.replaceChildren(records.length ? list : document.createTextNode('No records found.'));
    results.dataset.state = 'ready';
  } catch {
    results.textContent = 'Search unavailable.';
    results.dataset.state = 'error';
  }
});
</script>""")


def profile(record):
    reports = ''
    if record["has_reports"]:
        reports = f"""<a id="report-tab" href="#reports">Reports</a>
<section id="reports" data-state="idle" aria-live="polite"></section>
<script>
const tab = document.querySelector('#report-tab');
const panel = document.querySelector('#reports');
tab.addEventListener('click', async event => {{
  event.preventDefault();
  panel.dataset.state = 'loading';
  panel.textContent = 'Loading reports…';
  try {{
    const response = await fetch('/api/reports/{record["id"]}');
    if (!response.ok) throw new Error('Report unavailable');
    panel.innerHTML = await response.text();
    panel.dataset.state = 'ready';
  }} catch {{
    panel.textContent = 'Report unavailable.';
    panel.dataset.state = 'error';
  }}
}});
</script>"""
    else:
        reports = '<p id="no-reports">Reports are unavailable for this firm.</p>'
    return page(record["name"], f'<p>Category: {escape(record["category"])}</p>{reports}<p><a href="/">Back to search</a></p>')


def report_html(record):
    rows = ''.join(f'<tr><td>{year}</td><td>{count}</td></tr>' for year, count in record['records'])
    export = (f'<a class="download" href="/download/{record["id"]}">Download Excel</a>'
              if record["has_download"] else '<p id="no-download">Excel export is unavailable.</p>')
    return f'<table><thead><tr><th>Year</th><th>Example count</th></tr></thead><tbody>{rows}</tbody></table>{export}'


def workbook_bytes(record):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report"
    sheet.append(["firm_name", "year", "example_count"])
    for year, count in record["records"]:
        sheet.append([record["name"], year, count])
    result = BytesIO()
    workbook.save(result)
    workbook.close()
    return result.getvalue()


class Handler(BaseHTTPRequestHandler):
    def send(self, data, content_type, filename=None, status=200):
        data = data.encode("utf-8") if isinstance(data, str) else data
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        if path == "/":
            self.send(SEARCH_PAGE, "text/html; charset=utf-8")
        elif path == "/api/search":
            query = parse_qs(parsed.query).get("q", [""])[0].casefold()
            # Simulate a dynamically loaded search response.
            from time import sleep
            sleep(0.25)
            records = [dict(id=r["id"], name=r["name"], category=r["category"])
                       for r in RECORDS if query and query in r["name"].casefold()]
            self.send(json.dumps(records), "application/json")
        elif path.startswith("/firm/") and path[6:] in BY_ID:
            self.send(profile(BY_ID[path[6:]]), "text/html; charset=utf-8")
        elif path.startswith("/api/reports/") and path[13:] in BY_ID and BY_ID[path[13:]]["has_reports"]:
            from time import sleep
            sleep(0.25)
            self.send(report_html(BY_ID[path[13:]]), "text/html; charset=utf-8")
        elif path.startswith("/download/") and path[10:] in BY_ID and BY_ID[path[10:]]["has_download"]:
            self.send(workbook_bytes(BY_ID[path[10:]]),
                      "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                      filename="report.xlsx")
        else:
            self.send("Not found", "text/plain; charset=utf-8", status=404)

    def log_message(self, format, *args):
        pass


@contextmanager
def example_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Example firm directory: http://127.0.0.1:8000/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
