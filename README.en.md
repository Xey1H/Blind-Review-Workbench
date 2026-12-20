# BioReview

[简体中文](README.md) · **English** · [Quick start](#quick-start) · [AI-assisted review](#ai-assisted-review) · [User guide (Chinese)](docs/USER_GUIDE_CN.md) · [Report an issue](https://github.com/Xey1H/Blind-Review-Workbench/issues)

BioReview lets researchers score medical AI answers without seeing which model wrote them. Read the evidence alongside each answer, highlight unsupported claims, and compare models after unblinding. **Human review runs locally and needs no API key.**

A study lead can put several models’ answers to the same questions in one spreadsheet and assign anonymous tasks. Reviewers score each response in their browser, mark the exact passage behind a concern and flag it for a second look. Once the reviews come back, the lead can inspect disagreements and record which score to use and why.

If your protocol allows AI assistance, you can ask a model to check claims against the supplied evidence. To compare human and AI judgments independently, submit your own scores first and then ask a model to apply the same rubric.

![A reviewer highlights an invented survey result and records the reason for the score alongside the original abstract.](docs/screenshots/review.png)

In this example, median waiting time fell from 32 to 21 minutes. The answer gets the 11-minute difference right, then claims that 90% of patients were satisfied. The abstract says the clinic never conducted a survey. The reviewer highlights the claim, flags it as a hallucination and explains why.

## Local research workspace

BioReview organizes offline clinical evaluation across four stages—**Design & Preparation → Calibration & Blind Review → Team Collaboration & Adjudication → Unblinding & Reproducible Results**—with both a cool-slate dark theme and a low-glare daylight light theme:

- **Study design & smart data prep**: Versioned protocol registration (frozen automatically at first submission or assignment), reusable local benchmark suites with historical anchor sampling, multi-model wide-table inspection and data quality checks (missing, duplicate, identical, truncated, privacy/model-leak redaction), and saved import mapping templates.
- **Multimodal clinical blind-review workbench**: Resizable three-pane layout, Standard / Reading / Evidence views, compact header typography & outline toggle, full keyboard workflow (press `?` for shortcuts), and paragraph-aligned offline EN→ZH translation; supports per-case **PNG / JPEG / WebP** images (local EXIF/XMP stripping) plus **ZIP batch image import** matched by sample ID or image column, lightbox viewer (zoom, pan, brightness/contrast, area box), structured laboratory tables, and turn-level multi-turn conversation annotations.
- **Dynamic rubrics & clinical safety gate**: Beyond 15 built-in criteria and 8 scoring schemes, supports **case-specific dynamic rubrics**, **conditional skip logic**, an independent **clinical safety red-flag gate**, and bidirectional annotation-to-evidence linking.
- **Multi-model queues & academic adjudication**: Local multi-model service registry (OpenAI-compatible APIs and local Ollama), persistent backend batch generation queues (custom prompts with case context, pause/resume, failed-item retry), structured claim-by-claim evidence verification, and **LLM-as-a-Judge calibration**; team workflows include pre-review calibration gates, quality monitoring dashboards, masked third-opinion / Delphi reconsideration packets, and consensus adjudication.
- **Reproducible statistics & publication figures**: Paired Wilcoxon signed-rank, McNemar, Friedman (complete blocks), exact sign tests with Holm correction, Bootstrap / Wilson 95% CIs, Bradley–Terry rankings, Cohen / linear & quadratic weighted κ, Fleiss κ, ICC(A,1), and Krippendorff’s α; specialty subgroup & safety profiles, **6 publication-grade figures (SVG & 300 DPI PNG)**, and an independent `analysis/reproduce_analysis.py` script.

> **Privacy & reproducibility**: Remote endpoints receive prompt content only when explicitly configured and authorized; redact sensitive records first. After unblinding, the default research ZIP uses effective ratings (revisions and adjudication take precedence) and omits original source files and raw review prose unless explicitly included. Extract the ZIP and run `python analysis/reproduce_analysis.py` (Python 3 + NumPy only) to independently verify all summary tables and p-values.

## Choose a review design

| Research question | What to do | What you get |
| --- | --- | --- |
| Which model stays closest to the evidence? | Score one answer at a time against a common rubric. | Score distributions, model means and paired differences on shared questions |
| Which answer do reviewers prefer? | Compare A and B with balanced positions. Reviewers can also choose a tie or reject both. | Wins, losses, ties, both rejected and the win rate among decisive comparisons |
| Where do models make mistakes? | Highlight a passage and record the error type and severity. Each study can define its own categories. | Error counts by model and annotations linked to the original wording |
| Do reviewers apply the rubric consistently? | Assign overlapping tasks to several reviewers and inspect disagreements. | Individual scores, applicable agreement coefficients and adjudication notes |

**Estimate the workload.** With 100 questions and five models, scoring each answer separately gives 500 tasks. Comparing every pair gives ten comparisons per question, or 1,000 tasks. Before distributing them, create a small pilot under **项目设置与备份** to test the rubric and estimate review time.

## AI-assisted review

New studies default to **strict blind review**. The workbench makes no model calls in this mode. Choose **AI-assisted review** for help while scoring, or **independent human and AI review** to compare judgments after the human reviewer submits a score.

### Four ways to use the assistant

The waiting-time example illustrates the four actions in the rating panel.

| Action | When to use it | Example |
| --- | --- | --- |
| Check claims against supplied evidence | A number or citation seems questionable. | The 11-minute reduction checks out. Is there survey evidence for the 90% satisfaction claim? |
| Explain medical text | You need to interpret a term or study outcome. | What does median waiting time measure? How does it differ from patient satisfaction? |
| Edit the reviewer’s rationale | You have a score and rough notes. | Turn “difference correct, no survey” into a draft explanation for the reviewer to check. |
| Suggest rubric criteria | A recurring issue comes up during a pilot. | Propose a criterion for claims about outcomes the study never measured. |

The evidence check uses the material supplied with the task. It does not search PubMed or open bookmarks. Reviewers decide whether to adopt suggested criteria and submit their own scores.

### When the reviewer and the model disagree

Both may flag a hallucination yet disagree on how closely the answer follows the evidence. These screenshots use **simulated model responses**. The left panel identifies the missing evidence. The right panel shows a human score of 1 and an AI score of 2 for evidence consistency. BioReview flags the task for a second look in **结果复核**.

| Assisted review · Evidence and limitations | Independent review · Scores and disagreements |
| --- | --- |
| ![The assistant notes that the clinic collected no satisfaction survey data.](docs/screenshots/ai-assistance.png) | ![The comparison highlights a one-point difference in evidence consistency.](docs/screenshots/ai-comparison.png) |

In **人机独立评价**, submit your score first. Return to that task and click **运行并锁定原始医生评分**. **This locks the original human score before sending the request.** The score can remain locked if the request fails. Retry the request or use **建立复核评价** to save a separate revision.

<details>
<summary>Connect a model, check a claim and find the results</summary>

1. Under **API 与软件设置**, enter the service URL, model name and any required key. Choose a model that supports Chat Completions and JSON output. You can also connect a local Ollama server. The connection test sends only a fixed test message.
2. In the project, open **评审配置 → 评价模式** and select **AI 辅助评审**. Scroll down the rating panel in the workbench and choose **基于提供证据核查**.
3. Check that your protocol permits sharing the material, authorize the request and click **运行**. The model receives the question, context, anonymous answer or pair, evidence, reference answer, instructions and rubric. Editing a rationale also sends the reasons you entered.
4. The result appears below the Run button. Reopen the task and expand **独立保存的 AI 记录** to see past results. To export them, download the full Excel workbook under **报告与成果导出 → 原始记录** and open the **AI辅助记录** sheet. The human checklist excludes AI scores.

Try the [six fictional test cases](examples/api_test_review_set.csv) with the [API walkthrough (Chinese)](docs/API_TEST_GUIDE_CN.md).

</details>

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
| ![The project highlights Continue practice with two reviews left.](docs/screenshots/project.png) | ![Scores and 95% confidence intervals for two fictional models](docs/screenshots/comparison.png) |

Your progress survives a restart. To try again, choose **新建项目 → 完整盲评练习**. The interface supports full **ZH / EN** switching alongside independent dark and soft light workspace themes.

## Import your own data

Create a project and open **材料导入** (Import). A spreadsheet with `question` and `response` columns is enough. BioReview generates missing sample IDs. Start with the [Excel template](examples/import_template.xlsx) or [CSV template](examples/import_template.csv).

For multiple answers to the same question, use one column per model. The headers identify the models after unblinding. This row produces two separate scoring tasks or one A/B comparison.

| question | evidence | Model A | Model B |
| --- | --- | --- | --- |
| Were patients more satisfied? | Waits fell by 11 minutes. No satisfaction survey was conducted. | We cannot tell. | 90% were satisfied. |

In the preview, select the question column and model answer columns, run the interactive quality check panel for missing rows, duplicates or privacy clues, and verify optional fields such as evidence or image filenames. For multimodal studies, use **Batch import case images (ZIP)** after importing tasks to link PNG/JPEG/WebP files by sample ID or image column (with automatic EXIF/XMP metadata stripping). Confirm your rubric before the first submission or task assignment locks the scoring structure.

If you only have questions, register one or more model services under **API & settings** (including local Ollama), then use the persistent batch generation queue during import with custom system prompts and case context templates, pause/resume controls, and failed-item retries. Each selected model receives one request per question, and remote providers may charge for these requests.

## Rubrics and team review

**Scoring and reading.** Start with a template or choose from 15 built-in criteria and define your own scoring options. For example, rate evidence consistency on a five-point scale and record hallucination as yes or no. You can require reasons for low scores and allow “not applicable” or “cannot judge”. Offline English-to-Chinese translation displays the translation alongside the original without a model API.

**Assignment and return.** Under **多人协作**, enter reviewer IDs and the number of reviewers per task. BioReview balances assignments. Each reviewer receives a separate `.brtask` file, can send a `.brprogress` snapshot and returns a `.brresult` file on completion. Progress reflects the last file the lead imported. Devices do not sync automatically.

**Quality checks & adjudication.** Use pre-review calibration gates, embedded repeat tasks, or reference gold scores frozen by the lead. Resolve disagreements with a consensus score, a selected reviewer rating, or by exporting masked third-opinion / Delphi reconsideration packets. Original ratings and agreement statistics remain intact. See [offline review and adjudication (Chinese)](docs/RESEARCH_CN.md).

## Read the report

Open **报告与成果导出** and choose the file that fits your analysis.

| What you need | Where to find it |
| --- | --- |
| Missing scores, means and sample variances for local reviews | **过程清单** · Excel checklist |
| Reasons, revisions and error annotations | **原始记录** · Full workbook or JSONL, plus long-format CSV for statistical analysis |
| Individual ratings and adjudication decisions | **多人一致性** · Excel workbook |
| Model comparisons, safety profile, subgroups & judge validation | **Unblinding & comparison** / **Judge validation** · Excel report, 6 SVG / 300 DPI PNG figures, methods draft and reproducible ZIP with `reproduce_analysis.py` |

Paired comparisons use questions both models answered. Check the direction of each metric. Evidence consistency is a mean score, while hallucination is the proportion marked “yes”, where lower is better. The three fictional questions illustrate the analysis and cannot establish how real models perform.

## Data and privacy

The import preview scans locally for potential personal identifiers and model names. After redaction, check the text and attachments manually. Before generating answers or using AI review, verify the service address and your study’s data-sharing permissions.

The local database and automatic snapshots are unencrypted. To move a study, export an encrypted `.bioreview` backup from **项目设置与备份 → 项目备份** and restore it under **导入与回收站** on the new device. The research ZIP is for analysis and cannot restore a project.

[Backups and statistics (Chinese)](docs/V03_CN.md) · [API guide (Chinese)](docs/API_TEST_GUIDE_CN.md) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Code licensed under [Apache 2.0](LICENSE).
