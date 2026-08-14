#!/usr/bin/env python3
"""Run deterministic static checks on a CUMCM LaTeX paper."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


CJK_RE = re.compile(r'[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]')
QUESTION_SECTION_RE = re.compile(
    r'\\section\{((?:问题|第)[一二三四五六七八九十0-9]+(?:问)?)[^}]*\}'
)
SUBSECTION_RE = re.compile(r'\\subsection\{([^}]*)\}')
SUBSECTION_RESPONSIBILITIES = (
    ("数据准备", re.compile(r"数据|预处理|尺度|口径|输入|变量定义")),
    ("路线选择", re.compile(r"路线|候选|选模|(?:模型|方法)选择")),
    ("模型建立", re.compile(r"模型(?:的)?(?:建立|构建)|建模")),
    ("参数估计", re.compile(r"参数(?:估计|确定|设置)")),
    ("模型求解", re.compile(r"求解|算法")),
    ("结果或方案", re.compile(r"结果|方案|日历|预测区间")),
    ("模型验证", re.compile(r"验证|检验|稳健性|敏感性|回放|基线比较")),
    ("适用边界", re.compile(r"局限|边界|误差来源|不确定性")),
    ("本问结论", re.compile(r"结论|小结")),
)


def strip_latex_comments(text: str) -> str:
    return re.sub(r'(?<!\\)%.*', '', text)


def body_region(text: str) -> str:
    start = text.find(r'\section{问题重述}')
    if start < 0:
        return ''
    ends = [
        position
        for token in (r'\begin{thebibliography}', r'\appendix')
        if (position := text.find(token, start)) >= 0
    ]
    return text[start : min(ends)] if ends else text[start:]


def chinese_character_count(text: str) -> int:
    return len(CJK_RE.findall(strip_latex_comments(text)))


def cjk_only(text: str) -> str:
    return ''.join(CJK_RE.findall(strip_latex_comments(text)))


def similar_body_paragraphs(
    body: str, min_chars: int = 120, threshold: float = 0.82
) -> list[tuple[int, int, float]]:
    paragraphs: list[tuple[int, str]] = []
    for index, paragraph in enumerate(re.split(r'\n\s*\n', body), start=1):
        normalized = cjk_only(paragraph)
        if len(normalized) >= min_chars:
            paragraphs.append((index, normalized))

    findings: list[tuple[int, int, float]] = []
    for left_index, (left_number, left) in enumerate(paragraphs):
        left_grams = {left[pos : pos + 3] for pos in range(len(left) - 2)}
        for right_number, right in paragraphs[left_index + 1 :]:
            right_grams = {right[pos : pos + 3] for pos in range(len(right) - 2)}
            union = left_grams | right_grams
            similarity = len(left_grams & right_grams) / len(union) if union else 0
            if similarity >= threshold:
                findings.append((left_number, right_number, similarity))
    return findings


def question_character_counts(body: str) -> dict[str, int]:
    matches = list(QUESTION_SECTION_RE.finditer(body))
    counts: dict[str, int] = {}
    for match in matches:
        next_section = body.find(r'\section{', match.end())
        end = next_section if next_section >= 0 else len(body)
        counts[match.group(1)] = chinese_character_count(body[match.start() : end])
    return counts


def section(text: str, begin: str, end_patterns: tuple[str, ...]) -> str:
    start = text.find(begin)
    if start < 0:
        return ""
    tail = text[start + len(begin):]
    ends = [tail.find(pattern) for pattern in end_patterns if tail.find(pattern) >= 0]
    return tail[: min(ends)] if ends else tail


def latex_section(text: str, *titles: str) -> str:
    """Return one named LaTeX section, stopping at the next section."""
    title_pattern = "|".join(re.escape(title) for title in titles)
    match = re.search(rf"\\section\{{(?:{title_pattern})\}}", text)
    if not match:
        return ""
    next_section = re.search(r"\\section\{", text[match.end():])
    end = match.end() + next_section.start() if next_section else len(text)
    return text[match.end():end]


def question_number(label: str) -> str:
    """Return the Chinese/Arabic number carried by a question-section label."""
    match = re.search(r'[一二三四五六七八九十0-9]+', label)
    return match.group(0) if match else ""


def missing_analysis_subsections(text: str, analysis: str) -> list[str]:
    """Find main-question sections that lack a corresponding analysis subsection."""
    labels: list[str] = []
    for match in QUESTION_SECTION_RE.finditer(text):
        label = match.group(1)
        if label not in labels:
            labels.append(label)

    missing: list[str] = []
    for label in labels:
        number = re.escape(question_number(label))
        pattern = rf"\\subsection\{{(?:问题{number}|第{number}问)(?:的)?分析[^}}]*\}}"
        if not re.search(pattern, analysis):
            missing.append(f"问题{question_number(label)}")
    return missing


def overloaded_subsections(text: str) -> list[tuple[str, list[str]]]:
    """Return subsection titles that combine independent writing responsibilities."""
    findings: list[tuple[str, list[str]]] = []
    for title in SUBSECTION_RE.findall(strip_latex_comments(text)):
        responsibilities = [
            label
            for label, pattern in SUBSECTION_RESPONSIBILITIES
            if pattern.search(title)
        ]
        if len(responsibilities) >= 2:
            findings.append((title, responsibilities))
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--near-threshold-margin', type=int, default=300)
    parser.add_argument("tex", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument(
        "--min-body-chinese",
        type=int,
        default=0,
        help="Optional user-specified length gate; zero disables it",
    )
    parser.add_argument(
        "--target-max-body-chinese",
        type=int,
        default=0,
        help="Optional diagnostic upper target; zero disables it",
    )
    parser.add_argument(
        "--min-question-chinese",
        type=int,
        default=0,
        help="Optional user-specified per-question gate; zero disables it",
    )
    parser.add_argument(
        "--allow-short-draft",
        action="store_true",
        help="Allow a short paper only when the user explicitly requested one",
    )
    parser.add_argument(
        "--code-placement",
        choices=("appendix", "support", "both"),
        default="both",
        help="Required source-code locations; cumcm-2026 requires both",
    )
    args = parser.parse_args()
    for name in (
        "near_threshold_margin",
        "min_body_chinese",
        "target_max_body_chinese",
        "min_question_chinese",
    ):
        if getattr(args, name) < 0:
            parser.error(f"--{name.replace('_', '-')} must be non-negative")
    if not args.tex.is_file():
        parser.error(f"not a file: {args.tex}")

    text = args.tex.read_text(encoding="utf-8")
    body = body_region(text)
    body_chinese = chinese_character_count(body)
    per_question = question_character_counts(body)
    errors: list[str] = []
    warnings: list[str] = []

    if body:
        if args.min_body_chinese and body_chinese < args.min_body_chinese:
            message = (
                f"正文中文汉字数为{body_chinese}，低于完整稿门槛"
                f"{args.min_body_chinese}"
            )
            if args.allow_short_draft:
                warnings.append(message + "；已显式启用短稿模式")
            else:
                errors.append(message)
        elif (
            args.target_max_body_chinese
            and body_chinese > args.target_max_body_chinese
        ):
            warnings.append(
                f"正文中文汉字数为{body_chinese}，超过默认目标上限"
                f"{args.target_max_body_chinese}；请检查是否存在冗余"
            )

        if not args.allow_short_draft and args.min_question_chinese:
            for label, count in per_question.items():
                if count < args.min_question_chinese:
                    errors.append(
                        f"{label}正文中文汉字数为{count}，低于分问门槛"
                        f"{args.min_question_chinese}"
                    )

    if (
        body
        and not args.allow_short_draft
        and args.min_body_chinese
        and args.min_body_chinese <= body_chinese
        < args.min_body_chinese + args.near_threshold_margin
    ):
        warnings.append(
            f'正文仅高于最低门槛{body_chinese - args.min_body_chinese}字；'
            '请执行删除导向的连贯性审查，不得为消除此警告而加字'
        )

    for left, right, similarity in similar_body_paragraphs(body):
        warnings.append(
            f'正文段落{left}与段落{right}的三字片段相似度为'
            f'{similarity:.0%}；请检查是否重复论证'
        )

    required = {
        "摘要环境": r"\begin{cumcmabstract}",
        "关键词": r"\keywords{",
        "问题重述": r"\section{问题重述}",
        "参考文献": r"\begin{thebibliography}",
        "附录": r"\appendix",
        "支撑材料清单": r"支撑材料",
    }
    for label, token in required.items():
        if token not in text:
            errors.append(f"缺少{label}: {token}")

    restatement = section(
        text,
        r"\section{问题重述}",
        (
            r"\section{问题分析}",
            r"\section{问题分析与总体路线}",
            r"\section{模型假设}",
        ),
    )
    if restatement and not args.allow_short_draft:
        if not re.search(r"\\subsection\{问题背景\}", restatement):
            errors.append("完整稿的问题重述必须包含二级小节：问题背景")
        if not re.search(r"\\subsection\{问题重述\}", restatement):
            errors.append("完整稿的问题重述必须包含二级小节：问题重述")

    analysis = latex_section(text, "问题分析", "问题分析与总体路线")
    if not analysis:
        errors.append("缺少问题分析: \\section{问题分析}")
    else:
        if re.search(
            r"\\subsection\{[^}]*(?:问题间关系[^}]*总体路线|总体路线[^}]*问题间关系)[^}]*\}",
            analysis,
        ):
            errors.append(
                "问题分析不得另设“问题间关系与总体路线”小节；"
                "请把跨问依赖就近写入对应各问的分析"
            )
        if not args.allow_short_draft:
            for label in missing_analysis_subsections(text, analysis):
                errors.append(f"完整稿的问题分析缺少对应二级小节：{label}的分析")

    if not args.allow_short_draft:
        for title, responsibilities in overloaded_subsections(body):
            errors.append(
                f"完整稿的二级小节“{title}”捆绑多个独立职责："
                f"{'、'.join(responsibilities)}；请按子任务或论证动作拆分"
            )

    abstract = section(text, r"\begin{cumcmabstract}", (r"\end{cumcmabstract}",))
    if abstract:
        for pattern in ("详见", "参见", "见图", "见表", "见附件", "答案见"):
            if pattern in abstract:
                errors.append(f"摘要使用结果替代性引用: {pattern}")
        if not re.search(r"\d", abstract):
            warnings.append("摘要未检测到数字；请确认是否已经直接给出必要数值结果")
        if re.search(r"\\(?:ref|pageref|includegraphics)\b", abstract):
            errors.append("摘要不得使用图表、页码或文件替代直接答案")
        if re.search(r"\.(?:py|m|csv|xlsx|pdf|png|jpg)\b", abstract, re.I):
            errors.append("摘要不得出现交付文件名")

    for env, name in (("figure", "图"), ("table", "表")):
        pattern = rf"\\begin\{{{env}\}}.*?\\end\{{{env}\}}"
        for index, block in enumerate(re.findall(pattern, text, re.S), start=1):
            caption = re.search(r"\\caption\{([^}]*)\}", block)
            if not caption:
                errors.append(f"第{index}个{name}缺少caption")
            elif len(re.sub(r"\\[A-Za-z]+", "", caption.group(1)).strip()) < 4:
                warnings.append(f"第{index}个{name}标题过短，必须包含具体中文描述")
            elif re.search(r"(?:正文关键结果表|表格|结果表)\s*\d*$", caption.group(1)):
                errors.append(f"第{index}个{name}仍使用占位标题: {caption.group(1)}")
            if "\\label{" not in block:
                warnings.append(f"第{index}个{name}缺少label，无法稳定交叉引用")
            if env == "figure":
                graphics = list(re.finditer(r"\\includegraphics", block))
                captions = list(re.finditer(r"\\caption(?:\[[^]]*\])?\{", block))
                if graphics and captions and captions[-1].start() < graphics[-1].start():
                    errors.append(f"第{index}个图的主图题必须位于图片之后")

    if r"\tableofcontents" in text:
        errors.append("2026电子版论文不得设置目录")
    if r"\aimark{" not in text and "本参赛队未使用任何 AI 工具" not in text:
        errors.append("未检测到AI内容标记或未使用AI声明")
    no_program = "本论文没有用到程序" in text
    has_appendix_code = bool(
        re.search(r"\\(?:lstinputlisting|begin\{(?:lstlisting|minted)\})", text)
    )
    listing_refs = re.findall(
        r"\\lstinputlisting(?:\[[^]]*\])?\{([^}]+)\}", text
    )
    support_code_refs = re.findall(
        r"\\supportfile\{([^}]+\.(?:py|m|mlx|r|ipynb|jl|cpp|c|java))\}",
        text,
        re.I,
    )
    if (
        args.code_placement in {"appendix", "both"}
        and not has_appendix_code
        and not no_program
    ):
        errors.append("附录未检测到完整源代码载入或代码环境")
    if (
        args.code_placement in {"support", "both"}
        and not support_code_refs
        and not no_program
    ):
        errors.append("支撑材料清单未检测到源程序文件")
    if args.code_placement == "both" and listing_refs:
        normalized_support = {
            value.replace("\\", "/").lstrip("./") for value in support_code_refs
        }
        for reference in listing_refs:
            normalized = reference.replace("\\", "/").lstrip("./")
            if normalized not in normalized_support:
                errors.append(f"附录源程序未列入支撑材料清单: {reference}")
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

    figure_count = len(re.findall(r"\\begin\{figure\}", text))
    table_count = len(re.findall(r"\\begin\{(?:table|longtable)\}", text))

    print("CUMCM paper audit")
    print(f"METRIC: 正文中文汉字数={body_chinese}")
    for label, count in per_question.items():
        print(f"METRIC: {label}中文汉字数={count}")
    print(f"METRIC: 图数量={figure_count}")
    print(f"METRIC: 表数量={table_count}")
    for item in errors:
        print(f"ERROR: {item}")
    for item in warnings:
        print(f"WARN: {item}")
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
