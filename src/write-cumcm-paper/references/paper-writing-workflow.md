# 完整论文写作工作流

本文件只规定论文写作与返修。人工建模包的生产、定稿和审批全部归
`F:\train`；交付配置见 `delivery-profiles.md`，目录规则见 `output-layout.md`。

## 一、开始前

1. 运行 `python F:\train\scripts\validate_process_intake.py <package> --ready-for-writing`。
2. 写作 Agent 只读取 `human-package.json`、`approval.json`、manifest 声明的
   `final/` 文件以及官方 `source/` 题面和附件；不得读取 `process/`。
3. 若包缺少材料、结论冲突或 final 疑似错误，停止并退回 `F:\train`；不得
   在写作端计算、改模、选择路线或修改 final。
4. 读取 `completion-contract.md`，从 final 建立逐模型证据映射。
5. 选择交付配置并初始化新版本工作区，不覆盖旧论文输出。

## 二、按内容加载规则

- 设计论证和摘要：读 `writing-rules.md`。
- 表述已批准的假设、模型名和推导：读 `assumptions-and-modeling.md`。
- 添加公式、图或表：读 `formulas-figures-tables.md`。
- 添加参考文献、附录、支撑材料或 AI 详情：读 `citations-appendix-ai.md`。
- 生成 LaTeX/PDF：读 `latex-output.md`。
- 完成前：读 `logic-audit.md` 和 `completion-contract.md`。

## 三、构造论证

1. 按题目问题组织正文，不按算法类别堆砌章节。
2. 为每问列出 final 已批准的直接答案、输入、核心公式、参数来源、求解步骤、结果、检验和局限。
3. 说明后续问题如何复用前问定义、变量或结果。
4. 先枚举并读取 manifest 为每问声明的全部叙述性 final 材料，包括 `solution.md`、`full-solution*.md`、路线比较和其他保真思路文件；不得只读入口摘要。采用路线写完整，未采用路线只保留足以说明选择依据的短论证。
5. 图表只承担信息表达任务；没有包内证据图时使用已有结果表，不造图、不重算。

## 四、起草顺序

先写各问结果承载正文，再写公共部分，最后写摘要：

1. 数据进入模型及变量定义。
2. 模型建立、公式依据和必要推导。
3. 参数确定、算法输入、关键步骤、停止规则或求解器设置。
4. 数值结果、单位、精度和情境解释。
5. 包内已有验证或受限结论。
6. 与题目口径一致的本问直接答案。
7. 问题重述、总体分析、必要假设和统一符号表。
8. 模型评价、参考文献、附录和支撑材料清单。
9. 覆盖每问方法、关键结果和结论的摘要。

## 五、删重与返修

- 删除问题分析、总体框架、小结、总论和模型评价之间的重复表述。
- 字数只用于发现异常压缩或冗余，不作为扩写指令。
- 审计失败后只修复写作层面的 blocking 和 major 缺陷，不更换人工选定模型，不生成无来源数值。
- 任何需要新增计算或改变 final 的缺陷都退回 `F:\train`。
- 返修后由另一个 fresh Agent 重新审计整篇论文。

## 六、交付门禁

正式交付必须同时具备：批准包门禁、证据映射、LaTeX 源、正式 PDF、内容审计、
格式审计、逐页视觉 QA、fresh Agent 逻辑审计和零错误完成审计。完成 manifest
固定使用 `mode: "writing"`。PDF 内代码位置由所选交付配置决定。
