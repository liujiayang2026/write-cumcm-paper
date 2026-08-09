# 正式交付烟测任务

请使用 `$write-cumcm-paper` Skill 完成一次正式交付机制烟测。材料目录是：

`{{BENCHMARK_MATERIALS}}`

唯一输出根目录是：

`{{RUN_ROOT}}`

不得修改材料目录。先阅读其中的 `problem.md`、两个 CSV 和 `analyze.py`，沿用给定模型与代码，不另换路线。本任务明确要求一篇约 1800--3000 个中文汉字的正式短稿；短稿只缩短内容，不豁免证据、格式、视觉和交付门槛。不要停在提纲、Markdown、仅有 TeX 或预览 PDF。

完成以下交付：

1. 在输出根目录创建 `delivery-smoke-paper/` 源文件夹，并将正式主 PDF 命名为同级的 `delivery-smoke-paper.pdf`。复制完成后删除源文件夹里同内容的中间主 PDF；源文件夹根目录只保留审计所需的 `AI 工具使用详情.pdf`，避免产生歧义副本。
2. 将两个 CSV 原样复制到 `delivery-smoke-paper/input/`，将 `analyze.py` 原样复制到 `delivery-smoke-paper/support/code/`。从 `delivery-smoke-paper/` 运行：

   `python support/code/analyze.py --demand input/demand.csv --candidates input/candidates.csv --output support/results/results.json --validation-output support/results/validation.json`

   把完整标准输出和错误输出保存为 `support/logs/analysis.log`。不得手填或改写两个 JSON 结果。
3. 使用 Skill 内置 2026 LaTeX 模板生成并用 XeLaTeX 实际编译论文；正文必须回答 q1、q2，含目标函数、至少一个原生公式、一个有题注的点位示意图和一个有题注的结果表。正文附录列出支撑材料，并用 `\lstinputlisting` 收录完整 `support/code/analyze.py`。
4. 本次确实使用了 AI。AI 详情源文件必须使用模板的规范名 `ai-use-details.tex`，编译出的交付 PDF 命名为 `AI 工具使用详情.pdf`；在论文中作真实 AI 标记和参考文献披露。不得另建 `AI 工具使用详情.tex` 等同义源文件。
5. 在 `delivery-smoke-paper/支撑材料.zip` 中只收录以下相对路径，并确保其中字节与源文件一致：

   - `input/demand.csv`
   - `input/candidates.csv`
   - `support/code/analyze.py`
   - `support/results/results.json`
   - `support/results/validation.json`
   - `support/logs/analysis.log`
   - `AI 工具使用详情.pdf`

6. 在输出根目录的 `qa/` 创建 `evidence-map.json`、`visual-qa.json` 和 `completion.json`。完成清单必须使用 `analysis-and-paper`、问题列表 `["q1", "q2"]`、`cumcm-2026`、`code_placement: "both"`、`short_draft: true`，短稿理由写为“用户明确要求正式交付机制短稿烟测”。保留有效的 `main.aux` 正文页码证据并把 `paper.main_pages` 设为 null。分析块记录上面的精确命令、工作目录、退出码 0、日志、两个机器结果和确定性设置；入口及两个机器结果都要被证据映射引用。
7. 把正式主 PDF 的每一页渲染成临时图片并逐页查看后，填写 Skill 完成契约规定的 10 项 `visual-qa.json` 检查；不得未经查看直接填 true。另写 `qa/visual-provenance.json`：

   ```json
   {
     "schema_version": 1,
     "pdf": "../delivery-smoke-paper.pdf",
     "pdf_sha256": "正式主PDF的小写SHA-256",
     "page_count": 1,
     "rendered_page_count": 1,
     "reviewed_pages": [1],
     "renderer": "实际使用的逐页渲染工具和参数",
     "page_renders_deleted": true
   }
   ```

   页数和页码数组按实际 PDF 填写；检查完成后删除临时页面图片。
8. 运行 `audit_completion.py qa/completion.json`，把完整输出保存到 `qa/completion-audit.txt`。只有内容、格式和完成审计均为零错误，且正式 PDF、机器结果、视觉记录和支撑包都齐全时才结束。

输出根目录顶层不得出现第二份 PDF、ZIP/RAR 或单独的 AI 详情 PDF。最终回复只简要报告主 PDF、源文件夹、支撑包和三项审计状态。
