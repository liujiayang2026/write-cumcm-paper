# 论文交付配置

交付配置把“论文内容是否完整”和“代码放在哪里”分开。写作任务开始时必须选择一个配置，并把对应 JSON 从 `assets/delivery-profiles/` 复制到任务根目录，作为 `completion.json` 的本地 `ruleset_source`。

## `review-paper`（默认）

用于日常成稿、内部审核、训练复盘和用户明确要求 PDF不附可执行代码的任务。

- 正文与摘要必须完整回答全部问题。
- PDF 附录只列支撑材料、运行说明和必要补充推导，不嵌入可执行代码。
- 完整代码只进入支撑材料压缩包。
- 审计参数使用 `--code-placement support`。
- 此配置不是 CUMCM 2026 官方提交声明；需要正式投稿时必须切换配置并重新审计。

## `cumcm-2026-submission`

用于明确的 2026 CUMCM 正式提交。

- 遵守 `official-2026-format.md`。
- complete runnable source code in both 论文附录和支撑材料压缩包。
- 审计参数使用 `--code-placement both`。
- PDF、支撑包、AI 详情和附录清单必须满足官方限制。

## 自定义或更新规则

只有更新且更具体的官方通知、赛题专用要求或用户提供的正式模板可以定义新的官方提交配置。自定义配置必须写明来源、代码放置、页面限制、AI 文件和支撑材料要求，不得只用“审计例外”代替规则。
