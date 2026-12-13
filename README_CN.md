# BioReview

[English](README.md) · 简体中文 · [快速开始](#快速开始)

BioReview 是一款在本机运行的医学 AI 回答盲评工具。评审时，工作台隐藏模型名称。你可以对照原始证据给回答打分，标出缺乏依据的说法，揭盲后再比较各模型的表现。**人工评审无需 API 密钥。**

![左栏摘要说明没有收集满意度问卷，中栏标出了回答虚构的调查结果，右栏记录评分和理由。](docs/screenshots/review.png)

## 快速开始

安装 [Python 3.11](https://www.python.org/downloads/) 和带 npm 的 [Node.js 22 或 24](https://nodejs.org/zh-cn/download)。[下载源码 ZIP](https://github.com/Xey1H/Blind-Review-Workbench/archive/refs/heads/main.zip) 并解压，打开包含本文件的项目目录。首次安装需要联网。

### Windows

先双击 `首次安装.bat`，安装完成后双击 `启动 BioReview.bat`，浏览器会打开 [BioReview](http://127.0.0.1:8000)。以后只需双击启动文件。

### macOS

在项目目录打开终端，运行以下命令。脚本首次运行时会安装依赖，随后打开 [BioReview](http://127.0.0.1:8765)。

```bash
bash scripts/start_macos.command
```

### Linux

在项目目录运行以下命令，然后打开 [BioReview](http://127.0.0.1:8000)。以后只需运行最后一行。

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Linux 如需离线英译中，另运行 `.venv/bin/python scripts/install_translation.py`。

使用期间请保持终端打开，按 `Ctrl+C` 停止服务。以上步骤仅在 Windows 上实机验证过。

## 试评两条回答

打开 **从摘要到结论 · 证据盲评**，点击 **继续练习**。示例里有 3 道虚构题，每道题都由两个虚构模型分别作答。前 4 条附有示范评分和理由。评完剩下的 2 条，在 **报告与成果导出** 中确认揭盲，即可查看模型对比。揭盲后评分会锁定。

| 项目进度 | 揭盲后的模型对比 |
| --- | --- |
| [![已完成 6 条回答中的 4 条，项目页高亮下一步](docs/screenshots/project.png)](docs/screenshots/project.png) | [![虚构练习中两个模型的各项得分及 95% 置信区间](docs/screenshots/comparison.png)](docs/screenshots/comparison.png) |

准备自己的研究时，可按 [Excel 模板](examples/import_template.xlsx) 或 [CSV 模板](examples/import_template.csv) 整理材料。选好量表后，可以独立评分，也可以通过离线任务包邀请同事评审。结果支持导出为 Excel、CSV 或 JSONL。界面默认使用中文，点击 **EN · Beta** 可切换部分界面为英文。

**数据隐私**　本地数据库未加密，请在导入前去除身份信息。使用可选的 AI 功能时，所选内容会发送到你配置的模型服务。

[使用指南](docs/USER_GUIDE_CN.md) · [反馈问题](https://github.com/Xey1H/Blind-Review-Workbench/issues) · [Apache 2.0 许可](LICENSE) · [第三方声明](THIRD_PARTY_NOTICES.md)
