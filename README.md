# FairSift

**AI-assisted CV screening for recruiters. AI suggests, people decide.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.143-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

FairSift reads CVs in any common format (PDF, Word, phone photos, scans), extracts skills, experience, education and
languages, then scores and ranks each application against criteria the recruiter defines. Every score comes with a
plain-language explanation. The system never rejects a candidate on its own: AI only proposes a score and a rank, and
every decision is made by a person. All models run on the server itself, so no CV is ever sent to an external AI service.

![Ranking screen: formula score, model suggestion, matched and missing skills, explanation panel](assets/giao_dien/04-xep-hang.png)

## Design principles

- **Human in the loop.** AI ranks; people shortlist, interview and decide. Rejections after an interview require a
  documented decision by the hiring manager, enforced by the database.
- **Explainable by construction.** Extraction is rule-based and traceable; scoring is a weighted formula the recruiter
  controls, with a learning-to-rank model shown alongside as a second opinion and broken down into per-feature
  contributions.
- **Private by design.** Models run locally. The scoring service cannot read names, ages, genders or photos, and that
  restriction lives in PostgreSQL permissions rather than in application code.

## Features

| Who | What they can do |
|---|---|
| Recruiter | Create job postings with structured criteria (required / preferred skills, years of experience, education, languages) and weights; publish to several channels with per-channel links and QR codes; review the ranked list with explanations; bulk-import CVs from a ZIP or a recruiting mailbox (IMAP); flag wrong results; schedule interviews with calendar invites (`.ics`); export reports to Excel |
| Hiring manager | Approve or reject postings; write interview evaluations; make hiring decisions (hire, reject, or keep on a reserve list) with a recorded reason |
| Candidate | Browse jobs without an account; apply in one step; review and correct what the system read from their CV before submitting; confirm or reschedule interviews; delete their own data |
| Administrator | Invite staff and assign department-scoped roles; curate the skill catalogue (564 skills, 782 synonyms); tune system parameters such as data retention; single sign-on with Google or Microsoft Entra for staff |

Candidates never see scores or ranks on any screen.

## How the AI works

```mermaid
flowchart LR
    A[CV uploaded] -->|queued, reply sent at once| B[Read text<br/>PDFium / python-docx<br/>Tesseract OCR for images]
    B --> C[Extract<br/>skill dictionary + regex<br/>confidence per field]
    C -->|low confidence| M[Manual review queue<br/>never auto-rejected]
    C --> D[Embed<br/>multilingual-e5-base<br/>768-d, pgvector]
    D --> E[21 features<br/>via anonymised view]
    E --> F[Formula score<br/>primary column]
    E --> G[LightGBM lambdarank<br/>suggestion column]
    F & G --> H[Explanation<br/>per-component, per-skill]
    H --> I[Recruiter decides]
```

- **Reading.** PDF text is extracted with PDFium (pypdf was dropped because it splits Vietnamese diacritics and made every
  browser-exported CV look empty). Images and scans go through Tesseract 5 with the Vietnamese language pack.
- **Extraction.** Sections are split by headings, then matched against a curated catalogue of 564 skills and 782
  synonyms, with regular expressions for dates (`Jan 2020`, `06/2021`, `T6.2021`, `Present`), degrees and certificates.
  Fields below 0.75 confidence send the application to a manual review queue instead of guessing.
- **Semantic matching.** `multilingual-e5-base` embeddings match skills across wording and language
  ("quản trị CSDL" ≈ "database administration") with a data-driven cosine threshold.
- **Scoring.** The formula score (default weights: skills 40, experience 30, education 20, languages 10) is the primary
  column. A LightGBM `lambdarank` model trained offline is shown next to it. Features that correlate with age, such as raw
  years of experience, are deliberately left out.
- **Promotion gate.** The model may replace the formula only if it beats it on NDCG@20 on a held-out set of real CVs, is
  no more than 5 percentage points worse than the formula on the top-20 selection gap between age and gender groups
  (upper bound of a 95% bootstrap CI, compared within the same experience band), and ranks 1,000 candidates in under
  2 seconds. The current model improves NDCG@20 by +0.117 but does
  not yet pass the age-bias and English-CV checks, so the formula stays primary. That is the gate working as intended.
- **Training data.** Large language models were used **offline only**, mostly Qwen run locally through Ollama, to build
  synthetic CVs and relevance labels. No LLM or external AI API is called while the system runs.

## Architecture

```mermaid
flowchart TB
    U[Browser] -->|HTTPS| W[web: Caddy<br/>React build + reverse proxy]
    W -->|/api| API[api: FastAPI]
    API -->|SET LOCAL ROLE per request| DB[(PostgreSQL 18 + pgvector<br/>roles, column GRANTs, RLS,<br/>triggers, job + mail queues)]
    WK[worker: OCR, embeddings, LightGBM] -->|role dis_dich_vu_ai| DB
    MAIL[gui_thu: mail sender] -->|role dis_gui_thu| DB
    MAIL -->|SMTP| SMTP[(Mail server)]
    WK -.->|IMAP, optional| IMAP[(Recruiting mailbox)]
```

- **Seven Compose services:** `db`, `trien_khai` (one-shot install / migration job), `api`, `worker`, `gui_thu`, `web`,
  and `mailpit` for local testing. The `api` image ships without PyTorch; the heavy models live in `worker`.
- **Queues in PostgreSQL.** Jobs and outgoing mail are rows claimed with `FOR UPDATE SKIP LOCKED`, written in the same
  transaction as the event that caused them. No Redis or RabbitMQ to run, secure or back up. Scale the AI side with
  `docker compose up -d --scale worker=N`.
- **One connection path.** Every request opens a transaction through a single helper that sets the database role and the
  user identity with `SET LOCAL`, so they expire with the transaction and are compatible with PgBouncer in transaction
  mode.

## Security model

- **Database-enforced permissions.** One PostgreSQL role per actor, column-level `GRANT`s, Row Level Security scoped to the
  signed-in user and their departments, and triggers that enforce the application state machine. Unauthenticated visitors
  have no table privileges at all, only two read-only views.
- **37 permission tests** (`db/tests/kiem_thu_rls.sql`) exercise every boundary by acting as each role.
- **Authentication.** Argon2id password hashes (legacy bcrypt still verified), 15-minute JWT access tokens kept in memory,
  refresh tokens in `httpOnly`, `SameSite=Strict` cookies and stored only as hashes so they can be revoked. Staff can sign
  in with OpenID Connect (authorization code + PKCE).
- **Data protection** (Vietnam's Personal Data Protection Law 2025): retention limits with automatic anonymisation,
  self-service data deletion, an audit log entry every time someone opens an original CV.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript 7, Vite 8, React Router 7, TanStack Query 5 |
| Backend | Python 3.14, FastAPI, Pydantic 2, SQLAlchemy Core, psycopg 3, Alembic (19 migrations) |
| Database | PostgreSQL 18, pgvector 0.8 (HNSW), Row Level Security, `citext`, `unaccent` |
| AI | pypdfium2, Tesseract 5, sentence-transformers (`multilingual-e5-base`), LightGBM 4.7 |
| Delivery | Docker Compose, Caddy (automatic HTTPS), systemd |
| Testing | pytest, Vitest, Playwright, SQL permission tests |

Why each technology was chosen, the alternatives considered, and their trade-offs: [`docs/tech-stack.md`](docs/tech-stack.md)
(Vietnamese).

## Getting started

Requirements: Docker with Compose v2.

```bash
cp .env.example .env          # set the role passwords and the JWT key
# For a local trial, also set in .env:
#   COMPOSE_PROFILES=mailpit  SMTP_HOST=mailpit  SMTP_PORT=1025  SMTP_BAO_MAT=khong
docker compose up -d --build  # db → trien_khai (install / migrate) → api, worker, gui_thu, web
tools/trinh_dien/chay.sh      # optional: load 10 job postings and 37 fictional candidates through the API
```

Open http://localhost (port set by `CONG_WEB_HTTP`). With the Mailpit profile, every email the system sends lands in
http://127.0.0.1:8025 and nothing leaves the machine.

The demo dataset uses the password `MatKhau@123` for all accounts:

| Role | Account |
|---|---|
| Recruiter | `cvtuyendung@congty.vn` |
| Hiring manager (IT) | `truongbp.cntt@congty.vn` |
| Administrator | `quantri@congty.vn` |
| Candidate with a pending interview | `duc.tranminh@email.vn` |

A guided walkthrough of eleven scenarios is in [`docs/huong-dan-su-dung.md`](docs/huong-dan-su-dung.md); server
installation, upgrades and encrypted backups in [`docs/huong-dan-trien-khai.md`](docs/huong-dan-trien-khai.md).

## Running the tests

```bash
psql -v ON_ERROR_STOP=1 -d sang_loc_cv -f db/tests/kiem_thu_rls.sql   # permission boundaries
cd backend && python -m pytest -q                                      # API, worker, state machines (uses a separate test database)
cd frontend && npm run kiem-kieu && npm test                           # type check + unit tests
frontend/e2e/chay.sh                                                   # end-to-end in a real browser, against the Docker stack
```

## Project structure

```
db/          schema as code: models/ (tables, constraints), ddl/ (roles, functions, triggers, views, GRANTs, RLS),
             alembic/ (migrations), tests/ (permission tests)
backend/     sang_loc/ (API, AI worker, mail sender), mo_hinh/ (ranking model package), tests/
frontend/    React + TypeScript app, e2e/ (Playwright scenario)
deploy/      multi-target Dockerfile, Caddyfile, install / migrate job, backup and restore, systemd units
tools/       generators for diagrams, SQL and documents; offline training pipeline (du_lieu_local/);
             fictional demo dataset (trinh_dien/)
diagrams/    draw.io source of every design diagram (generated by tools/build_diagrams.py)
assets/      exported diagrams and UI screenshots
docs/        overview, tech stack, user and deployment guides, business-process review (Vietnamese)
```

## Documentation

The project documentation is written in Vietnamese:

- [`docs/tong-quan-du-an.md`](docs/tong-quan-du-an.md): full overview of architecture, database, security, AI, training
  results, testing and known limitations
- [`docs/tech-stack.md`](docs/tech-stack.md): every technology, why it was chosen, alternatives and trade-offs
- [`docs/Ra_soat_nghiep_vu.md`](docs/Ra_soat_nghiep_vu.md): review of the business process against real-world recruiting
  practice and current Vietnamese law
- [`db/README.md`](db/README.md), [`backend/README.md`](backend/README.md), [`frontend/README.md`](frontend/README.md)

## Data and privacy

This repository contains **no real CVs**. Every person, company and phone number in the demo and test data is fictional.
The ranking model was trained offline on synthetic CVs and on real CVs that were anonymised in memory before anything was
written to disk. The original CV files never left the author's machine; only anonymised text was used for labelling.

## Known limitations

- The learned ranking model has not passed its own fairness gate, so the weighted formula remains the primary score.
- Rule-based extraction can misread unusual CV layouts and does not yet recognise job titles or employer names;
  low-confidence results are routed to a person instead.
- The system has not yet been used by a real recruiting team, and runs as a single-server deployment.

## Author

**Trần Đăng Khôi** ([@panno1vn](https://github.com/panno1vn)): analysis, system design, database, backend, AI pipeline,
frontend and deployment. Built for the Information Systems Analysis and Design course at the Posts and
Telecommunications Institute of Technology (PTIT), Vietnam.
