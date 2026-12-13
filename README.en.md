# BioReview

[简体中文](README.md) · **English** · [User guide (Chinese)](docs/USER_GUIDE_CN.md) · [Report an issue](https://github.com/Xey1H/Blind-Review-Workbench/issues)

BioReview lets researchers score medical AI answers without seeing which model wrote them. Read the evidence alongside each answer, highlight unsupported claims, and compare models after unblinding. **Human review runs locally and needs no API key.**

![A reviewer highlights an invented survey result and records the reason for the score alongside the original abstract.](docs/screenshots/review.png)

In this example, median waiting time fell from 32 to 21 minutes. The answer gets the 11-minute difference right, then claims that 90% of patients were satisfied. The abstract says the clinic never conducted a survey. The reviewer highlights the claim, flags it as a hallucination and explains why.

## Quick start

The repository includes a practice study. You can try it without patient records or a model connection. [Download and extract the source ZIP](https://github.com/Xey1H/Blind-Review-Workbench/archive/refs/heads/main.zip) or clone the repository.

```sh
git clone https://github.com/Xey1H/Blind-Review-Workbench.git
cd Blind-Review-Workbench
```

Install [Python 3.11](https://www.python.org/downloads/) and [Node.js 22 or 24](https://nodejs.org/en/download) with npm. The first setup needs an internet connection. Open the folder containing this README and expand the instructions for your system.

<details>
<summary>Windows · Double-click or use PowerShell</summary>

Double-click `首次安装.bat` once. When setup finishes, double-click `启动 BioReview.bat`. Use only the second file on subsequent runs. You can also run the same scripts from PowerShell.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

Your browser will open [http://127.0.0.1:8000](http://127.0.0.1:8000/).

</details>

<details>
<summary>macOS · Terminal</summary>

```bash
bash scripts/start_macos.command
```

On the first run, the script installs dependencies, builds the frontend and opens [http://127.0.0.1:8765](http://127.0.0.1:8765/). Run the same command next time. After updating the source, rebuild with `bash scripts/start_macos.command --setup`.

</details>

<details>
<summary>Linux · Terminal</summary>

Make sure Python 3.11 includes the `venv` module.

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000/). For later runs, repeat only the last line. For optional offline English-to-Chinese translation, run `.venv/bin/python scripts/install_translation.py` in another terminal from the project folder.

</details>

Keep the terminal open while reviewing. Press `Ctrl+C` to stop. The startup steps have been tested on Windows only.

## Review two answers to the same question

Open **从摘要到结论 · 证据盲评** and select **继续练习** (Continue practice). The study contains three fictional questions with two anonymous answers each. Four answers already have scores and explanations. The workbench opens on the last question.

1. **Check the evidence.** The third abstract compares two ways of preparing medical records. Average time per record fell from 12 to 8 minutes. Did the study measure omissions? Check what each answer says about both outcomes.
2. **Rate each criterion.** Use the number keys to select a score. Press `Enter` to enter a reason and again to advance. Select text to annotate a mistake. Drafts save automatically. Press `Ctrl+Enter` to submit.
3. **Check the results.** Review all six entries in **评审清单** (Checklist). Resolve flagged items, then open **报告与成果导出 → 揭盲与模型对比** and enter the full project name. Unblinding locks the scores and moves the project to **已归档** (Archived).

| Project dashboard · Resume scoring | Model comparison · Scores and intervals |
| --- | --- |
| ![Four of six reviews are complete.](docs/screenshots/project.png) | ![Scores and 95% confidence intervals for two fictional models](docs/screenshots/comparison.png) |

Your progress survives a restart. To try again, choose **新建项目 → 完整盲评练习**. The interface defaults to Chinese. **EN · Beta** translates part of the interface.

## Import your own data

Create a project and open **材料导入** (Import). A spreadsheet with `question` and `response` columns is enough. BioReview generates missing sample IDs. Start with the [Excel template](examples/import_template.xlsx) or [CSV template](examples/import_template.csv).

For multiple answers to the same question, use one column per model. The headers identify the models after unblinding. This row produces two separate scoring tasks or one A/B comparison.

| question | evidence | Model A | Model B |
| --- | --- | --- | --- |
| Were patients more satisfied? | Waits fell by 11 minutes. No satisfaction survey was conducted. | We cannot tell. | 90% were satisfied. |

In the preview, select the question column and both answer columns. Check the evidence mapping under optional fields. Confirm your rubric before the first submission or task assignment locks the scoring structure.

If you only have questions, configure a model service under **API 与软件设置** and choose **只有题库 · 生成回答** during import. BioReview sends one request per question to each selected model. Providers may charge for these requests.

For a team study, distribute `.brtask` files through **多人协作** (Collaboration). Reviewers work independently and return `.brresult` files. The study lead merges the results and resolves disagreements. See [offline review and adjudication (Chinese)](docs/RESEARCH_CN.md).

## Read the report

Download local scores and summary statistics under **过程清单**. Choose **原始记录** for detailed Excel, CSV or JSONL files. **多人一致性** includes returned scores and adjudication decisions.

The model report offers Excel downloads and SVG charts. Paired comparisons use questions both models answered. Check the direction of each metric. Evidence consistency is a mean score, while hallucination is the proportion marked “yes”, where lower is better. The three fictional questions illustrate the analysis and cannot establish how real models perform.

**Data privacy.** The local database is unencrypted. Remove identifying details and check answers for model names before import. Optional AI features send selected content to the model service you configure.

[Backups and statistics (Chinese)](docs/V03_CN.md) · [API guide (Chinese)](docs/API_TEST_GUIDE_CN.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Code licensed under [Apache 2.0](LICENSE).
