# Hackathon-2026: Team Lemi_girl

16 Days of Activism Technology Hackathon, 5 December 2026 (Celsiq Data x WeThinkCode_).

**Live demo:** https://hackathon-2026-lemigir-qwggsftod5knoar2nfa7dq.streamlit.app/
(sign in as `Org A` with password `demo`, or register a new organisation; all data is fictional.
If the app is asleep, click "Wake up" and give it a minute.)

## Team
| | |
|---|---|
| **Team name** | Lemi_girl |
| **Member** | Molemi Molokoane (team lead, solo) |
| **GitHub** | [Mo-lemi](https://github.com/Mo-lemi) |

## Problem statement
**Problem Statement 3: Automated Compliance Reporting & Sector-Wide Impact Insights.**

## Solution overview
**Khepcha** ("Khepcha it once."): capture a case once, and the DSD and donor reports build
themselves.

Social workers at GBV organisations spend hours every quarter counting paper registers and
spreadsheets to fill in DSD and donor reports, time that should go to clients. And because every
organisation reports separately, the sector has no shared, anonymised picture of what survivors
need. Khepcha is an intake-to-reporting pipeline built in Streamlit:

1. **Sign in / register:** each organisation registers with its name and a password, then signs
   in by typing them. The sign-in page never lists which organisations use Khepcha, because a
   public list of shelters and NGOs is itself sensitive.
2. **Intake:** a social worker records a case at the point of service, using dropdowns only (age
   group, area, forms of abuse (tick all that apply), services given, referral, ...). The
   client's existing register or file number is turned into an anonymised **Client File Number (CFN)**, and the register
   number itself is never stored. **Find a case** looks a client up again by register number or
   CFN: exact match only, and only within the signed-in organisation.
3. **Reports:** pick a report (DSD quarterly or donor results) and a period. The report is built
   from that organisation's own records only, with a line saying exactly what it was built from,
   and can be downloaded as an Excel file laid out like the page. Report fields come from a config file
   (`config/report_templates.toml`), so the real DSD template can be added without code changes.
4. **Sector Dashboard:** anonymised, sector-wide trends (percentages only) across every
   organisation on the platform, for funding advocacy. Includes a quarterly trend of service
   quality (clients seen within 48 hours / 2 days, clients with a safety plan).

**Survivor-safety rules built in:**
- **No names, ID numbers, phone numbers or addresses** are captured. Age bands and areas only.
- **Client File Numbers** are a keyed hash (HMAC-SHA256) of the organisation's register number.
  They link a client's records without storing the number, and can't be reversed without the
  secret key.
- **Small-number suppression:** any count from 1 to 4 is shown as "<5" in every table, chart and
  export. Where a hidden number could be worked out from a total, a second cell is also hidden
  (shown as "hidden"). Automated tests check this for every organisation, report and quarter.
- Each organisation only ever sees its own records. Sector figures are **percentages with clear
  denominators**, never raw case lists.
- Organisation passwords are stored only as salted PBKDF2-SHA256 hashes.
- **All data in this project is synthetic (mock) data.** No real survivor, client or organisational
  data is used. The four sample organisations (Org A-D) are fictional.

**Demo limits (honest notes):** sign-in is a demo login (one shared password per organisation,
anyone can register). In production, new organisations would be approved by a network
administrator and staff would get their own accounts. Report templates are drafts based on typical
Victim Empowerment Programme reporting, to be replaced by the real DSD template.

## How to run
```bash
pip install -r requirements.txt
python -m streamlit run app.py
```
Then either:
- **sign in as a sample organisation:** type `Org A`, `Org B`, `Org C` or `Org D` with the
  password `demo`. Each has a year of fictional history with its own profile (A counselling
  centre, B shelter, C legal and court support, D small youth project, small enough to show "<5"
  suppression); or
- **register a new organisation** on the sign-in page. It starts empty; use **Demo tools → Load
  sample history** in the sidebar to give it fictional past cases.

**Demo tools → Reset demo data** deletes everything (including registered organisations) and
reloads the sample data.

Optional: copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and set your own
`CFN_SECRET_KEY`. Without it the app uses a clearly labelled demo key.

### Tests
Python's built-in `unittest`, nothing extra to install:
```bash
python -m unittest -v
```
The tests check:
- Client File Numbers and password hashing.
- That no count from 1 to 4 ever reaches a table, chart or export, and that "<5" is only shown
  when the number really is 1 to 4.
- That each organisation only sees its own records.
- The whole app, clicked through headless: sign-in, registration, intake, reports and the
  dashboard.

They use a temporary database, so the demo data is not touched.

### Project layout
| Path | What it is |
|---|---|
| `app.py` | Entry point: sign-in gate, page menu, sidebar |
| `home.py`, `views/` | The pages (sign in, home, intake, find a case, reports, sector dashboard) |
| `config/intake_fields.toml` | Intake form fields, sample organisations, financial year start |
| `config/report_templates.toml` | DSD, donor and sector report templates |
| `core/anonymise.py` | Client File Numbers and small-number suppression |
| `core/cases.py` | Find a case: exact CFN lookup within one organisation |
| `core/export.py` | Excel (.xlsx) report download |
| `core/reports.py` | Builds report tables from the templates (only suppressed tables leave it) |
| `core/auth.py`, `core/storage.py` | Registration and sign-in; SQLite storage |
| `core/mock_data.py` | Fictional sample data and organisation profiles |
| `tests/` | Automated tests |

## Open-source declarations
Every third-party library, framework and API used in this project, with its licence:

| Component | Use | Licence |
|---|---|---|
| [Streamlit](https://github.com/streamlit/streamlit) | Web app framework | Apache 2.0 |
| [pandas](https://github.com/pandas-dev/pandas) | Data tables and aggregation | BSD-3-Clause |
| [openpyxl](https://foss.heptapod.net/openpyxl/openpyxl) (+ its dependency et-xmlfile) | Excel (.xlsx) report download | MIT |
| Python standard library (`sqlite3`, `hmac`, `hashlib`, `os`, `tomllib`, `random`, `unittest`) | Storage, hashing, passwords, config, mock data, tests | PSF License |
| [SQLite](https://sqlite.org) (bundled with Python) | Local database | Public domain |

No third-party APIs are used.

---

## Participant Agreement

### **PARTICIPANT AGREEMENT, IP ASSIGNMENT & TERMS OF PARTICIPATION**

**Event:** 16 Days of Activism Technology Hackathon

**Date:** 5 December 2026

**Venue:** Google Centre, George Tabor SWCG, Dube, Soweto

**Organizer:** Celsiq Data (Pty) Ltd ("Celsiq Data")

By registering for, signing into, or participating in the 16 Days of Activism Technology Hackathon (the "Hackathon"), you ("the Participant") agree to be bound by the following terms and conditions:

#### **1. Intellectual Property (IP) Ownership & Assignment**

* **Exclusive Ownership by Celsiq Data:** All concepts, software code, algorithms, user interface (UI/UX) designs, wireframes, prototypes, documentation, data models, and any other deliverables or creative works ("Submissions") developed, conceived, or produced by the Participant—either individually or as part of a team—during the Hackathon shall become the sole and exclusive property of **Celsiq Data**.
* **Assignment of Rights:** To the extent that any rights do not automatically vest in Celsiq Data, the Participant hereby irrevocably assigns, transfers, and conveys to Celsiq Data all worldwide right, title, and interest (including all copyright, patent, trade secret, and moral rights, to the fullest extent permitted under South African law) in and to the Submissions.
* **Existing Platform & No Obligation to Use:** The Participant acknowledges that Celsiq Data owns and operates an existing proprietary platform (Refered to as “ The Platform”) and related infrastructure. Celsiq Data retains the absolute discretion to use, modify, integrate, commercialize, or completely disregard any Submission. Participation in the Hackathon or submission of a solution does **not** guarantee that the Participant's work will be adopted, implemented, or deployed into the existing platform or any future Celsiq Data product.
* **No Royalties or Future Claims:** The Participant waives any right to future royalties, licensing fees, equity, revenue share, or financial compensation beyond any official Hackathon prizes awarded at the event.

#### **2. Originality & Third-Party Materials**

* **Original Work:** The Participant warrants that their Submission is their own original work created during the Hackathon and does not infringe upon the intellectual property, privacy, or proprietary rights of any third party.
* **Open-Source & APIs:** If the Participant incorporates any open-source libraries, frameworks, or third-party APIs, they must declare them upon submission and ensure such components carry permissive licenses (e.g., MIT, Apache 2.0) that do not restrict Celsiq Data’s commercial or proprietary ownership of the overarching solution.
* **No Unauthorized Confidential Data:** Participants must not upload or use confidential, proprietary, or personal data belonging to any university, employer, NGO, or third party.

#### **3. Confidentiality & Non-Disclosure**

* During the Hackathon, Celsiq Data and its collaborating partners (including NGOs and community stakeholders) may share sensitive problem statements, operational workflows, or platform architecture details. The Participant agrees to keep all non-public information confidential and not disclose or exploit it outside the Hackathon.

#### **4. POPIA Consent & Media Release**

* **Protection of Personal Information Act (POPIA):** In compliance with South Africa’s POPIA, the Participant consents to Celsiq Data collecting and processing their personal details (name, contact details, institution, and skill profile) strictly for event administration, judging, prize distribution, and recruitment or networking opportunities related to the Hackathon.
* **Photography & Videography:** The Participant grants Celsiq Data and its event partners permission to photograph, film, and record them during the Hackathon and to use their likeness, voice, and team name in promotional materials, press releases, social media, and impact reports without compensation.

#### **5. Code of Conduct & Disqualification**

* Given the focus of the **16 Days of Activism**, Participants must maintain a respectful, inclusive, and professional environment. Harassment, discrimination, or abusive behavior of any kind will result in immediate disqualification and removal from the venue.
* Celsiq Data reserves the right to disqualify any Participant or team found cheating, plagiarizing, sabotaging other teams, or violating these terms.

#### **6. Judging, Awards & No Employment Relationship**

* **Judging Decisions:** All decisions made by the judging panel—as well as the outcomes of the NGO’s Choice Award—are final and binding.
* **No Employment or Partnership:** Participation in the Hackathon does not constitute an offer of employment, internship, partnership, or joint venture with Celsiq Data, WeThinkCode_, Google, or any participating NGO.

#### **7. Limitation of Liability & Indemnity**

* **Personal Property & Safety:** Participants attend the Hackathon at their own risk. Celsiq Data, the venue hosts (Google Centre / George Tabor SWCG), and event partners accept no liability for any loss, theft, or damage to personal equipment (including laptops and mobile devices) or for any personal injury sustained during the event.
* **Indemnity:** The Participant agrees to indemnify Celsiq Data against any third-party claims arising from the Participant’s breach of these terms (including IP infringement).

#### **8. Governing Law**

* This agreement shall be governed by and construed in accordance with the laws of the **Republic of South Africa**, and any disputes shall be subject to the exclusive jurisdiction of the South African courts.

---

3 Problem Statements. keeping the original three pillars (1. Survivor Access & Live Resource Matching, 2. Inter-Agency Referrals & Offline Case Handover, and 3. Automated Compliance Reporting & Sector-Wide Insights) and merging in both the covert emergency trigger and the persistent Client File Number:

---

### **Problem Statement 1: Safe, Low-Data Survivor Access, Live Resource Matching & Covert Emergency Alerting**

* **The Challenge:** Survivors face two critical access gaps:
1. **Active Emergencies:** In immediate danger, victims are often physically prevented from unlocking their phones, making a voice call, or opening an app—and traditional loud or obvious panic buttons frequently fail or escalate danger.
2. **Ongoing Support:** Survivors seeking help often hit dead phone lines, outdated directories, or shelters at full capacity, wasting critical time and mobile data while frontline NGOs lack a shared way to broadcast live capacity.


* **The Goal:** Build a mobile-first, low-data (or USSD/WhatsApp-integrated) survivor access and triage solution with two core layers:
* **Covert Emergency Trigger:** A silent, hands-free trigger (such as triple-pressing the side/power button or a specific phone shake gesture) that immediately broadcasts a live-location WhatsApp/SMS alert to trusted contacts, local NGO response teams, and emergency services without tipping off an abuser.
* **Live Resource Matching & Browser Safety:** A disguised, quick-exit directory that matches survivors to verified, currently available shelter beds, counseling slots, or legal aid based on location and urgent need.



---

### **Problem Statement 2: Closed-Loop Inter-Agency Referrals (with Persistent Client File Numbers) & Offline Case Handover**

* **The Challenge:** Supporting a survivor rarely stops at one organization—cases move across community-based NGOs, shelters, social workers, clinics, and SAPS. Currently, referrals rely on fragmented phone calls, paper forms, or unverified WhatsApp messages. Without a single shared file identifier, survivors are forced to repeatedly retell their trauma at every new organization, while the referring NGO never knows if the client actually arrived or received care.
* **The Goal:** Build a secure, consent-driven inter-agency referral and handover module anchored by a **unique, persistent Client File Number**. When an organization refers a client, the receiving organization can look up the referral using that Client File Number, update case milestones, and automatically notify the originating NGO upon handover—working reliably in offline or low-connectivity environments (syncing once back online) with strict role-based privacy controls.

---

### **Problem Statement 3: Automated Compliance Reporting & Sector-Wide Impact Insights**

* **The Challenge:** Frontline social workers and NGO administrators spend hours manually compiling monthly and quarterly statistics from paper registers and fragmented spreadsheets to satisfy Department of Social Development (DSD) and donor reporting requirements. This administrative burden pulls capacity away from direct care and leaves the broader sector without aggregated, anonymized trend data to advocate for funding.
* **The Goal:** Create an automated intake-to-reporting pipeline that captures standardized, anonymized case metrics at the point of service (linked to anonymized Client File Numbers) and automatically generates compliant DSD/donor report templates alongside a sector-wide insight dashboard—without exposing personally identifiable survivor data.

---

### **How This Fits Together**

* **1st Statement** covers the **Survivor Side** (covert emergency WhatsApp/SMS trigger + live resource matching + quick-exit safety).
* **2nd Statement** covers the **NGO-to-NGO Handover** (persistent Client File Number + closed-loop referral tracking + offline sync).
* **3rd Statement** covers the **Sector & Reporting Layer** (automated DSD/donor compliance reporting + anonymized sector insights).

---

### **Participant Sign-Off (For Printed Check-In Forms)**

> *I confirm that I have read, understood, and agree to the Terms of Participation and Intellectual Property Assignment above.*
> **Full Name:** Molemi Molokoane
> **ID / Student Number:** momolswgc025
> **Signature:** Molemi Molokoane
> **Date:** 5 December 2026
