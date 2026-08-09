# 结构化完成协议

完整论文交付或独立核验任务必须生成 `qa/completion.json`，并通过 `scripts/audit_completion.py`。协调器不相信手填的“已通过”状态，而是现场调用 `audit_logic.py`、`audit_paper.py` 和 `audit_format.py`，同时核对逻辑链、证据、分析产物与视觉检查记录。

完成清单固定放在任务根目录的 `qa/` 中。所有路径相对 `completion.json` 所在目录书写，不使用绝对个人路径；可以使用 `../` 引用同一任务根目录中的论文、输入和支撑材料，但不得越出任务根目录。

## 任务模式

- `writing`：只使用用户已有模型和结果，不产生进入论文的新数值。必须交付论文和证据映射，可以保留说明充分的 `未验证` 缺口。
- `analysis-and-paper`：本次新计算了任何进入论文的模型或数值。除论文外，必须保存分析入口、命令、成功日志、机器结果和随机性记录。
- `verification`：交付目标是独立核验既有主张，不要求论文，但核验入口、日志和结果必须位于隔离核验工作区；不得以 `未验证` 宣告核验完成。

若既核验又写论文，使用 `analysis-and-paper`。不能用 `writing` 绕过本次新计算结果的可复用产物门禁。

## 完成清单示例

```json
{
  "schema_version": 1,
  "mode": "analysis-and-paper",
  "questions": ["q1", "q2", "q3", "q4"],
  "paper": {
    "ruleset": "cumcm-2026",
    "short_draft": false,
    "tex": "../project2_v3/main.tex",
    "pdf": "../project2_v3.pdf",
    "log": "../project2_v3/main.log",
    "aux": "../project2_v3/main.aux",
    "main_pages": null,
    "code_placement": "both",
    "ai_details_tex": "../project2_v3/ai-use-details.tex",
    "ai_details_pdf": "../project2_v3/AI 工具使用详情.pdf",
    "support_archive": "../project2_v3/支撑材料.zip",
    "logic_audit": "logic-audit.json",
    "visual_qa": {
      "status": "passed",
      "report": "visual-qa.json"
    }
  },
  "analysis": {
    "entrypoint": "../project2_v3/support/code/main.py",
    "command": "python support/code/main.py",
    "working_directory": "../project2_v3",
    "exit_code": 0,
    "run_log": "../project2_v3/support/logs/analysis.log",
    "machine_results": ["../project2_v3/support/results/results.json"],
    "randomness": "stochastic",
    "random_seeds": [20220718]
  },
  "evidence_map": "evidence-map.json"
}
```

短稿只有在用户明确要求时才把 `paper.short_draft` 设为 `true`，并添加非空 `paper.short_draft_reason`。协调器只会给内容审计传入 `--allow-short-draft`；证据、格式、视觉和交付门禁仍然有效。

完整论文必须由未参与写作的独立 fresh Agent 按 `references/logic-audit.md` 生成 `qa/logic-audit.json`，并在 `paper.logic_audit` 中引用。报告必须匹配 `assets/logic-audit.schema.json`，完整覆盖 `questions` 中每一问的 11 个节点和 9 个连接，且 `overall_status` 为 `pass`。失败报告可以进入返修流程，但不能通过完成审计；返修后必须由另一个 fresh Agent 重新审计整篇论文。字数不参与逻辑审计判定。

`cumcm-2026` 强制 `code_placement: "both"`，因为完整可运行代码必须同时进入论文附录和支撑材料。其他赛事或更新规则可以选择 `appendix`、`support` 或 `both`，但必须给出相应 `ruleset`，并用 `ruleset_source` 指向任务根目录内真实存在的官方规则文件。

## 证据映射

证据映射每个产生结果的模型或主张单独占一行，每个 `questions` 项至少有一行：

```json
{
  "schema_version": 1,
  "rows": [
    {
      "id": "q1-forecast",
      "question": "q1",
      "claim": "给出风化前化学成分预测",
      "source_artifacts": [
        "../input/附件.xlsx",
        "../project2_v3/support/code/forecast.py",
        "../project2_v3/support/results/forecast.json"
      ],
      "validation_target": "预测对可比样本的代理误差",
      "validation_method": "按文物留一回代",
      "validation_artifacts": ["../project2_v3/support/results/backtest.csv"],
      "status": "部分一致",
      "gap_reason": "缺少真实风化前标签",
      "affected_conclusion": "不得声称已验证真实预测精度"
    }
  ]
}
```

状态规则：

- `已核对`：必须有真实验证产物。
- `部分一致`：必须有验证产物、剩余缺口及受影响结论。
- `无法核对`：必须有尝试记录或日志、受阻原因及受影响结论。
- `材料冲突`：必须有可定位冲突的产物、原因及受影响结论。
- `未验证`：可以没有验证产物，但必须说明缺失原因和受影响结论；核验模式禁用该状态。

`analysis-and-paper` 的入口和每个机器结果必须被至少一条证据行引用。随机分析必须记录随机种子。JSON 必须可解析，CSV/TSV 必须有表头和数据行，XLSX 必须是可读取的容器。

## 视觉检查报告

逐页查看正式 PDF 后生成 `visual-qa.json`：

```json
{
  "checks": {
    "abstract_first_page": true,
    "abstract_first_paragraph_indent": true,
    "no_material_overflow": true,
    "equations_rendered": true,
    "figures_and_captions": true,
    "tables_and_captions": true,
    "appendix_readable": true,
    "page_numbers_continuous": true,
    "no_unintended_blank_pages": true,
    "no_identity_leakage": true
  },
  "notes": "逐页检查完成；未保留临时渲染图。"
}
```

不得在未查看成品 PDF 时直接填写 `true`。逐页渲染图检查后删除，只保留必要的最少缺陷截图。

## 完成命令

运行：

`python scripts/audit_completion.py qa/completion.json`

将该命令的完整输出保存为 `qa/completion-audit.txt`。只有协调器零错误退出后，才可以声明完整论文或核验任务完成。
