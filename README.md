# Resume Match Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-4f46e5.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero-059669.svg)](#quick-start)

A fast, privacy-first, open-source **Resume Match Analyzer** that compares resumes against job descriptions locally. It computes an explainable compatibility score, detects skill gaps, audits ATS readiness, highlights matched and missing keywords side by side, and generates prioritized improvement steps — with **zero external dependencies** and **no API keys required**.

---

## Features

- **Explainable Compatibility Score (0–100)** — Weighted composite score combining Skills Match (45%), Keyword Alignment (25%), Experience Fit (15%), and ATS Quality (15%), plus a letter grade and verdict.
- **Curated Multi-Domain Skills Taxonomy** — Normalizes aliases across Languages, Frontend, Backend & APIs, Databases, Data & AI, Cloud & DevOps, Testing & Security, Mobile, and Leadership (e.g., `k8s` → `Kubernetes`, `postgres` → `PostgreSQL`, `reactjs` → `React`).
- **Required vs. Preferred Gap Analysis** — Automatically distinguishes core requirements from "preferred / nice to have" qualifications so you prioritize the highest-impact gaps first.
- **ATS Readiness Audit** — Checks contact info (email, phone, LinkedIn/GitHub links), standard section headers, quantified impact metrics (`%`, `$`, `x`), action verbs, word count, and education alignment.
- **Side-by-Side Keyword Highlighter** — Visually highlights matched terms in your resume and missing JD skills directly inside the job description.
- **Action Plan & Summary Starter** — Prioritized recommendations with estimated impact plus a copy-ready starter summary draft.
- **Document Upload (`.txt`, `.md`, `.csv`, `.docx`, `.pdf`)** — Drag-and-drop or browse files using built-in Python stdlib extractors (including full `.docx` XML parsing and best-effort text-based `.pdf` extraction).
- **Modern Responsive UI** — Clean light/dark theme, keyboard shortcuts (`Ctrl`/`Cmd` + `Enter`), built-in sample role presets, browser-local history drawer, and Markdown / JSON / Print-PDF export.
- **100% Local & Private** — Resumes and job descriptions never leave your machine.

---

## Project Structure

```text
resume-match-analyzer/
├── server.py               # Zero-dependency HTTP server & REST API
├── analyzer/
│   ├── __init__.py
│   ├── engine.py           # Core scoring, TF-IDF similarity, ATS audit & recommendations
│   ├── skills.py           # Multi-domain skills taxonomy & alias normalization
│   └── parser.py           # Text extraction for TXT, MD, CSV, DOCX & basic PDF
├── public/
│   ├── index.html          # Accessible single-page UI
│   ├── styles.css          # Responsive light/dark design system + print styles
│   ├── app.js              # Interactive frontend logic, charts, highlighter & exports
│   └── samples.js          # Built-in sample resume & job description pairs
├── tests/
│   └── test_analyzer.py    # Unit test suite (Python stdlib unittest)
├── .gitignore
├── LICENSE                 # MIT License
└── README.md
```

---

## Quick Start

### Prerequisites

- **Python 3.10+** (no `pip install` or `npm install` needed!)

### Run Locally

1. Clone the repository:

   ```bash
   git clone https://github.com/shabeebsbb/resume-match-analyzer.git
   cd resume-match-analyzer
   ```

2. Start the local server:

   ```bash
   python3 server.py
   ```

3. Open your browser at:

   ```text
   http://127.0.0.1:8000
   ```

4. Click **Load sample…** in the top bar (or paste/upload your own resume and job description) and press **Analyze Match** (or `Ctrl`/`Cmd` + `Enter`).

### Optional Server Flags

```bash
python3 server.py --host 0.0.0.0 --port 8080
```

You can also configure `HOST` and `PORT` via environment variables:

```bash
PORT=3000 python3 server.py
```

---

## Running Tests

Execute the built-in unit test suite:

```bash
python3 -m unittest discover -s tests -v
```

---

## REST API Reference

### `GET /api/health`

Returns server status and version.

```json
{ "status": "ok", "service": "resume-match-analyzer", "version": "1.0.0" }
```

### `POST /api/analyze`

Analyzes a resume against a job description.

**Request body:**

```json
{
  "resume_text": "Senior Software Engineer with 5+ years of Python, React, PostgreSQL...",
  "job_description": "We are hiring a Full-Stack Engineer with 4+ years of Python, React, AWS..."
}
```

**Response highlights:**

- `overall_score` (0–100), `grade` (`A`–`F`), `verdict`
- `scores`: `{ skills, keywords, experience, ats_quality }`
- `similarity`: `{ cosine, top_term_coverage, matched_terms, total_terms }`
- `skills`: `{ matched, missing, bonus, total_jd_skills, total_matched }`
- `categories`: category-by-category coverage percentages
- `keywords`: top JD terms with exact JD vs. resume counts
- `experience`, `education`, `ats`, `recommendations`, `summary_template`

### `POST /api/extract`

Extracts plain text from a base64-encoded file (`.txt`, `.md`, `.csv`, `.docx`, `.pdf`, up to 10 MB).

**Request body:**

```json
{
  "filename": "resume.docx",
  "content_base64": "<base64 data>"
}
```

> **Note on PDFs:** The zero-dependency PDF reader handles standard text-based PDF streams (`FlateDecode` with `Tj`/`TJ` operators). Scanned image PDFs or PDFs with custom font encodings will show a warning recommending you paste text directly or upload a `.docx` / `.txt` file.

---

## How Scoring Works

| Component | Weight | Method |
| --- | ---: | --- |
| **Skills Match** | 45% | Weighted hit rate across normalized JD skills (required skills weighted higher than preferred/bonus skills). |
| **Keyword Alignment** | 25% | Blend of sublinear TF-IDF cosine similarity (55%) and top-22 JD term coverage (45%). |
| **Experience Fit** | 15% | Compares JD minimum years against merged resume date ranges and explicit experience statements. |
| **ATS Quality** | 15% | Evaluates contact info, standard section headers, quantified metrics, strong action verbs, and word count. |

Because the engine is deterministic, every score is reproducible, transparent, and private.

---

## Contributing

Contributions are welcome! Feel free to open an issue or pull request to:

- Expand the skills taxonomy in `analyzer/skills.py`
- Improve PDF/document extraction edge cases in `analyzer/parser.py`
- Add new role presets in `public/samples.js`
- Enhance UI accessibility, visualizations, or test coverage

---

## License

This project is licensed under the [MIT License](LICENSE) — Copyright (c) 2026 `shabeebsbb`.
