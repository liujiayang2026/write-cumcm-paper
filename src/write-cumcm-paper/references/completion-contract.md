# 写作完成契约

本 Skill 只允许 `writing` 模式。建模、结果计算、包定稿和独立核验任务属于
`F:\train`，不得通过完成清单绕过职责边界。

## 输入门禁

开始写作前运行：

```powershell
python F:\train\scripts\validate_process_intake.py <package> --ready-for-writing
```

失败时停止。通过后，证据映射只能引用批准包 manifest 声明的 final/source
材料以及写作工作区内的论文、审计和交付产物，不得引用 `process/`。

## completion.json

`qa/completion.json` 至少声明：

- `schema_version: 1`
- `mode: "writing"`
- `questions`
- `paper`
- `evidence_map`

不得出现 `analysis` 或 `verification` 对象。`paper` 记录规则集、短稿状态、
TeX、PDF、编译日志、正文页数证据、代码位置、AI 详情、支撑包、视觉 QA、
逻辑审计、内容审计和格式审计。

## 证据映射

每个会进入正文的结果模型或关键主张必须有一行，字段覆盖：题目要求、数据、
变量、假设、模型、推导、求解、结果、解释、验证方法、验证产物、局限、直接
答案及链路状态。所有状态必须忠实继承批准包；写作端不得把“未验证”升级为
“已核对”，也不得现场生成缺失验证。

## 真实门禁

`audit_completion.py` 不相信手填的“已通过”状态。它现场调用
`audit_logic.py`、`audit_paper.py` 和 `audit_format.py`，并核对 PDF、页码、
视觉 QA、逻辑审计、支撑包和证据文件。任何非零错误都阻止交付。

字数不参与逻辑审计判定，只作为异常压缩或冗余诊断。若规则集为
`cumcm-2026`，使用 `code_placement: "both"`；普通审阅稿按 delivery profile
使用 support-only 代码位置。

## 写作端失败处理

- 缺少 approved gate：退回 `F:\train`。
- final 与题面冲突、结果缺失或验证不足：记录具体缺口并退回 `F:\train`。
- 论文表达或排版缺陷：在写作工作区修复并重新跑全部审计。
- 任何需要改模型、改数值、运行代码或选择路线的问题：不得在本 Skill 内解决。
