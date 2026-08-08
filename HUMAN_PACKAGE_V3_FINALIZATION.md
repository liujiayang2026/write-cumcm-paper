# 人工过程包 → Skill Final → 人工审批闭环记录

更新日期：2026-08-08

## 已确定的职责边界

```text
人工：source/ + process/
Finalizer Skill：比较多版本、融合兼容证据、生成 final/
人工：审核并批准或退回 final/
Fresh Paper Agent：只读批准后的 final/，生成论文
```

`process/` 允许出现多个思路版本、临时代码、过程图表、互相矛盾的结果和废弃方案。人工不再负责把这些材料预先整理成 final。Finalizer 必须保留废案作为决策记录和写作警告，但不能把不兼容路线强行融合。

## 已实现

- 初始化器只创建 `human-process.json`、`source/` 和 `process/`，不再创建 `final/`。
- process 使用“问题 → 候选路线 → 独立运行”分层；每条路线的模型、代码、结果、图表、验证和日志保持在同一 route/run 证据链内。
- 增加 `finalize-package` Skill 模式，与论文写作模式物理分段。
- final manifest 使用 `finalization_status=needs_decision|ready_for_review`，并声明 `generated_from_process=true`。
- 每问记录 `adopted / supporting / rejected / superseded / unresolved` 路线。
- 每个 final 文件必须具有指向真实 `process/` 文件的 provenance。
- 强制生成 `final/common/decision-log.md`。
- 被拒绝或替代的路线必须同时出现在 decision log 和对应 `solution.md` 的“写作禁区”。
- 未决冲突会阻止批准；Finalizer 不得自行猜测。
- `approval.json` 支持 pending、approved、rejected，并绑定 manifest 与整棵 final 的 SHA-256。
- 批准后修改 manifest 或 final 中任一文件，审批自动失效。
- 写作前必须使用 `--require-approved`；写作 Agent 被明确禁止读取 `process/`。
- Finalizer 必须停在人工审核点，论文由一个新的 Agent 编写。

## 当前验证

- human-package 与 Skill 契约专项测试：18 项通过。
- Skill 结构校验：通过。
- 已覆盖：intake 无 final、pending 禁止写作、批准后可写作、批准后修改失效、未决冲突禁止批准、废案必须进入写作禁区、process 不得直接作为 final 证据、final 散落文件被拒绝。

## 冻结的 2017 B 包

`practice/cumcm-2017-b-writing/input/human-model-package/` 保持原样，不进行原地迁移。后续真实闭环验证应新建独立 V3 工作区，把旧包作为 `process/legacy-package/` 输入，重点检验 Q3、Q4 中 README 与总 manifest 的旧入口冲突能否被正确分类为 adopted / superseded / unresolved。

## 尚待跨题验证

当前只能证明机制和合成测试闭环成立，还不能宣布规范已经对各类题型稳定。至少继续验证：

1. 同一路线多版本、结果一致：能否正确融合并保留 provenance；
2. 不同模型但结果相近：能否避免误判为可融合；
3. 模型一致但数据口径冲突：能否停在 `needs_decision`；
4. 大量废案和旧数值：decision log 与写作禁区是否足以阻止论文误用；
5. 跨问题依赖：后问采用的上游结果是否与前问 final 完全一致；
6. Fresh Paper Agent：只给 approved final 时，能否完整写作且不回读 process。

每完成一道真实题，追加记录材料规模、冲突类型、Finalizer 状态、人工退回次数、审批哈希结果、写作隔离结果和论文逻辑审计结果。
