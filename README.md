<div align="center">

# BioReview

**本地离线运行的医学 AI 回答盲评与临床评测工作台**

[![License](https://img.shields.io/badge/License-Apache_2.0-2563eb.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab.svg)](https://www.python.org/downloads/)
[![Vue](https://img.shields.io/badge/Vue-3.5-42b883.svg)](https://vuejs.org/)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-475569.svg)](#快速开始)
[![Local First](https://img.shields.io/badge/Local--First-No%20Login%20%C2%B7%20No%20Cloud-0f172a.svg)](#数据安全与隐私边界)

**简体中文** · [English](README.en.md) · [快速开始](#快速开始) · [核心功能](#核心功能) · [数据格式](#数据格式与导入规范) · [统计与复现](#统计分析与独立复现) · [使用指南](docs/USER_GUIDE_CN.md) · [反馈问题](https://github.com/Xey1H/Blind-Review-Workbench/issues)

</div>

---

做医学大模型人工评测时，用 Excel 往往撑不过 30 道题：列名一不小心就暴露模型身份，多人汇总容易互相覆盖，想追溯“两位医生为什么在这一题打了不同分、原文哪句话出了幻觉”更要翻半天表格。线上众包或问卷平台又很难让医院里的脱敏病例放心上传。

**BioReview** 是一套跑在自己电脑上的离线盲评工具。你把待评问题和各模型回答导入本机，系统自动隐藏模型来源并打乱顺序；评审医生在浏览器里对照原始病历、文献摘要或影像逐项打分、划词标错；评审结束后再统一回收、仲裁分歧、揭盲统计，并直接导出可用于论文 *Methods* 和补充材料的图表与独立 Python 复现脚本。

> **人工盲评全程本地运行，无需注册账号，无需部署服务器，也不需要任何 API 密钥。**

![盲评工作台：左栏显示原始摘要，中栏标出虚构的问卷结果，右栏逐项记录评分和理由](docs/screenshots/review.png)

*上图是内置练习中的一道题：原始摘要记录新流程把候诊时间中位数从 32 分钟降到 21 分钟，但明确写着“没有收集满意度问卷”。待评回答算对了 11 分钟差值，却编造了“九成患者满意”。评审者在正文中划出这句话标为「医学幻觉」，并在右栏写下判断依据。*

---

## 目录

- [为什么选择 BioReview](#为什么选择-bioreview)
- [核心功能](#核心功能)
- [快速开始](#快速开始)
- [3 分钟上手内置练习](#3-分钟上手内置练习)
- [数据格式与导入规范](#数据格式与导入规范)
- [AI 辅助核查与人机独立评价](#ai-辅助核查与人机独立评价)
- [多人离线协作、校准与仲裁](#多人离线协作校准与仲裁)
- [统计分析与独立复现](#统计分析与独立复现)
- [键盘快捷键](#键盘快捷键)
- [数据安全与隐私边界](#数据安全与隐私边界)
- [项目结构与本地开发](#项目结构与本地开发)
- [引用与许可](#引用与许可)

---

## 为什么选择 BioReview

| 实际评测痛点 | Excel / 表格手工盲评 | 线上问卷 / 通用标注平台 | BioReview（本机离线） |
| --- | --- | --- | --- |
| 病例与数据隐私 | 容易在微信/邮件中散落原表 | 数据需上传第三方服务器 | 全部数据留在本地 SQLite，支持 AES-256-GCM 加密备份 |
| 严格盲态与防泄密 | 文件名/列名/正文模型名常露馅 | 需手工重排和清洗 | 导入前扫描隐私与模型线索，强制匿名编号与随机打乱 |
| 临床阅读与多模态 | 单元格塞满长文本，看图极难 | 缺少医学检验与看片工具 | 三栏自由拖拽、病例影像灯箱（剥离 EXIF）、检验卡、多轮对话标注 |
| 复杂医学量表 | 难以约束“低分必填理由”和跳题 | 定制成本高 | 内置 15 项医学指标、条件跳题、病例专属动态 Rubric、安全红线 |
| 多人协作与仲裁 | 合并分歧和算一致性全靠写脚本 | 依赖外网账号权限 | 离线分发 `.brtask` / `.brprogress` / `.brresult`，支持第三人盲审 |
| 论文统计与复现 | 另写 R/Python 脚本，口径易错 | 通常只给简单均值 | 内置配对非参数检验、6 类矢量图及独立 `reproduce_analysis.py` |

---

## 核心功能

### 1. 围绕研究周期组织的本地工作区
- **四阶段项目视图**：按「研究准备 → 校准与人工盲评 → 多人协作与仲裁 → 揭盲与研究结果」展开；项目首页按「进行中 / 已归档」管理，并自动高亮当前最合适的下一步操作。
- **暗色 / 浅色双护眼主题**：深石板冷灰暗色与低眩光浅灰纸面双主题独立切换，不刺眼；支持中英文（`ZH / EN`）界面切换。
- **版本化研究方案与安全解锁**：可在项目内登记研究目的、纳入排除标准、盲法、随机种子与预设统计方法，首次正式提交或分发时自动冻结版本；单人本地项目在分发和揭盲前支持自动快照后安全解锁，方便补录新模型或修正导入错误。

### 2. 临床多模态盲评工作台
- **可调布局与三种视图**：支持鼠标/键盘拖动三栏分隔线并自动记忆宽度；提供「标准三栏」「沉浸阅读（收起右栏）」「证据对照（原文与回答等宽并排）」三种视图，排版设置与长文目录收纳在标题栏，不挤占正文。
- **病例级影像与结构化病历**：支持每道题单独上传或通过 ZIP 批量关联 **PNG / JPEG / WebP** 医学影像（纯本地剥离 EXIF/XMP/IPTC 元数据），左栏内嵌看片灯箱（滚轮缩放、拖拽平移、明暗/对比度调节、病灶区域框选）；支持结构化临床检验指标卡（自动标出异常值）及多轮医患问诊逐轮标注。
- **双向证据定位与离线英译中**：划词标注错误后支持“点高亮跳标注卡”与“点标注卡滚回原句”双向定位，并可绑定左侧原始证据片段；自动提示回答中未出现在原始证据里的引文/数字；内置本机离线英译中（CTranslate2，无需 API），支持原文 / 逐段对照 / 中文三态切换与项目术语表。

### 3. 动态量表、条件跳题与临床安全红线
- **8 种评分类型**：支持 3/4/5/7 级等级评分、是非判断、多分类、数值评分、A/B 偏好、条目式 Rubric、多选错误分类与自定义选项，可细粒度控制「必填」「低分或风险项必填理由」「允许不适用/无法判断」。
- **条件跳题（Skip Logic）**：直接通过下拉菜单设置前置指标的触发选项（例如「存在医学幻觉 = 否」时自动跳过后续幻觉细分指标），减少医生无效点击。
- **病例专属动态核查（一题一 Rubric）**：类似 HealthBench 范式，可在表格 `rubric` 列为每道病例单独附带加权得分点与禁忌扣分项，工作台按题动态渲染核查清单并折算标准化分数。
- **临床安全红线评估**：独立记录「无明显危害 / 轻中度潜在风险 / 严重或致命患者伤害风险」，揭盲报告单独列出各模型红线触发率，防止致命错误被平均分稀释。

### 4. 智能数据准备、基准题库与多模型批量生成
- **宽表预检与清洗**：支持 `.xlsx`、`.csv`（UTF-8 / GB18030）、`.json`、`.jsonl`、`.md`。上传多模型横向对比表后自动推断问题列、回答列与辅助材料，预检缺失、重复、雷同、过短与疑似截断回答，支持勾选跳过/合并/脱敏清洗、导出清洗表及保存/复用字段映射模板。
- **本地标准评测集与历史锚题**：可将清洗好的题目保存为本地基准集供新模型回归复用，并支持从已揭盲同源项目中按比例抽取历史锚定题混入新盲评。
- **多模型服务与持久化队列**：在「API 与软件设置」统一管理多个模型配置（支持 DeepSeek、通义千问、OpenAI、本机 Ollama 及任意 OpenAI 兼容接口，支持编辑、删除与连接测试）；题库批量生成采用后端 SQLite 持久化队列，支持 `{{context}}` + `{{question}}` 提示词模板、并发控制、暂停/继续、失败单条重试及 Token/成本估算。

---

## 快速开始

### 方式一：免安装便携版（推荐给临床评审者）

如果你只需要打开别人发来的 `.brtask` 任务包进行盲评，或不想配置 Python/Node 环境，可直接使用单文件可执行版：

- **从 GitHub Releases 下载**（发布 tag `v*` 后由 [GitHub Actions](.github/workflows/release.yml) 自动构建）：
  - `BioReview-<平台>`：完整研究版（包含导入、分配、统计与导出）。
  - `BioReview-Reviewer-<平台>`：轻量评审端（约 38 MB，仅保留导入 `.brtask`、盲评打分、复核与导出 `.brresult` / `.brprogress`）。
- **自行在本地打包单文件版**：
  ```bash
  # 先完成下方依赖安装和前端构建，并安装 PyInstaller
  python -m pip install pyinstaller
  python scripts/build_desktop.py             # 构建完整版 -> release/BioReview(.exe)
  python scripts/build_desktop.py --reviewer  # 构建轻量评审端 -> release/BioReview-Reviewer(.exe)
  ```

双击可执行文件后会自动在 `127.0.0.1` 启动本地服务并打开浏览器，数据保存在系统用户应用目录中（Windows `%LOCALAPPDATA%\BioReview`，macOS `~/Library/Application Support/BioReview`，Linux `~/.local/share/BioReview`）。

### 方式二：源码一键启动（适合研究者与二次开发）

需要本机已安装 **Python 3.11+** 和 **Node.js 20+**（含 `npm`）。首次安装需要联网拉取依赖。

```sh
git clone https://github.com/Xey1H/Blind-Review-Workbench.git
cd Blind-Review-Workbench
```

<details open>
<summary><b>Windows（双击或 PowerShell）</b></summary>

直接双击根目录的 `首次安装.bat`，完成后双击 `启动 BioReview.bat`（以后只需双击后者）。也可在 PowerShell 中运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
# 如果校园网较慢、暂不需要 148 MB 离线翻译模型，可加 -SkipTranslation：
# powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1 -SkipTranslation

powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

启动后自动打开 [http://127.0.0.1:8000](http://127.0.0.1:8000/)。

</details>

<details>
<summary><b>macOS（终端一键启动）</b></summary>

```bash
bash scripts/start_macos.command
# 暂不下载离线翻译模型可运行：bash scripts/start_macos.command --skip-translation
```

首次运行会自动创建 `.venv`、安装依赖、构建前端并打开 [http://127.0.0.1:8765](http://127.0.0.1:8765/)。拉取新代码后运行 `bash scripts/start_macos.command --setup` 重新构建。

</details>

<details>
<summary><b>Linux（终端一键启动）</b></summary>

请先确认系统已安装 `python3-venv`：

```bash
bash scripts/start_linux.sh
# 暂不下载离线翻译模型可运行：bash scripts/start_linux.sh --skip-translation
```

启动后自动打开 [http://127.0.0.1:8765](http://127.0.0.1:8765/)。如需后续单独补装离线英译中模型，运行 `.venv/bin/python scripts/install_translation.py`。

</details>

> 运行期间请保持终端窗口开启，按 `Ctrl+C` 停止服务。Windows 已完成完整实机验证；macOS 与 Linux 已提供对应一键启动脚本与 GitHub Actions 构建配置。

---

## 3 分钟上手内置练习

首次打开软件，首页自带虚构练习项目 **「从摘要到结论 · 证据盲评」**（3 道题 × 2 个模型 = 6 条任务，前 4 条附示范评分，直接从第 5 条开始），无需准备病例或配置 API：

1. **打开工作台**：点击该项目进入工作空间，高亮卡片会提示「继续练习 · 剩余 2 条」。
2. **核对证据并评分**：左栏阅读虚构摘要，中栏检查回答是否存在编造，划词添加错误标注；右栏用数字键选分、`Enter` 写理由并推进、`Ctrl+Enter` 提交。
3. **检查与揭盲**：在「评审清单」与「结果复核」检查漏项与标记，随后进入「报告与成果导出 → 揭盲与模型对比」输入项目全名完成揭盲，查看核心结论速览、统计检验与矢量图表。

| 项目导航 · 状态驱动下一步 | 揭盲报告 · 模型均值、区间与配对检验 |
| --- | --- |
| ![项目主页突出显示下一步操作](docs/screenshots/project.png) | ![虚构示例中两个模型的各项得分和 95% 置信区间](docs/screenshots/comparison.png) |

---

## 数据格式与导入规范

### 1. 最简问答表与多模型宽表

最简导入只需 `question` 和 `response` 两列（缺失 `sample_id` 会自动生成），可下载 [Excel 模板](examples/import_template.xlsx) 或 [CSV 模板](examples/import_template.csv)。要横向比较多个模型，将同一道题的不同模型回答放在同一行、每个模型占一列（揭盲后列名即作为模型标识）：

| sample_id | question | evidence | specialty | rubric | 模型甲 | 模型乙 |
| --- | --- | --- | --- | --- | --- | --- |
| C001 | 患者更满意了吗？ | 候诊中位数从 32 分降至 21 分，未调查满意度。 | 研究方法 | 指出未测满意度(+3); 编造调查比例(-5) | 摘要未收集满意度，无法判断。 | 问卷显示九成患者满意。 |

- **单回答评分**：上表 1 行生成 2 条匿名任务（随机打乱顺序）。
- **A/B 比较**：上表 1 行生成 1 组左右位置自动平衡的 A/B 对比任务（支持 2–8 个模型列自动两两配对）。
- **病例专属动态 Rubric**：在量表编辑器勾选「病例专属动态核查」后，工作台会自动解析每行 `rubric` 列中的 `要点(+权重); 禁忌(-权重)` 或 JSON 数组。

### 2. 多模态病例影像 ZIP 批量导入

导入文本任务后，可在「材料导入 → 批量导入病例影像包（ZIP）」上传包含 `.png / .jpg / .jpeg / .webp` 的压缩包：
- **按表格影像列匹配**：若原表有 `images` / `image` / `image_file` / `影像` / `病例图` 列（支持逗号或分号分隔多个文件名），系统精确匹配对应文件；
- **按样本编号前缀匹配**：无需额外列，直接将图片命名为 `C001.jpg`、`C001_1.png`、`C001-ecg.webp`，系统自动挂载到 `sample_id = C001` 的任务下，并自动剥离 EXIF/XMP/IPTC 隐私元数据。

---

## AI 辅助核查与人机独立评价

新项目默认处于 **严格独立盲评** 模式，工作台不向任何外部地址发送数据。若研究方案允许，可在「评审配置 → 评价模式」中按需切换：

- **AI 辅助评审**：支持「基于提供证据核查（输出逐句 `支持 / 证据不足 / 与材料不符` 结构化表格，点击双栏定位并可一键转错误标注草稿）」「解释医学文本」「整理医生理由」「提取建议评价规则」。
- **人机独立评价**：医生必须先提交并锁定原始人工评分，随后才允许调用模型按同一量表独立评分；分歧项自动进入「结果复核」，揭盲后可在 **「人机裁判校准（Judge Validation）」** 页签定量计算人机一致率、Kappa/ICC、混淆矩阵及 AI 裁判的长度偏见。

| AI 辅助评审 · 核查证据缺口 | 人机独立评价 · 对照评分分歧 |
| --- | --- |
| ![辅助核查指出原文未调查满意度](docs/screenshots/ai-assistance.png) | ![独立评价面板标出了证据一致性的评分分歧](docs/screenshots/ai-comparison.png) |

详见 [API 配置与测试指南](docs/API_TEST_GUIDE_CN.md) 与内置测试集 [examples/api_test_review_set.csv](examples/api_test_review_set.csv)。

---

## 多人离线协作、校准与仲裁

整个协作流程通过加密/摘要校验的离线文件交换完成，适合医院内网或跨科室合作：

1. **前置校准门禁（可选）**：在「评审配置 → 前置校准与质控」通过可视化表单（或直接从已导入任务勾选）配置 3–10 道带参考评分和解析的校准题；评审者完成练习并对照参考解析后解锁正式盲评，校准记录与正式统计隔离。
2. **均衡分配与进度回收**：在「多人协作」填写评审者编号、每题重叠人数、每人重复题数（测自身一致性）及可选负责人金标准，下载每人独立的 `.brtask` 文件。评审者在首页点击「打开任务包」即可导入，中途可回传 `.brprogress` 同步进度，完成后交回 `.brresult`。
3. **质量看板与第三人仲裁**：合并结果后自动展示平均/中位用时、快评预警、评分分布偏移、重复题与金标准符合率。遇到分歧时，可**直接采用某位评审者评分**、**录入自由共识分值并合并标注**，或一键导出**匿名第三人盲审包（Tie-Breaker）** / **德尔菲二轮复议包**给高年资专家裁决。详见 [离线协作与仲裁说明](docs/RESEARCH_CN.md)。

---

## 统计分析与独立复现

所有统计检验与图表均基于 Python 标准库 + `numpy` 在本机完成，按同一问题聚合配对，不把重复测量误当作独立样本：

- **描述统计与区间**：均值、中位数、SD、Q1/Q3/IQR；按问题重抽样的 Bootstrap 95% 置信区间（2000 次，固定种子）与二元/胜率 Wilson 95% 区间。
- **假设检验与多重校正**：双侧精确符号检验、配对 Wilcoxon 符号秩检验、二分类配对 McNemar 检验、多模型完整区组 Friedman 检验、Holm 多重比较校正、标准化效应量（Cliff's $\delta$、配对 Cohen's $d_z$、OR），以及连通图 L2 正则化 Bradley–Terry 排名。
- **一致性与亚组**：Cohen $\kappa$、线性与二次加权 $\kappa$、Fleiss $\kappa$、双向绝对一致 `ICC(A,1)`，以及适配不完全区组分配缺失矩阵的 **Krippendorff's $\alpha$（附 Bootstrap 95% CI）**；支持按 `specialty`（医学专科）等标签分层切片。
- **论文级图表与零黑盒复现包**：报告页提供「核心结论速览」和 **6 类学术矢量图表**（均值与区间、热力图、Likert/箱线图、A/B 胜率矩阵、错误与安全红线图、森林图），支持中英图题与 **SVG / 300 DPI PNG** 导出。导出的科研 ZIP 包含：
  - `report.html`、`methods_zh.md` / `methods_en.md`、`statistics.xlsx`、`figures/*.svg`
  - `data/`（脱敏后的有效评分长表与标注汇总）与 `protocol_and_metadata.json`
  - `analysis/reproduce_analysis.py`：解压后在包根目录运行 `python analysis/reproduce_analysis.py`（仅需 Python 3 + NumPy）即可脱离 BioReview 独立重算并核对全部统计结果。

---

## 键盘快捷键

在工作台按 `?` 可随时查看完整快捷键与当前量表标准：

| 快捷键 | 功能 | 快捷键 | 功能 |
| --- | --- | --- | --- |
| `1–9` / `0` | 选择评分分档 | `Alt + ← / →` | 切换上一条 / 下一条任务 |
| `N` / `U` | 标记「不适用」/「无法判断」 | `F` | 标记 / 取消「待复核」 |
| `Enter` | 填写评价理由 / 进入下一指标 | `/` | 打开回答内搜索 |
| `Shift + Enter` | 在理由输入框内换行 | `[` / `]` | 切换标准 / 阅读 / 对照视图 |
| `Ctrl + Enter` | 校验并提交当前任务评价 | `Ctrl + Z` / `Esc` | 撤销标注 / 退出全屏或关闭弹窗 |

---

## 数据安全与隐私边界

- **本地优先**：默认严格盲评、离线翻译、病例影像清洗（剥离 EXIF/XMP/IPTC）及统计导出均在本机完成。只有当你明确配置并勾选授权使用远程模型 API 时，对应请求内容才会发往你填写的服务地址。
- **本机数据库与跨机备份**：本地工作库（SQLite）和自动快照文件未加密，请做好本机磁盘权限保护。需要换电脑或长期归档时，请在「项目设置与备份 → 项目备份」使用口令导出 **AES-256-GCM + scrypt** 加密的 `.bioreview` 备份文件（导出前会自动执行静默完整性校验）。
- **默认导出脱敏口径**：揭盲后默认科研 ZIP 使用有效评分（复核/仲裁优先），不包含原始导入文件和评审明细原文；如需附带原件需手动勾选确认。共享给合作者前仍请复核自由文本方案、模型名与小样本再识别风险。

---

## 项目结构与本地开发

```text
Blind-Review-Workbench/
├── backend/                  # FastAPI + SQLite 后端（导入清洗、多模型队列、统计检验、SVG 图表与复现包）
├── frontend/                 # Vue 3 + TypeScript + Vite 前端（四阶段工作区、多模态工作台、双主题）
├── scripts/                  # 三端启动脚本（setup.ps1 / start_macos.command / start_linux.sh）与 PyInstaller 打包
├── tests/                    # 47 项后端单元测试（含离线翻译、多格式影像、统计精度与复现脚本验证）
├── examples/                 # 内置练习数据与 Excel/CSV 导入模板
├── docs/                     # 中文使用指南、协作仲裁规范、API 指南与界面截图
└── .github/workflows/        # Windows / macOS / Linux 三端便携包自动构建发布流水线
```

运行全量本地验证：

```bash
# 后端单元测试（47 项）
.venv/bin/python -m unittest discover -s tests -v     # Windows 用 .venv\Scripts\python.exe

# 前端类型检查、构建与评分流测试
npm --prefix frontend run build
node frontend/test-review-flow.cjs

# 可选：Playwright 端到端浏览器回归测试
.venv/bin/python scripts/test_ui.py
```

更多专题文档：[使用指南](docs/USER_GUIDE_CN.md) · [备份与统计说明](docs/V03_CN.md) · [离线协作与仲裁](docs/RESEARCH_CN.md) · [API 测试指南](docs/API_TEST_GUIDE_CN.md) · [第三方声明](THIRD_PARTY_NOTICES.md)

---

## 引用与许可

如果在医学 AI 评测研究或论文中使用了 BioReview，可按如下格式引用本仓库：

```bibtex
@software{bioreview_workbench,
  title  = {BioReview: Local-First Blind-Review Workbench for Medical AI Evaluation},
  author = {Xey1H},
  url    = {https://github.com/Xey1H/Blind-Review-Workbench},
  license = {Apache-2.0}
}
```

欢迎提交 [Issue](https://github.com/Xey1H/Blind-Review-Workbench/issues) 或 Pull Request。本项目采用 [Apache License 2.0](LICENSE) 开源许可。
