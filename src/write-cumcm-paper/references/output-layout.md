# 论文输出布局与生命周期

使用 `scripts/init_paper_workspace.py` 初始化新论文版本。禁止把正式论文、训练运行、盲审包、格式压力测试和页面渲染混在同一输出根目录。

## 标准布局

```text
artifacts/papers/<package-id>/<final-hash>/
  releases/
    <package-id>-<short-hash>-<version>.pdf
    <package-id>-<short-hash>-<version>-support.zip
  versions/<version>/
    workspace.json
    delivery-profile.json
    source/
      main.tex
      cumcm-paper.sty
      ai-use-details.tex
    figures/
    support/
    qa/
    build/
```

`releases/` 只存最终提交物。可编辑源、QA 和支撑材料位于对应版本目录；编译日志、AUX、临时 PDF 和逐页渲染只进 `build/` 或仓库外临时目录。

## 其他运行产物

- 训练、盲审和验证运行：`var/runs/<kind>/<case>/<run-id>/`。
- 可重建测试环境和缓存：仓库外的专用目录；不要放在项目树中的 `test-home/`。
- 评测清单、schema、冻结哈希和小型分数记录：保留在 `evals/`。
- 官方或人工输入：按案例和内容哈希冻结，禁止覆盖已被 freeze 记录引用的目录。

## 保留规则

- 永久保留：release PDF/ZIP、源文件、证据映射、逻辑审计、完成审计和冻结记录。
- 任务完成后删除：页面渲染、AUX/OUT/XDV、重复中间 PDF、缓存和 `__pycache__`。
- 训练运行只有在冻结记录、分数卡和汇总均校验通过后才可归档或清理。
- 任何清理先生成逐路径清单并验证目标范围；不依据文件名中的 `final`、`latest` 或日期猜测权威性。
