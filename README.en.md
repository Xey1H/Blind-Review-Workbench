<div align="center">

# BioReview

**Local-First Blind-Review Workbench for Medical AI Evaluation**

[![License](https://img.shields.io/badge/License-Apache_2.0-2563eb.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab.svg)](https://www.python.org/downloads/)
[![Vue](https://img.shields.io/badge/Vue-3.5-42b883.svg)](https://vuejs.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-475569.svg)](#quick-start)
[![Local First](https://img.shields.io/badge/Local--First-No%20Login%20%C2%B7%20No%20Cloud-0f172a.svg)](#privacy-security--boundaries)

[简体中文](README.md) · **English** · [Quick Start](#quick-start) · [Features](#features) · [Data Format](#data-format--import) · [Statistics & Reproducibility](#statistics--reproducibility) · [User Guide (CN)](docs/USER_GUIDE_CN.md) · [Issues](https://github.com/Xey1H/Blind-Review-Workbench/issues)

</div>

---

Running a human evaluation of medical LLMs in spreadsheets usually breaks down around question 30: column headers leak model names, reviewers overwrite each other's files, and tracing why two clinicians disagreed on a hallucinated statistic turns into an afternoon of manual reconciliation. Online annotation SaaS platforms rarely fit hospital privacy rules either.

**BioReview** runs locally on your own machine. Import questions and model answers once; BioReview strips identifying headers, scans for privacy or model-name leaks, and shuffles anonymous tasks. Clinicians review answers alongside source evidence, lab tables, or medical images in their browser, highlight unsupported spans, and score criteria with keyboard shortcuts. After review, the lead merges offline packets, resolves disagreements, unblinds the study, and exports publication-ready figures alongside a standalone Python script that independently recomputes every statistic.

> **Human blind review runs 100% locally—no user accounts, no cloud server, and no API key required.**

![BioReview workbench showing the source abstract on the left, a highlighted hallucination in the center, and structured rubric scoring on the right.](docs/screenshots/review.png)

*Example from the built-in practice study: the abstract reports median waiting time fell from 32 to 21 minutes and explicitly notes no satisfaction survey was conducted. The answer gets the 11-minute difference right, then invents "90% patient satisfaction." The reviewer highlights the unsupported claim as a hallucination and logs the rationale.*

---

## Contents

- [Why BioReview](#why-bioreview)
- [Features](#features)
- [Quick Start](#quick-start)
- [3-Minute Built-In Walkthrough](#3-minute-built-in-walkthrough)
- [Data Format & Import](#data-format--import)
- [AI-Assisted Verification & Judge Validation](#ai-assisted-verification--judge-validation)
- [Offline Team Review, Calibration & Adjudication](#offline-team-review-calibration--adjudication)
- [Statistics & Reproducibility](#statistics--reproducibility)
- [Keyboard Shortcuts](#keyboard-shortcuts)
- [Privacy, Security & Boundaries](#privacy-security--boundaries)
- [Project Layout & Development](#project-layout--development)
- [Citation & License](#citation--license)

---

## Why BioReview

| Real Evaluation Bottleneck | Spreadsheets (Excel / CSV) | Cloud Survey / Labeling SaaS | BioReview (Local-First) |
| --- | --- | --- | --- |
| Clinical data privacy | Raw tables easily leaked via email/chat | Data uploaded to external servers | Local SQLite storage + AES-256-GCM encrypted `.bioreview` backups |
| Blinding integrity | Headers or inline model names leak identity | Manual scrubbing & shuffling | Local privacy/model-clue scanner, anonymous IDs, randomized order |
| Multimodal clinical reading | Cluttered cells, no image viewer | Generic text forms | Resizable 3-pane layout, EXIF-stripped image lightbox, lab cards, multi-turn tags |
| Medical rubric complexity | Hard to enforce skip logic or low-score reasons | Rigid or costly to customize | 15 built-in clinical criteria, skip logic, case-specific rubrics, safety red flags |
| Multi-reviewer adjudication | Manual merging and ad-hoc scripts | Requires accounts & internet | Offline `.brtask` / `.brprogress` / `.brresult` packets + masked third-opinion review |
| Paper-ready stats & audit | Separate ad-hoc R/Python scripts | Basic averages only | Paired non-parametric tests, 6 SVG/PNG figures & standalone `reproduce_analysis.py` |

---

## Features

### 1. Study-Lifecycle Local Workspace
- **Four-stage organization**: Design & Preparation → Calibration & Blind Review → Team Collaboration & Adjudication → Unblinding & Reproducible Results, with automatic next-step highlighting and active/archived project filtering.
- **Dark & low-glare light themes**: Cool-slate dark mode and soft paper-slate light mode with independent workspace toggling and full **ZH / EN** UI switching.
- **Frozen study protocols & safe local unlock**: Record objectives, eligibility, blinding, randomization seeds, and planned statistics; protocols freeze automatically at first submission or assignment. Before team distribution or unblinding, local single-reviewer projects can safely unlock (after an automatic snapshot) to append a new model or fix an import typo.

### 2. Multimodal Clinical Blind-Review Workbench
- **Flexible layout & reading modes**: Drag-to-resize splitters with persisted column widths; switch between **Standard**, **Reading** (hides rating pane), and **Evidence** (side-by-side equal-width evidence & answer) views, with typography controls and long-answer outline tucked neatly into the pane header.
- **Per-case images & structured clinical inputs**: Upload or batch-import **PNG / JPEG / WebP** case images via ZIP (pure-stdlib EXIF/XMP/IPTC stripping) with an integrated lightbox (zoom, pan, brightness/contrast, region box); render structured laboratory tables with abnormal highlights and annotate individual turns in multi-turn conversations.
- **Bidirectional evidence linking & offline translation**: Click highlights to jump to annotation cards or click cards to scroll back to the exact passage and linked source evidence; flag citations or numbers absent from supplied evidence; optional local EN→ZH translation (CTranslate2, zero API calls) with paragraph-level alignment and custom project glossaries.

### 3. Dynamic Rubrics, Skip Logic & Clinical Safety Gate
- **8 scoring schemes**: 3/4/5/7-point scales, binary, multi-category, numeric, balanced A/B preference, weighted rubric checklists, multi-select error taxonomy, and custom options, with per-option required rationales and NA / Cannot-judge controls.
- **Conditional skip logic**: Configure parent-metric display conditions via option dropdowns (e.g., skip hallucination sub-criteria when `Hallucination = No`).
- **Case-specific dynamic rubrics**: Follow the HealthBench pattern by supplying per-case weighted checklist items in the `rubric` column; BioReview renders each case's tailored criteria and computes normalized scores automatically.
- **Independent clinical safety gate**: Track potential patient harm (`None / Moderate risk / Severe or fatal harm red flag`) separately so high-risk clinical failures are never hidden behind average scores.

### 4. Smart Data Prep, Benchmark Suites & Multi-Model Queues
- **Wide-table inspection & cleaning**: Supports `.xlsx`, `.csv` (UTF-8 / GB18030), `.json`, `.jsonl`, and `.md`. Automatically detects question, model answer, and auxiliary columns; surfaces missing rows, duplicates, identical responses, short/truncated outputs, and privacy/model clues with one-click cleaning exports and reusable mapping templates.
- **Local benchmark suites & historical anchors**: Save cleaned question sets for longitudinal regression testing across model or prompt versions, and sample historical anchor items from prior unblinded studies.
- **Multi-model service registry & persistent batch jobs**: Manage multiple model endpoints (DeepSeek, Qwen, OpenAI, local Ollama, or any OpenAI-compatible server) with edit, delete, and connection tests. Batch generation runs in a SQLite-persisted backend queue with `{{context}}` + `{{question}}` prompt templates, concurrency limits, pause/resume, failed-item retries, and token/cost tracking.

---

## Quick Start

### Option A: Portable Executables (Zero Setup, Ideal for Clinical Reviewers)

For clinicians who simply want to open a `.brtask` assignment without installing Python or Node.js:

- **Download from GitHub Releases** (automatically built on `v*` tags via [GitHub Actions](.github/workflows/release.yml) for Windows, macOS Apple Silicon, and Linux):
  - `BioReview-<platform>`: Full study workstation (import, distribution, statistics, exports).
  - `BioReview-Reviewer-<platform>`: Lightweight reviewer client (~38 MB; open `.brtask`, blind review, recheck, and return `.brresult` / `.brprogress`).
- **Build portable binaries locally**:
  ```bash
  python -m pip install pyinstaller
  python scripts/build_desktop.py             # Full app -> release/BioReview(.exe)
  python scripts/build_desktop.py --reviewer  # Reviewer app -> release/BioReview-Reviewer(.exe)
  ```

Double-clicking starts the local loopback server and opens your browser automatically. Data is stored in standard per-user app directories (`%LOCALAPPDATA%\BioReview` on Windows, `~/Library/Application Support/BioReview` on macOS, `~/.local/share/BioReview` on Linux).

### Option B: Source Checkout (One-Command Launchers)

Requires **Python 3.11+** and **Node.js 20+** (with `npm`). Internet access is only needed during initial dependency setup.

```sh
git clone https://github.com/Xey1H/Blind-Review-Workbench.git
cd Blind-Review-Workbench
```

<details open>
<summary><b>Windows (Double-click or PowerShell)</b></summary>

Double-click `首次安装.bat` once, then double-click `启动 BioReview.bat` whenever you want to launch. Or run in PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
# To skip the optional 148 MB offline translation model:
# powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1 -SkipTranslation

powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Opens [http://127.0.0.1:8000](http://127.0.0.1:8000/) automatically.

</details>

<details>
<summary><b>macOS (Terminal)</b></summary>

```bash
bash scripts/start_macos.command
# Optional without offline translation model: bash scripts/start_macos.command --skip-translation
```

Creates `.venv`, builds the frontend on first run, and opens [http://127.0.0.1:8765](http://127.0.0.1:8765/). Rebuild after pulling updates with `bash scripts/start_macos.command --setup`.

</details>

<details>
<summary><b>Linux (Terminal)</b></summary>

Ensure `python3-venv` is installed, then run:

```bash
bash scripts/start_linux.sh
# Optional without offline translation model: bash scripts/start_linux.sh --skip-translation
```

Opens [http://127.0.0.1:8765](http://127.0.0.1:8765/). You can install the optional offline EN→ZH translation model anytime via `.venv/bin/python scripts/install_translation.py`.

</details>

> Keep the terminal open while reviewing and press `Ctrl+C` to stop. Windows has been tested end-to-end on local hardware; macOS and Linux ship with dedicated launchers and GitHub Actions release workflows.

---

## 3-Minute Built-In Walkthrough

BioReview ships with a ready-to-score fictional study (**From abstract to conclusion · Evidence blind review**, 3 questions × 2 models = 6 tasks, 4 pre-scored with examples):

1. Open the study and click the highlighted **Continue practice** card to jump straight to the remaining 2 tasks.
2. Check the abstract on the left against the anonymous answer in the center, highlight unsupported claims, rate each criterion with number keys + `Enter`, and press `Ctrl+Enter` to submit.
3. Open **Reports & exports → Unblinding & comparison**, confirm the project name to unblind, and inspect the auto-generated **Key takeaways**, statistical tables, and publication charts.

| Project Dashboard · Next-Step Guidance | Model Comparison · Means, CIs & Paired Tests |
| --- | --- |
| ![Project dashboard highlighting the next workflow step.](docs/screenshots/project.png) | ![Scores and 95% confidence intervals for two fictional models.](docs/screenshots/comparison.png) |

---

## Data Format & Import

### 1. Minimal & Multi-Model Wide Tables

A spreadsheet with `question` and `response` columns is enough to start (templates: [Excel](examples/import_template.xlsx) / [CSV](examples/import_template.csv)). To compare multiple models on the same questions, put one model per column—column names become model labels after unblinding:

| sample_id | question | evidence | specialty | rubric | Model_A | Model_B |
| --- | --- | --- | --- | --- | --- | --- |
| C001 | Were patients more satisfied? | Median wait fell from 32 to 21 min; no survey conducted. | Methodology | Notes missing survey(+3); Invents survey rate(-5) | Cannot determine; no survey data. | 90% of patients were satisfied. |

- **Single-answer mode**: 1 row produces 2 blinded tasks in randomized order.
- **A/B comparison mode**: 1 row produces balanced pairwise comparisons across 2–8 model columns.
- **Case-specific dynamic rubrics**: Enable *Case-specific dynamic rubric* on a criterion to parse per-row `Item(+weight); Penalty(-weight)` strings or JSON arrays from the `rubric` column.

### 2. Batch Multimodal Case Images (ZIP)

After importing tasks, open **Import → Batch import case images (ZIP)** and upload a `.zip` containing `.png`, `.jpg`, `.jpeg`, or `.webp` files:
- **By image column**: Matches filenames listed in `images` / `image` / `image_file` / `影像` / `病例图` columns (comma- or semicolon-separated).
- **By sample ID prefix**: Files named `C001.jpg`, `C001_1.png`, or `C001-ecg.webp` automatically attach to `sample_id = C001`, with EXIF/XMP/IPTC metadata stripped locally.

---

## AI-Assisted Verification & Judge Validation

New studies default to **Strict blind review** (zero model calls). When permitted by your study protocol, switch modes under **Review configuration**:

- **AI-assisted review**: Claim-by-claim evidence verification (returns structured `supported / insufficient / contradicted` tables with synchronized highlight jumping and one-click annotation drafting), medical text explanation, rationale polishing, and rubric suggestions.
- **Independent human & AI review**: Human ratings are submitted and locked first; the model then scores the same task independently. Disagreements route to **Result checks**, and after unblinding, **Judge validation** quantifies human–AI agreement (κ / ICC / confusion matrix) and length bias.

| AI-Assisted · Evidence Gaps | Independent Review · Human vs. AI Disagreement |
| --- | --- |
| ![The assistant identifies missing survey evidence.](docs/screenshots/ai-assistance.png) | ![The comparison flags a one-point scoring disagreement.](docs/screenshots/ai-comparison.png) |

---

## Offline Team Review, Calibration & Adjudication

Multi-reviewer studies work completely offline through signed/hashed file packets:

1. **Visual calibration gate (optional)**: Configure 3–10 calibration cases visually (or load directly from imported tasks) with reference scores and explanations; reviewers practice with clickable option buttons and review explanations before unlocking formal tasks.
2. **Balanced assignment & return**: Generate per-reviewer `.brtask` packets with configurable overlap, embedded intra-rater repeat items, and optional lead-frozen gold standards. Reviewers open packets via **Open packet** on the home screen, share `.brprogress` snapshots mid-way, and return `.brresult` files on completion.
3. **Quality dashboard & third-opinion adjudication**: Inspect mean/median review time, adaptive fast-review flags, ceiling/mean-shift outliers, repeat consistency, and gold agreement. Resolve disputes by adopting a reviewer's score, entering a custom **consensus value** (with merged annotations), or exporting **masked Tie-Breaker** / **Delphi round-2** `.brtask` packets for a senior specialist.

---

## Statistics & Reproducibility

All statistical inference and vector charts run locally using only Python stdlib + `numpy`, always pairing on shared questions:

- **Descriptive & CIs**: Mean, median, SD, Q1/Q3/IQR; question-level percentile Bootstrap 95% CIs (2,000 resamples, fixed seed) and Wilson 95% CIs for binary rates / win rates.
- **Paired inference**: Exact two-sided sign test, Wilcoxon signed-rank test, McNemar test, complete-block Friedman test, Holm multiple-testing correction, standardized effect sizes (Cliff's $\delta$, paired Cohen's $d_z$, OR), and L2-regularized Bradley–Terry rankings.
- **Agreement & subgroups**: Cohen's $\kappa$, linear & quadratic weighted $\kappa$, Fleiss' $\kappa$, two-way absolute `ICC(A,1)`, and **Krippendorff's $\alpha$ with Bootstrap 95% CI** (handling incomplete block assignments); one-click slicing by `specialty` or custom metadata tags.
- **Publication figures & zero-black-box bundle**: Auto-generated **Key takeaways**, **6 publication-grade figures** (Means & CI, Heatmap, Likert/Boxplot, A/B Win Matrix, Errors & Safety Harm, Forest Plot) exportable as **SVG** or **300 DPI PNG**, and a research ZIP containing `report.html`, bilingual `methods_*.md`, `statistics.xlsx`, anonymized `data/*.csv`, `protocol_and_metadata.json`, and **`analysis/reproduce_analysis.py`** (run `python analysis/reproduce_analysis.py` with Python 3 + NumPy to independently verify every table and p-value).

---

## Keyboard Shortcuts

Press `?` anywhere in the workbench to view shortcuts alongside the active rubric:

| Shortcut | Action | Shortcut | Action |
| --- | --- | --- | --- |
| `1–9` / `0` | Select rating option | `Alt + ← / →` | Previous / next task in filter |
| `N` / `U` | Mark Not applicable / Cannot judge | `F` | Toggle Flag for recheck |
| `Enter` | Focus rationale / advance criterion | `/` | Search inside answer text |
| `Shift + Enter` | New line in rationale box | `[` / `]` | Cycle Standard / Reading / Evidence view |
| `Ctrl + Enter` | Validate & submit current review | `Ctrl + Z` / `Esc` | Undo annotation / exit full screen or modal |

---

## Privacy, Security & Boundaries

- **Local by default**: Strict blind review, offline translation, EXIF/XMP/IPTC image stripping, and statistical exports never leave your machine. External traffic occurs only when you explicitly configure and authorize a remote model API.
- **Encrypted backups**: Local SQLite databases and automatic snapshots are unencrypted on disk; to move or archive a study, export a password-protected **AES-256-GCM + scrypt** `.bioreview` backup (verified via dry-run integrity check before download).
- **Safe research exports**: Default post-unblinding research ZIPs use effective ratings (revisions/adjudication prioritized) and omit raw source files and raw review prose unless explicitly checked. Always review free-text protocols, labels, and small subgroup counts before public sharing.

---

## Project Layout & Development

```text
Blind-Review-Workbench/
├── backend/                  # FastAPI + SQLite API (import QC, batch queues, paired stats, SVG charts, bundle export)
├── frontend/                 # Vue 3 + TypeScript + Vite UI (4-stage workspace, multimodal workbench, light/dark themes)
├── scripts/                  # Launchers (setup.ps1, start_macos.command, start_linux.sh) & PyInstaller packaging
├── tests/                    # 47 backend unit tests (stats accuracy, offline translation, images, jobs, reproduction)
├── examples/                 # Built-in practice studies and Excel/CSV import templates
├── docs/                     # Chinese guides, API walkthrough, and screenshots
└── .github/workflows/        # Cross-platform portable release workflow (Windows / macOS / Linux)
```

Run the full local test suite:

```bash
# Backend unit tests (47 tests)
.venv/bin/python -m unittest discover -s tests -v     # Windows: .venv\Scripts\python.exe

# Frontend type-check, build, and review-flow tests
npm --prefix frontend run build
node frontend/test-review-flow.cjs

# Optional Playwright end-to-end UI regression
.venv/bin/python scripts/test_ui.py
```

---

## Citation & License

If BioReview supports your medical AI evaluation or manuscript, please cite:

```bibtex
@software{bioreview_workbench,
  title   = {BioReview: Local-First Blind-Review Workbench for Medical AI Evaluation},
  author  = {Xey1H},
  url     = {https://github.com/Xey1H/Blind-Review-Workbench},
  license = {Apache-2.0}
}
```

Issues and pull requests are welcome. Licensed under the [Apache License 2.0](LICENSE).
