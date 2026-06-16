import argparse
import csv
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
JOBS_PATH = ROOT / "jobs.csv"
PROFILE_PATH = ROOT / "profile.md"
PACKETS_DIR = ROOT / "packets"
TEMPLATE_PATH = ROOT / "templates" / "cover_letter_template.md"
TRACKER_PATH = ROOT / "application_tracker.csv"


def read_jobs():
    with JOBS_PATH.open(newline="", encoding="utf-8") as f:
        return {row["job_id"]: row for row in csv.DictReader(f)}


def read_text(path):
    return path.read_text(encoding="utf-8")


def write_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def update_tracker(job_id):
    if not TRACKER_PATH.exists():
        return
    with TRACKER_PATH.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    changed = False
    for row in rows:
        if row.get("job_id") == job_id:
            row["status"] = "Prepared"
            row["date_prepared"] = date.today().isoformat()
            changed = True
    if changed:
        with TRACKER_PATH.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


def render_template(template, values):
    rendered = template
    for key, value in values.items():
        rendered = rendered.replace("{{" + key + "}}", value)
    return rendered


def extract_bullets(profile_text):
    bullets = []
    current = []
    in_bank = False
    for raw_line in profile_text.splitlines():
        line = raw_line.rstrip()
        if line.startswith("## Resume Bullet Bank"):
            in_bank = True
            continue
        if in_bank and line.startswith("## "):
            if current:
                bullets.append(" ".join(current))
            break
        if in_bank and line.startswith("- "):
            if current:
                bullets.append(" ".join(current))
            current = [line[2:].strip()]
        elif in_bank and current and line.startswith("  "):
            current.append(line.strip())
    else:
        if current:
            bullets.append(" ".join(current))
    return bullets


def choose_focus_bullets(job, bullets):
    role_text = f"{job['role']} {job['industry']} {job['fit_angle']}".lower()
    buckets = [
        ("risk", ["risk", "fraud", "financial crimes", "assurance", "compliance", "irm"]),
        ("data", ["data", "analyst", "analytics", "sql", "product", "dashboard"]),
        ("operations", ["operations", "program", "project", "systems", "governance", "gtm"]),
        ("finance", ["finance", "fpa", "pricing", "monetization", "cfo", "commissions"]),
    ]
    selected = []
    for _, terms in buckets:
        if any(term in role_text for term in terms):
            for bullet in bullets:
                if any(term in bullet.lower() for term in terms + ["kpi", "tradeoff"]):
                    selected.append(bullet)
    if not selected:
        selected = bullets
    unique = []
    for bullet in selected:
        if bullet not in unique:
            unique.append(bullet)
    return unique[:5]


def build_resume(job, profile_text):
    bullets = choose_focus_bullets(job, extract_bullets(profile_text))
    bullet_text = "\n".join(f"- {b}" for b in bullets)
    return f"""# Tailored Resume Notes: {job['company']} - {job['role']}

Use this to update your real resume before applying. Keep the final resume to
one page unless the application explicitly accepts more.

## Target Positioning

{job['fit_angle']}

## Suggested Summary

Analyst with SQL, Python, Power BI, fraud/risk analytics, and operations
experience. Strong at turning messy business questions into measurable KPIs,
decision-ready analysis, and practical operating recommendations.

## Best Bullets For This Role

{bullet_text}

## Keywords To Mirror

- {job['industry']}
- {job['role']}
- SQL
- Python
- KPI reporting
- dashboarding
- stakeholder communication
- process improvement
- risk and operational tradeoffs

## Final Resume Check

- Add the exact company and role to your saved filename.
- Mirror 5 to 8 terms from the posting truthfully.
- Put the most relevant project or experience in the top half of page 1.
- Keep bullets metric-backed and outcome-focused.
"""


def build_checklist(job):
    return f"""# Application Checklist

Company: {job['company']}
Role: {job['role']}
Location: {job['location']}
Direct link: {job['url']}
Prepared: {date.today().isoformat()}

## Before Applying

- Review the job posting for hard-stop sponsorship, citizenship, or clearance wording.
- Confirm your resume uses the strongest 5 to 8 keywords from the posting.
- Export final resume as PDF.
- Review cover letter for company-specific details.
- Prepare answer for work authorization accurately.

## During Application

- Use the direct link above.
- Save the portal login email.
- Save a PDF or screenshot of the submitted confirmation if available.
- Record the date in `application_tracker.csv`.

## After Applying

- Send or save the STEM OPT/I-983 question if recruiter contact is available.
- Follow up after 5 to 7 business days.
- Track recruiter response and next steps.
"""


def prepare(job_id):
    jobs = read_jobs()
    if job_id not in jobs:
        available = ", ".join(sorted(jobs))
        raise SystemExit(f"Unknown job_id: {job_id}\nAvailable job_ids:\n{available}")

    job = jobs[job_id]
    profile = read_text(PROFILE_PATH)
    template = read_text(TEMPLATE_PATH)
    packet_dir = PACKETS_DIR / job_id

    cover = render_template(template, job)
    resume = build_resume(job, profile)
    checklist = build_checklist(job)
    hr_question = read_text(ROOT / "templates" / "hr_stem_opt_question.md")

    write_text(packet_dir / "resume_tailoring_notes.md", resume)
    write_text(packet_dir / "cover_letter_draft.md", cover)
    write_text(packet_dir / "application_checklist.md", checklist)
    write_text(packet_dir / "hr_stem_opt_question.md", hr_question)
    update_tracker(job_id)

    print(f"Prepared packet: {packet_dir}")
    print(f"Apply link: {job['url']}")


def main():
    parser = argparse.ArgumentParser(description="Prepare a tailored application packet.")
    parser.add_argument("--job-id", help="Job id from job_application_system/jobs.csv")
    parser.add_argument("--all", action="store_true", help="Prepare packets for every job in jobs.csv")
    args = parser.parse_args()
    if args.all:
        for job_id in read_jobs():
            prepare(job_id)
        return
    if not args.job_id:
        raise SystemExit("Use --job-id <id> or --all")
    prepare(args.job_id)


if __name__ == "__main__":
    main()
