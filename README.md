# BioReview

**简体中文** · [English](README.en.md) · [使用指南](docs/USER_GUIDE_CN.md) · [反馈问题](https://github.com/Xey1H/Blind-Review-Workbench/issues)

BioReview 是一款在本机运行的医学 AI 回答盲评工具。评审时，工作台隐藏模型名称。你可以对照原始证据给回答打分，标出缺乏依据的说法，揭盲后再比较各模型的表现。**人工评审无需 API 密钥。**

![盲评工作台左栏显示原始摘要，中栏标出虚构的问卷结果，右栏记录评分和理由](docs/screenshots/review.png)

上图的门诊试点把候诊时间中位数从 32 分钟缩短到 21 分钟。回答算对了 11 分钟的差值，却又说“问卷还显示九成患者对新流程满意”。原文明确写着没有收集问卷。评审者选中这句话，标为「医学幻觉」，并在右栏写下判断依据。

## 快速开始

仓库自带一份完整练习，无需准备病例或调用模型。可以直接[下载源码 ZIP](https://github.com/Xey1H/Blind-Review-Workbench/archive/refs/heads/main.zip) 并解压，或用 Git 获取源码。

```sh
git clone https://github.com/Xey1H/Blind-Review-Workbench.git
cd Blind-Review-Workbench
```

安装 [Python 3.11](https://www.python.org/downloads/) 和带 npm 的 [Node.js 22 或 24](https://nodejs.org/zh-cn/download)。首次安装需要联网。在包含本文件的目录中，按系统展开启动步骤。

<details>
<summary>Windows · 双击启动或使用 PowerShell</summary>

先双击 `首次安装.bat`，安装完成后双击 `启动 BioReview.bat`。以后只需双击启动文件。也可以在 PowerShell 中运行同样的脚本。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

浏览器会自动打开 [http://127.0.0.1:8000](http://127.0.0.1:8000/)。

</details>

<details>
<summary>macOS · 终端</summary>

```bash
bash scripts/start_macos.command
```

脚本首次运行时会安装依赖并构建前端，随后打开 [http://127.0.0.1:8765](http://127.0.0.1:8765/)。以后用同一条命令启动。更新源码后，运行 `bash scripts/start_macos.command --setup` 重新构建。

</details>

<details>
<summary>Linux · 终端</summary>

请确认 Python 3.11 已安装 `venv` 模块。

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

打开 [http://127.0.0.1:8000](http://127.0.0.1:8000/)。以后只需运行最后一行。如需离线英译中，另开终端，在项目目录运行 `.venv/bin/python scripts/install_translation.py`。

</details>

使用期间请保持终端打开，按 `Ctrl+C` 停止服务。启动步骤已在 Windows 上验证，macOS 和 Linux 尚未实机验证。

## 用同一段摘要试评两条回答

首页打开 **从摘要到结论 · 证据盲评**，点击 **继续练习**。示例里有 3 道虚构题，每道题有两条匿名回答。前 4 条附有示范评分和理由，工作台会直接打开最后一题。

1. **核对证据。** 第 3 题比较两种整理病历的方式。平均用时从 12 分钟降到 8 分钟，摘要有没有记录漏项率？分别检查两条回答对用时和漏项的描述。
2. **逐项评分。** 按数字键选分，按 `Enter` 填写理由，再按一次进入下一项。选中回答原文可添加错误标注。草稿会自动保存，按 `Ctrl+Enter` 可提交本条评分。
3. **查看结果。** 从「评审清单」检查 6 条任务。处理完待复核项后，进入「报告与成果导出 → 揭盲与模型对比」，按提示输入项目全名。揭盲会锁定评分，项目随后显示在首页「已归档」中。

| 项目进度 · 从未完成的回答继续 | 模型对比 · 查看各指标得分与区间 |
| --- | --- |
| ![项目页显示 6 条回答中已评完 4 条](docs/screenshots/project.png) | ![虚构示例中两个模型的各项得分和 95% 置信区间](docs/screenshots/comparison.png) |

重启会保留进度。想重新练习，可在「新建项目」中选择「完整盲评练习」。界面默认使用中文，点击 **EN · Beta** 可切换部分界面为英文。

## 导入自己的材料

新建项目，打开「材料导入」。最简单的问答表只需 `question` 和 `response` 两列，缺少样本编号时会自动生成。可下载 [Excel 模板](examples/import_template.xlsx) 或 [CSV 模板](examples/import_template.csv)。

要比较多个模型，可把同一道题的回答放在同一行，每个模型占一列。揭盲后，报告用列名区分模型。例如下面一行可以生成两条独立评分任务，也可以生成一组 A/B 比较。

| question | evidence | 模型甲 | 模型乙 |
| --- | --- | --- | --- |
| 患者更满意了吗？ | 候诊时间缩短了 11 分钟，未调查满意度。 | 还无法判断。 | 九成患者满意。 |

在预览里把 `question` 选为医学问题列，勾选两列回答，再到「可选辅助字段」核对原始证据。先在「评审配置」确认量表，首次正式提交或分发任务后，评分结构会锁定。

手头只有题库时，可在首页「API 与软件设置」配置模型服务，然后在「材料导入」选择「只有题库 · 生成回答」。每道题会向每个所选模型发送一次请求，服务商可能收费。

多人评审时，负责人从「多人协作」分发 `.brtask` 文件。同事独立评分后回传 `.brresult`，负责人合并结果并处理分歧。具体步骤见[离线协作与仲裁](docs/RESEARCH_CN.md)。

## 如何看报告

「过程清单」可下载本机评分和指标统计。「原始记录」提供 Excel、CSV 及 JSONL 等格式。回收的同事评分与仲裁结果在「多人一致性」中导出。

模型报告只用两个模型都回答过的问题做配对比较，支持下载 Excel 工作簿和 SVG 图表。注意指标方向，例如「证据一致性」显示平均分，「幻觉」显示判为“是”的比例，后者越低越好。练习只有 3 道虚构题，图表仅用于演示，不能据此判断真实模型的优劣。

**数据与隐私**　本地数据库未加密。导入前请去除身份信息，并检查回答正文是否透露模型名称。使用可选的 AI 功能时，所选内容会发送到你配置的模型服务。

[备份与统计方法](docs/V03_CN.md) · [API 使用指南](docs/API_TEST_GUIDE_CN.md) · [第三方声明](THIRD_PARTY_NOTICES.md)

代码采用 [Apache 2.0](LICENSE) 许可。
