#!/usr/bin/env python3
"""Run deterministic static checks on a CUMCM LaTeX paper."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


def section(text: str, begin: str, end_patterns: tuple[str, ...]) -> str:
    start = text.find(begin)
    if start < 0:
        return ""
    tail = text[start + len(begin):]
    ends = [tail.find(pattern) for pattern in end_patterns if tail.find(pattern) >= 0]
    return tail[: min(ends)] if ends else tail


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tex", type=Path)
    parser.add_argument("--log", type=Path)
    args = parser.parse_args()
    if not args.tex.is_file():
        parser.error(f"not a file: {args.tex}")

    text = args.tex.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []

    required = {
        "摘要环境": r"\begin{cumcmabstract}",
        "关键词": r"\keywords{",
        "问题重述": r"\section{问题重述}",
        "参考文献": r"\begin{thebibliography}",
        "附录": r"\appendix",
        "支撑材料清单": r"支撑材料",
        "完整源程序代码": r"完整源程序代码",
        "AI内容标记": r"\aimark{",
    }
    for label, token in required.items():
        if token not in text:
            errors.append(f"缺少{label}: {token}")

    abstract = section(text, r"\begin{cumcmabstract}", (r"\end{cumcmabstract}",))
    if abstract:
        for pattern in ("详见", "参见", "见图", "见表", "见附件", "答案见"):
            if pattern in abstract:
                errors.append(f"摘要使用结果替代性引用: {pattern}")
        if not re.search(r"\d", abstract):
            warnings.append("摘要未检测到数字；请确认是否已经直接给出必要数值结果")

    for env, name in (("figure", "图"), ("table", "表")):
        pattern = rf"\\begin\{{{env}\}}.*?\\end\{{{env}\}}"
        for index, block in enumerate(re.findall(pattern, text, re.S), start=1):
            caption = re.search(r"\\caption\{([^}]*)\}", block)
            if not caption:
                errors.append(f"第{index}个{name}缺少caption")
            elif len(re.sub(r"\\[A-Za-z]+", "", caption.group(1)).strip()) < 4:
                warnings.append(f"第{index}个{name}标题过短，必须包含具体中文描述")
            if "\\label{" not in block:
                warnings.append(f"第{index}个{name}缺少label，无法稳定交叉引用")

    if r"\tableofcontents" in text:
        errors.append("2026电子版论文不得设置目录")
    if not re.search(r"\\(?:lstinputlisting|begin\{(?:lstlisting|minted)\})", text):
        errors.append("附录未检测到完整源代码载入或代码环境")
    if re.search(r"(?:TODO|待补充|待确认|交付前必须|占位)", text, re.I):
        warnings.append("检测到未清理的占位或待办文字")
    if re.search(r"(?:C:\\\\Users\\\\[^\\\s]+|/home/[^/\s]+)", text):
        warnings.append("检测到可能泄露用户名的绝对路径")
    if re.search(r"(?:原创|首次提出|突破性)", text):
        warnings.append("检测到高风险创新措辞；必须有明确证据支持")
    if re.search(r"(?:数据真实可靠|计算机运行正常|不考虑其他因素)", text):
        warnings.append("检测到空泛模型假设，请执行假设准入审查")

    if args.log and args.log.is_file():
        log = args.log.read_text(encoding="utf-8", errors="replace")
        for pattern, label in (
            (r"LaTeX Warning: There were undefined references", "存在未定义交叉引用"),
            (r"Citation .* undefined", "存在未定义文献引用"),
            (r"Overfull \\hbox", "存在Overfull hbox"),
            (r"Missing character:", "存在缺失字符"),
        ):
            if re.search(pattern, log):
                warnings.append(label)

    print("CUMCM paper audit")
    for item in errors:
        print(f"ERROR: {item}")
    for item in warnings:
        print(f"WARN: {item}")
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
