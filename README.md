# BioReview v0.1

Medical AI Human Evaluation Workbench. Less paperwork. Better evidence.

A local single-reviewer medical AI evaluation application with a Homepage-style dashboard, configurable backgrounds and widgets, and a three-pane blind review workbench. [中文说明](README_CN.md).

![Configurable Homepage-style dashboard](docs/homepage.png)

![Project workspace with larger bookmarks](docs/project.png)

![Three-pane blind review workbench](docs/workbench.png)

## Run on Windows

Install Python 3.11 and Node.js 22/24, then:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
powershell -ExecutionPolicy Bypass -File scripts/start.ps1
```

Open http://127.0.0.1:8000 . SQLite, source files and uploaded wallpapers stay under `data/`; back up that entire folder. Set `BIOREVIEW_DATA` to change its location. The server binds to loopback by default. Stop it by closing its terminal.

## Features

Navigation is homepage (projects only) → project workspace → standalone feature. Workspace, tools and larger bookmark tiles appear only inside a project. Feature pages provide a return-to-project action rather than cross-feature navigation, while retaining the same wallpaper. The demo group has been removed; example files remain in `examples/`.

- Homepage-style grouped service tiles, real system resource widgets, clock, search, bookmark rows and optional greeting.
- Light/dark mode, 21 palettes, original landscape illustrations, local image uploads and remote wallpaper URLs, filter and transparency controls.
- Widget selection, collapsible/reorderable groups, 2–4 columns and configuration JSON import/export, saved to SQLite.
- Local isolated projects; XLSX, UTF-8 CSV, JSON, JSONL and basic Markdown import with preview and field mapping.
- Long and wide tables, explicit A/B conversion, optional order randomization, preserved original files.
- Fifteen medical evaluation presets, custom metrics, templates, configurable categorical/numeric/level/multiselect/rubric/preference forms.
- Autosave, review progress, text-range annotations, original and revised human evaluations and independently stored AI results.
- XLSX, long-form CSV, JSONL and ZIP exports, retaining missing/unknown/not-applicable distinctions.

Create a project, then import your own materials or a clearly labeled fictional file from `examples/`. Configure the scale before submitting the first formal review, which locks it. Use `Alt + Left/Right` to move and `Ctrl + Enter` to submit. The homepage gear opens background, widget, layout and bookmark settings.

## Input and output

Required task content: sample ID, question, answer. Missing IDs can be generated only after explicit confirmation. Optional reference answers and evidence never block import. Select multiple answer columns for independent tasks, or exactly two for an A/B task. `examples/` includes XLSX/CSV/JSONL materials and blank CSV/XLSX templates. PDF and DOCX are retained as attachments; Word files open through local software.

Exports retain input fields, reviewer/sample/answer IDs, scale version, ratings, reasons, annotations, AI records and revisions. ZIP adds a report and audit log; raw files are optional. Research exports may contain original identity fields and must be kept apart from blinded reviewers. The normal task API excludes raw dictionaries, source answer column names and metadata. Identity self-disclosures inside answer text must be handled by the material provider.

## Optional AI

Configure an OpenAI-compatible Base URL, model and provider in Settings; API keys use the OS keyring. Requests append `/chat/completions`. Presets cover DeepSeek, Qwen, OpenAI, Ollama and custom services. Strict mode is the default and prohibits sending review content. Other modes require a research-protocol confirmation and a separate material-transmission authorization before a manual call. AI never overwrites human scores. Independent mode locks the submitted original human review before calling AI; revisions remain separate. API failures do not block manual work.

No live provider credentials were available: connection shape, failures, JSON validation and disagreement handling were tested with a mock model. Providers have not been individually verified against live endpoints.

## Validation and layout

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_core -v
cd frontend
npm run build
```

The isolated acceptance flow covers file import, custom scales, save/reopen, locking, blind task responses, AI failure and mock independent scoring, revision history, export ID correspondence, dashboard configuration, wallpaper upload and system metrics. Browser checks cover actual scoring and restoration.

`backend/`: FastAPI + SQLite; `frontend/`: Vue 3 + TypeScript; `examples/`: fictional data; `scripts/`: setup/start; `tests/`: core acceptance; `data/`: private local storage. For development run Vite separately with `npm run dev` from `frontend/`.

## Limits and license

Single-user local v0.1, without cloud sync or network authentication. The dashboard rebuilds the requested UI mechanisms, not Homepage's hundreds of third-party integrations, weather, Docker discovery or PWA. English covers primary navigation and common actions; some advanced copy remains Chinese. Scale changes require a new project. A/B answers are sequential sections in the middle pane. Annotations use rendered-text offsets and excerpts. ZIP is a research export, not a one-click restorable project archive. Presets are product conveniences, not clinically validated official scales.

Original code: Apache-2.0. UI reference: [Homepage](https://github.com/gethomepage/homepage); no upstream source, screenshots or artwork are included. Manrope: OFL; Lucide: ISC. See `LICENSE` and `THIRD_PARTY_NOTICES.md`.

Preset source links supplied in the brief: [QUEST](https://doi.org/10.1038/s41746-024-01258-7), [HealthBench](https://openai.com/index/healthbench/), [Nature Medicine](https://doi.org/10.1038/s41591-026-04431-5), [OMNI](https://www.jmir.org/2026/1/e100531/). These references were not revalidated in this implementation.
