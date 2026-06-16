import csv
import argparse
import json
import subprocess
import sys
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parent
JOBS_PATH = ROOT / "jobs.csv"
TRACKER_PATH = ROOT / "application_tracker.csv"
PACKETS_DIR = ROOT / "packets"
PREPARE_SCRIPT = ROOT / "scripts" / "prepare_application.py"
TRACKER_FIELDS = [
    "job_id",
    "company",
    "role",
    "status",
    "date_prepared",
    "date_applied",
    "follow_up_date",
    "portal_account",
    "notes",
]


def read_csv(path):
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_tracker(rows):
    with TRACKER_PATH.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=TRACKER_FIELDS)
        writer.writeheader()
        writer.writerows([{field: row.get(field, "") for field in TRACKER_FIELDS} for row in rows])


def load_state():
    jobs = read_csv(JOBS_PATH)
    tracker_rows = read_csv(TRACKER_PATH)
    tracker = {row.get("job_id"): row for row in tracker_rows}
    merged = []
    for job in jobs:
        row = dict(job)
        current = tracker.get(job.get("job_id"), {})
        row.update(
            {
                "status": current.get("status", "New"),
                "date_prepared": current.get("date_prepared", ""),
                "date_applied": current.get("date_applied", ""),
                "follow_up_date": current.get("follow_up_date", ""),
                "portal_account": current.get("portal_account", ""),
                "notes": current.get("notes", ""),
                "packet_ready": str((PACKETS_DIR / job.get("job_id", "")).exists()).lower(),
            }
        )
        merged.append(row)
    return merged


def update_tracker(payload):
    rows = read_csv(TRACKER_PATH)
    by_id = {row.get("job_id"): row for row in rows}
    job_id = payload.get("job_id", "")
    if not job_id:
        raise ValueError("Missing job_id")
    if job_id not in by_id:
        job = next((item for item in read_csv(JOBS_PATH) if item.get("job_id") == job_id), {})
        by_id[job_id] = {
            "job_id": job_id,
            "company": job.get("company", ""),
            "role": job.get("role", ""),
            "status": "New",
            "date_prepared": "",
            "date_applied": "",
            "follow_up_date": "",
            "portal_account": "",
            "notes": "",
        }
    row = by_id[job_id]
    for field in ["status", "date_applied", "follow_up_date", "portal_account", "notes"]:
        if field in payload:
            row[field] = str(payload[field])
    write_tracker(list(by_id.values()))


def packet_files(job_id):
    packet_dir = (PACKETS_DIR / job_id).resolve()
    if not str(packet_dir).startswith(str(PACKETS_DIR.resolve())):
        raise ValueError("Invalid packet path")
    if not packet_dir.exists():
        return []
    files = []
    for path in sorted(packet_dir.glob("*.md")):
        files.append({"name": path.name, "content": path.read_text(encoding="utf-8")})
    return files


def prepare_packet(job_id):
    result = subprocess.run(
        [sys.executable, str(PREPARE_SCRIPT), "--job-id", job_id],
        cwd=str(ROOT),
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout or "Packet generation failed")
    return result.stdout


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Job Application Command Center</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f5f7fb;
      --panel: #ffffff;
      --ink: #17202a;
      --muted: #667085;
      --line: #d8dee9;
      --blue: #2457d6;
      --green: #147a4a;
      --amber: #9b5f00;
      --red: #b42318;
      --shadow: 0 14px 34px rgba(20, 31, 52, 0.1);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--ink);
      background: var(--bg);
    }
    header {
      padding: 22px 28px 18px;
      background: #0e1b2a;
      color: white;
    }
    h1 { margin: 0; font-size: 24px; font-weight: 760; letter-spacing: 0; }
    header p { margin: 8px 0 0; color: #c7d2e4; max-width: 920px; line-height: 1.45; }
    main { padding: 18px 28px 28px; }
    .stats {
      display: grid;
      grid-template-columns: repeat(4, minmax(120px, 1fr));
      gap: 12px;
      margin-bottom: 14px;
    }
    .stat {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      box-shadow: var(--shadow);
    }
    .stat strong { display: block; font-size: 25px; line-height: 1.1; }
    .stat span { color: var(--muted); font-size: 12px; text-transform: uppercase; font-weight: 700; }
    .toolbar {
      display: grid;
      grid-template-columns: minmax(220px, 1.5fr) repeat(3, minmax(140px, 0.7fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    input, select, textarea {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 10px 11px;
      font: inherit;
      background: white;
      color: var(--ink);
    }
    .layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) 420px;
      gap: 14px;
      align-items: start;
    }
    .table-wrap, aside {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 11px 12px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
    th { font-size: 12px; text-transform: uppercase; color: var(--muted); background: #f9fbff; }
    tr { cursor: pointer; }
    tr:hover, tr.active { background: #eef4ff; }
    .role { font-weight: 720; }
    .sub { color: var(--muted); font-size: 13px; margin-top: 3px; }
    .badge {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      border-radius: 999px;
      padding: 3px 9px;
      font-size: 12px;
      font-weight: 720;
      background: #eef2f6;
      color: #344054;
    }
    .badge.Prepared { background: #e7f6ed; color: var(--green); }
    .badge.Applied { background: #e9f0ff; color: var(--blue); }
    .badge.Interview { background: #fff4df; color: var(--amber); }
    .badge.Rejected { background: #feeceb; color: var(--red); }
    aside { position: sticky; top: 14px; }
    .detail { padding: 16px; }
    .detail h2 { margin: 0 0 4px; font-size: 19px; letter-spacing: 0; }
    .detail .company { color: var(--muted); margin-bottom: 14px; }
    .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 12px 0; }
    button, .button {
      border: 1px solid #b7c4da;
      background: #ffffff;
      color: var(--ink);
      border-radius: 6px;
      padding: 10px 11px;
      font: inherit;
      font-weight: 720;
      cursor: pointer;
      text-align: center;
      text-decoration: none;
    }
    button.primary, .button.primary { background: var(--blue); border-color: var(--blue); color: white; }
    button:hover, .button:hover { filter: brightness(0.98); }
    label { display: block; margin-top: 10px; color: var(--muted); font-size: 12px; font-weight: 720; text-transform: uppercase; }
    textarea { min-height: 76px; resize: vertical; }
    .packet {
      border-top: 1px solid var(--line);
      margin-top: 14px;
      padding-top: 12px;
    }
    details {
      border: 1px solid var(--line);
      border-radius: 6px;
      margin-top: 8px;
      overflow: hidden;
      background: #fbfcff;
    }
    summary { cursor: pointer; padding: 10px 12px; font-weight: 720; }
    pre {
      white-space: pre-wrap;
      margin: 0;
      padding: 12px;
      border-top: 1px solid var(--line);
      max-height: 240px;
      overflow: auto;
      font-size: 12px;
      line-height: 1.45;
      background: white;
    }
    .empty { padding: 28px; color: var(--muted); text-align: center; }
    @media (max-width: 980px) {
      .layout { grid-template-columns: 1fr; }
      aside { position: static; }
      .toolbar { grid-template-columns: 1fr 1fr; }
      .stats { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 680px) {
      header, main { padding-left: 14px; padding-right: 14px; }
      .toolbar, .stats { grid-template-columns: 1fr; }
      th:nth-child(3), td:nth-child(3) { display: none; }
      .actions { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>Job Application Command Center</h1>
    <p>Track direct-apply roles, prepare packets, update application status, and keep OPT/STEM OPT confirmation notes in one local dashboard.</p>
  </header>
  <main>
    <section class="stats" id="stats"></section>
    <section class="toolbar">
      <input id="search" placeholder="Search company, role, location, industry">
      <select id="industry"><option value="">All industries</option></select>
      <select id="status"><option value="">All statuses</option></select>
      <select id="packet"><option value="">All packets</option><option value="true">Packet ready</option><option value="false">Needs packet</option></select>
    </section>
    <section class="layout">
      <div class="table-wrap">
        <table>
          <thead><tr><th>Role</th><th>Status</th><th>Industry</th><th>Location</th></tr></thead>
          <tbody id="rows"></tbody>
        </table>
      </div>
      <aside><div class="detail" id="detail"></div></aside>
    </section>
  </main>
  <script>
    const state = { jobs: [], selected: null };
    const statuses = ["New", "Prepared", "Applied", "Interview", "Offer", "Rejected", "On Hold"];
    const $ = (id) => document.getElementById(id);

    async function api(path, options = {}) {
      const response = await fetch(path, {
        headers: { "Content-Type": "application/json" },
        ...options
      });
      if (!response.ok) throw new Error(await response.text());
      return response.json();
    }

    function unique(values) {
      return [...new Set(values.filter(Boolean))].sort((a, b) => a.localeCompare(b));
    }

    function hydrateFilters() {
      $("industry").innerHTML = '<option value="">All industries</option>' +
        unique(state.jobs.map((job) => job.industry)).map((item) => `<option>${item}</option>`).join("");
      $("status").innerHTML = '<option value="">All statuses</option>' +
        statuses.map((item) => `<option>${item}</option>`).join("");
    }

    function filteredJobs() {
      const query = $("search").value.trim().toLowerCase();
      const industry = $("industry").value;
      const status = $("status").value;
      const packet = $("packet").value;
      return state.jobs.filter((job) => {
        const haystack = `${job.company} ${job.role} ${job.location} ${job.industry} ${job.fit_angle}`.toLowerCase();
        return (!query || haystack.includes(query)) &&
          (!industry || job.industry === industry) &&
          (!status || job.status === status) &&
          (!packet || job.packet_ready === packet);
      });
    }

    function renderStats(jobs) {
      const prepared = state.jobs.filter((job) => job.status === "Prepared").length;
      const applied = state.jobs.filter((job) => job.status === "Applied").length;
      const ready = state.jobs.filter((job) => job.packet_ready === "true").length;
      $("stats").innerHTML = [
        ["Total roles", state.jobs.length],
        ["Visible", jobs.length],
        ["Packets ready", ready],
        ["Applied", applied || prepared]
      ].map(([label, value]) => `<div class="stat"><strong>${value}</strong><span>${label}</span></div>`).join("");
    }

    function renderTable() {
      const jobs = filteredJobs();
      renderStats(jobs);
      $("rows").innerHTML = jobs.map((job) => `
        <tr data-id="${job.job_id}" class="${state.selected && state.selected.job_id === job.job_id ? "active" : ""}">
          <td><div class="role">${job.role}</div><div class="sub">${job.company}</div></td>
          <td><span class="badge ${job.status}">${job.status || "New"}</span></td>
          <td>${job.industry || ""}</td>
          <td>${job.location || ""}</td>
        </tr>
      `).join("") || '<tr><td colspan="4" class="empty">No jobs match these filters.</td></tr>';
      document.querySelectorAll("tr[data-id]").forEach((row) => {
        row.addEventListener("click", () => selectJob(row.dataset.id));
      });
    }

    async function selectJob(jobId) {
      state.selected = state.jobs.find((job) => job.job_id === jobId) || state.jobs[0];
      renderTable();
      renderDetail();
      loadPacket();
    }

    function renderDetail() {
      const job = state.selected;
      if (!job) {
        $("detail").innerHTML = '<div class="empty">Select a job to view details.</div>';
        return;
      }
      $("detail").innerHTML = `
        <h2>${job.role}</h2>
        <div class="company">${job.company} · ${job.location}</div>
        <div class="badge ${job.status}">${job.status || "New"}</div>
        <p>${job.fit_angle || ""}</p>
        <div class="actions">
          <a class="button primary" href="${job.url}" target="_blank" rel="noreferrer">Open Apply Link</a>
          <button id="prepare">Prepare Packet</button>
        </div>
        <label>Status</label>
        <select id="edit-status">${statuses.map((item) => `<option ${item === job.status ? "selected" : ""}>${item}</option>`).join("")}</select>
        <label>Date Applied</label>
        <input id="edit-applied" type="date" value="${job.date_applied || ""}">
        <label>Follow Up Date</label>
        <input id="edit-follow" type="date" value="${job.follow_up_date || ""}">
        <label>Portal Account</label>
        <input id="edit-account" value="${job.portal_account || ""}" placeholder="Email or username used">
        <label>Notes</label>
        <textarea id="edit-notes" placeholder="Recruiter response, E-Verify/I-983 notes, next steps">${job.notes || ""}</textarea>
        <div class="actions">
          <button class="primary" id="save">Save Tracker</button>
          <button id="mark-applied">Mark Applied Today</button>
        </div>
        <div class="packet">
          <strong>Application Packet</strong>
          <div id="packet-files" class="sub">Loading packet files...</div>
        </div>
      `;
      $("save").addEventListener("click", saveDetail);
      $("mark-applied").addEventListener("click", () => {
        $("edit-status").value = "Applied";
        $("edit-applied").value = new Date().toISOString().slice(0, 10);
        saveDetail();
      });
      $("prepare").addEventListener("click", prepareSelected);
    }

    async function saveDetail() {
      const job = state.selected;
      await api("/api/tracker", {
        method: "POST",
        body: JSON.stringify({
          job_id: job.job_id,
          status: $("edit-status").value,
          date_applied: $("edit-applied").value,
          follow_up_date: $("edit-follow").value,
          portal_account: $("edit-account").value,
          notes: $("edit-notes").value
        })
      });
      await load();
      selectJob(job.job_id);
    }

    async function prepareSelected() {
      const job = state.selected;
      $("packet-files").textContent = "Preparing packet...";
      await api("/api/prepare", { method: "POST", body: JSON.stringify({ job_id: job.job_id }) });
      await load();
      selectJob(job.job_id);
    }

    async function loadPacket() {
      const job = state.selected;
      const data = await api(`/api/packet?job_id=${encodeURIComponent(job.job_id)}`);
      if (!data.files.length) {
        $("packet-files").innerHTML = '<div class="sub">No packet yet. Use Prepare Packet.</div>';
        return;
      }
      $("packet-files").innerHTML = data.files.map((file) => `
        <details>
          <summary>${file.name}</summary>
          <pre>${escapeHtml(file.content)}</pre>
        </details>
      `).join("");
    }

    function escapeHtml(value) {
      return value.replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
      }[char]));
    }

    async function load() {
      state.jobs = await api("/api/jobs");
      if (!state.selected && state.jobs.length) state.selected = state.jobs[0];
      hydrateFilters();
      renderTable();
      renderDetail();
      if (state.selected) loadPacket();
    }

    ["search", "industry", "status", "packet"].forEach((id) => {
      document.addEventListener("input", (event) => {
        if (event.target.id === id) renderTable();
      });
    });

    load().catch((error) => {
      $("detail").innerHTML = `<div class="empty">${escapeHtml(error.message)}</div>`;
    });
  </script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_payload(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/jobs":
            self.send_json(load_state())
            return
        if parsed.path == "/api/packet":
            job_id = parse_qs(parsed.query).get("job_id", [""])[0]
            self.send_json({"files": packet_files(job_id)})
            return
        self.send_json({"error": "Not found"}, status=404)

    def do_POST(self):
        try:
            payload = self.read_payload()
            if self.path == "/api/tracker":
                update_tracker(payload)
                self.send_json({"ok": True})
                return
            if self.path == "/api/prepare":
                output = prepare_packet(payload.get("job_id", ""))
                self.send_json({"ok": True, "output": output})
                return
            self.send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self.send_json({"error": str(exc)}, status=500)

    def log_message(self, format, *args):
        return


def main():
    parser = argparse.ArgumentParser(description="Run the local job application GUI.")
    parser.add_argument("--port", type=int, default=8765, help="Local port to serve on.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the default browser.")
    args = parser.parse_args()
    port = args.port
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Job Application GUI running at {url}")
    print("Press Ctrl+C to stop.")
    if not args.no_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    server.serve_forever()


if __name__ == "__main__":
    main()
