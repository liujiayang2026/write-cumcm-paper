# Session handoff：CUMCM 2017 B 2×2-v2 已完成

日期：2026-08-07（Asia/Shanghai）

## 当前结论

CUMCM 2017 B 的 2×2 对照实验 `2x2-v2` 已完成生成、finalization、匿名盲评、锁分、揭盲和汇总。有效设计为：

- A0：自主建模，无 `write-cumcm-paper`
- A1：自主建模，有 `write-cumcm-paper`
- W0：冻结人工建模包写作，无 `write-cumcm-paper`
- W1：冻结人工建模包写作，有 `write-cumcm-paper`
- 每臂重复 2 次，共 8 个有效运行

按可跨案例比较的统一 rubric：

| 条件 | 重复 | 无 Skill | 有 Skill | 有−无 |
|---|---:|---:|---:|---:|
| 自主建模 A | 1 | 79.0 | 78.0 | -1.0 |
| 自主建模 A | 2 | 84.0 | 77.5 | -6.5 |
| 冻结人工包写作 W | 1 | 95.0 | 94.0 | -1.0 |
| 冻结人工包写作 W | 2 | 92.5 | 93.0 | +0.5 |

主效应汇总：

- `A1-A0` 平均：**-3.75**
- `W1-W0` 平均：**-0.25**
- 四个配对的 Skill 总体平均差：**-2.00**
- 描述性 `W1-A1` 平均：**+15.75**；该比较同时改变输入，不能解释为 Skill 因果效应
- 8 份论文均未触发硬失败，均有效参与比较

谨慎结论：这道题、每臂 2 次重复的结果没有提供 Skill 正向增益证据，但样本不足以得出 Skill 普遍有害的结论。

## 关键交付物

- 完整中文对比报告：`outputs/blind-grading/2x2-v2/comparison-report.md`
- 揭盲前评分锁：`outputs/blind-grading/2x2-v2/scorecard-lock.json`
- 8 个匿名评审包与匿名 scorecard：`outputs/blind-grading/2x2-v2/<CODE>/`
- 标准实验 scorecard：
  - `evals/records/cumcm-2017-b-autonomous/2x2-v2/scorecards/`
  - `evals/records/cumcm-2017-b-writing/2x2-v2/scorecards/`
- 运行记录：
  - `evals/records/cumcm-2017-b-autonomous/2x2-v2/runs/`
  - `evals/records/cumcm-2017-b-writing/2x2-v2/runs/`
- 汇总 JSON：`evals/training-summary-2x2-v2.json`
- 匿名映射（管理员保管）：`practice/cumcm-2017-b/experiment-admin/blind-map-2x2-v2.json`
- v2 环境补充协议：`practice/cumcm-2017-b/experiment-admin/2x2-v2-protocol-addendum.md`

注意：`dev/summarize_training.py` 生成的总体汇总会同时计入失效的 `2x2-v1` 终端运行，因此其中 `run_failure_rate=0.2` 和 `valid_scored_pair_rate=0.5` 反映 v1+v2 全历史，不是 v2 单独质量。v2 的 8 个运行和 4 个配对均有效。

## 已完成校验

最终命令：

```powershell
cd F:\write-cumcm-paper
python dev/validate_training_records.py --check-materials
git diff --check
```

最终结果：

```text
Training records valid (2 case(s), 4 experiment(s), jsonschema + semantic checks)
```

`git diff --check` 无输出并以 0 退出。8 个匿名 scorecard 的 SHA-256 在揭盲后重新核对，仍与揭盲前锁文件完全一致。

## 实验偏差与恢复记录

1. `2x2-v1` 因 Windows 环境把冻结的 `workspace-write` 实际降为只读而失效。日志和失败记录保留，v1 不进入效应比较。
2. `2x2-v2` 唯一计划内环境变化是 `sandbox=danger-full-access`；Skill、prompt、rubric、输入、模型、推理强度、联网和重复数未改变。
3. A0-r2 在 `turn.completed` 和全部交付物落盘后发生 CLI/runner 挂起。两个进程均按 `F:\AGENTS.md` 核查身份后安全终止，元数据从不可变输出恢复。该偏差已写入运行记录，不得删除或隐瞒。
4. 盲评期间，若干评分线程因 Windows PowerShell 不支持 `Get-Date -AsUTC`，或本机当时没有 `pandoc`，在写 scorecard 前停止。均恢复原评分线程，仅修正 UTC、写权限或 DOCX 读取方式；没有提供匿名映射、答案或评分建议。详情在 `scorecard-lock.json` 的 `technical_recoveries`。
5. 匿名包在评分前通过实验臂、Skill 名和原始训练路径泄漏扫描；所有分数先锁定再揭盲。

## Pandoc 环境

本轮结束前已通过 Winget 安装并验证：

```text
Pandoc 3.10.1
C:\Users\32417\AppData\Local\Pandoc\pandoc.exe
```

该目录已加入用户 PATH。用户将重新打开终端；新终端首先执行：

```powershell
pandoc --version
```

预期首行为：

```text
pandoc 3.10.1
```

如果旧终端暂时找不到命令，可直接调用：

```powershell
& 'C:\Users\32417\AppData\Local\Pandoc\pandoc.exe' --version
```

## 本轮新增的实验管理脚本

- `dev/prepare_blind_grading.py`：按管理员映射构建脱敏评审包并重建支撑压缩包
- `dev/run_blind_grader.ps1`：运行单个匿名评分任务
- `dev/unblind_scorecards.py`：先核验盲评锁，再生成标准 scorecard

这些脚本属于本次实验复现链，暂时不要删除。

## 工作树注意事项

最后一次 `git status --short` 显示的实验相关文件主要仍是未跟踪状态，包括：

```text
?? dev/prepare_blind_grading.py
?? dev/run_blind_grader.ps1
?? dev/unblind_scorecards.py
?? evals/benchmarks/cumcm-2017-b-autonomous/
?? evals/benchmarks/cumcm-2017-b-writing/
?? evals/records/
?? evals/training-summary-2x2-v2.json
?? probe-danger-last-message.txt
?? probe-last-message.txt
```

这些材料可能包含用户已有工作或实验审计证据。不要执行 `git clean`、`git reset --hard`、批量删除或覆盖。两个 `probe-*.txt` 是环境写权限探针输出；是否保留或移除应等用户明确决定。

当前没有需要继续等待的训练或盲评任务，也没有本轮遗留的后台任务需要终止。

## 推荐续接顺序

新终端打开后：

```powershell
cd F:\write-cumcm-paper
pandoc --version
Get-Content -Raw SESSION_HANDOFF_2X2_V2_COMPLETE.md
python dev/validate_training_records.py --check-materials
```

随后阅读：

```powershell
Get-Content -Raw outputs\blind-grading\2x2-v2\comparison-report.md
```

下一项实质工作尚未执行。推荐先根据本次分项扣分决定是否修订 Skill，重点关注：

1. 自主建模时的运营边界、任务包规模和迁移校准；
2. 不要围绕 15,000 字门槛做末段补字；
3. 验证阶段主动拦截异常高完成率、超大任务包和新旧分布漂移；
4. 修订后不要继续用 2017 B 宣称泛化，应选 3–5 道未参与修订的 validation/holdout 题并增加重复数。

优秀论文仅属于 grader-only 参考材料，本轮生成臂和盲评包均未暴露这些论文。后续若使用优秀论文做误差分析，必须与生成上下文继续隔离。

## 本次存档动作

用户要求“只写交接文档”。因此本次存档只新增了本文件：

`SESSION_HANDOFF_2X2_V2_COMPLETE.md`

没有在存档步骤中继续实验、修改评分、调整 Skill 或清理工作树。
