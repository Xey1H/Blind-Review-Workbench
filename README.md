# BioReview

English · [简体中文](README_CN.md) · [Quick start](#quick-start)

BioReview lets researchers score medical AI answers without seeing which model wrote them. Read the evidence alongside each answer, highlight unsupported claims, and compare models after unblinding. **Human review runs locally and needs no API key.**

![The reviewer flags a claim about a patient survey that the study never conducted. The evidence, answer and rating appear side by side.](docs/screenshots/review.png)

## Quick start

Install [Python 3.11](https://www.python.org/downloads/) and [Node.js 22 or 24](https://nodejs.org/en/download) with npm. [Download the source ZIP](https://github.com/Xey1H/Blind-Review-Workbench/archive/refs/heads/main.zip), extract it, and open the folder containing this README. The first setup needs an internet connection.

### Windows

Double-click `首次安装.bat` once. When setup finishes, double-click `启动 BioReview.bat` to open [BioReview on port 8000](http://127.0.0.1:8000). Use only the second file on subsequent runs.

### macOS

Run this command in Terminal. The script installs dependencies on the first run and opens [BioReview on port 8765](http://127.0.0.1:8765).

```bash
bash scripts/start_macos.command
```

### Linux

Run these commands in the project folder, then open [BioReview on port 8000](http://127.0.0.1:8000). For later runs, repeat only the last line.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

For optional offline English-to-Chinese translation on Linux, run `.venv/bin/python scripts/install_translation.py`.

Keep the terminal open while reviewing. Press `Ctrl+C` to stop. These instructions were tested on Windows only.

## Try a blind review

Open **从摘要到结论 · 证据盲评** and choose **继续练习**. The sample pairs three fictional questions with answers from two mock models. Four answers already have scores and explanations. Rate the last two, then open **报告与成果导出** and confirm unblinding to compare the models. Unblinding locks the scores.

| Project dashboard | Model comparison |
| --- | --- |
| [![Four of six reviews are complete. The dashboard highlights the next step.](docs/screenshots/project.png)](docs/screenshots/project.png) | [![Scores by model with 95% confidence intervals for the fictional exercise](docs/screenshots/comparison.png)](docs/screenshots/comparison.png) |

For your own study, start with the [Excel template](examples/import_template.xlsx) or [CSV template](examples/import_template.csv). Choose a rubric, review independently or exchange offline task files with colleagues, and export scores to Excel, CSV or JSONL. The interface defaults to Chinese. **EN · Beta** translates part of the interface.

**Data privacy.** The local database is unencrypted. Remove identifying details before import. Optional AI features send selected content to the model service you configure.

[User guide (Chinese)](docs/USER_GUIDE_CN.md) · [Report an issue](https://github.com/Xey1H/Blind-Review-Workbench/issues) · [Apache 2.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)
