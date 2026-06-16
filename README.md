# Job Application System

Local workflow for tailoring resumes, cover letters, and application packets for
the direct-apply roles in `jobs.csv`.

## What this system does

- Keeps the target roles in one CSV.
- Keeps your reusable profile content in `profile.md`.
- Generates a role-specific folder with:
  - tailored resume bullets
  - cover letter draft
  - recruiter/HR STEM OPT question
  - application checklist
- Tracks status in `application_tracker.csv`.

## What it does not do

It does not auto-submit applications. Job portals often require account login,
accurate attestations, voluntary disclosures, and final review. Use the generated
packet to apply through each direct link.

## 10-minute workflow per role

1. Edit `profile.md` once with your real education, experience, skills, and
   contact details.
2. Start the local GUI:

   ```powershell
   python .\job_application_system\gui_server.py
   ```

   Open `http://127.0.0.1:8765` if your browser does not open automatically.
   The GUI lets you filter jobs, open direct apply links, prepare packets,
   preview generated files, and update `application_tracker.csv`.
3. Generate a packet from the command line, if you prefer:

   ```powershell
   python .\job_application_system\scripts\prepare_application.py --job-id stripe-risk-ops
   ```

4. Review the generated files under `job_application_system\packets\<job-id>\`.
5. Apply through the role's direct link.
6. Update `application_tracker.csv` manually or through the GUI.

## Best order for this batch

Start with jobs closest to the fraud/risk/data profile:

1. `stripe-risk-ops`
2. `mongodb-irm-analyst`
3. `clear-compliance-analyst`
4. `wiz-gtm-data-analyst`
5. `toast-territory-analyst`
6. `coinbase-fpa-analyst`

Then continue through data analyst, operations analyst, business systems analyst,
and program manager roles.

## STEM OPT/I-983 confirmation message

Use this before or shortly after applying:

> I am authorized to work in the U.S. under F-1 OPT/STEM OPT. Can you confirm
> whether this role is eligible for OPT/STEM OPT, whether the hiring entity
> participates in E-Verify, and whether the company can complete the STEM OPT
> Form I-983 training plan if required?
