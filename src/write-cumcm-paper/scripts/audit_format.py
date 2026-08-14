#!/usr/bin/env python3
"""Audit deterministic delivery-format requirements for a CUMCM paper."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

from pypdf import PdfReader


A4_WIDTH_PT = 595.28
A4_HEIGHT_PT = 841.89
A4_TOLERANCE_PT = 3.0
MAX_FILE_BYTES = 20_000_000
AI_DETAIL_FILENAMES = {"AI 工具使用详情.pdf", "AI工具使用详情.pdf"}
NO_AI_DECLARATION = "本参赛队未使用任何AI工具"
NO_PROGRAM_DECLARATION = "本论文没有用到程序"
NO_SUPPORT_DECLARATION = "本论文没有支撑材料"
MAIN_TEMPLATE_PLACEHOLDERS = (
    "赛题原题目",
    "本文围绕赛题要求建立统一的总体建模路线",
    "针对问题一，说明采用的方法",
    "用自己的语言简明重述",
    "说明如何把现实问题转化为数学问题",
    "这里只写经过必要性",
    "问题一模型求解结果示意",
    "正文直接回答题目",
    "作者. 与模型方法直接相关",
    "实际使用的AI工具、模型与提供方",
    "读取题目数据，求解问题一",
    "保存问题一完整数值结果",
    "按文件分节收入全部可运行代码",
)


def strip_latex_comments(text: str) -> str:
    return re.sub(r"(?<!\\)%.*", "", text)


def compact_text(text: str) -> str:
    return re.sub(r"\s+", "", text)


def aux_page(aux_text: str, label: str) -> int | None:
    pattern = rf"\\newlabel\{{{re.escape(label)}\}}\{{\{{.*?\}}\{{(\d+)\}}"
    match = re.search(pattern, aux_text)
    return int(match.group(1)) if match else None


def page_is_a4(page: object) -> bool:
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)
    sizes = (
        (A4_WIDTH_PT, A4_HEIGHT_PT),
        (A4_HEIGHT_PT, A4_WIDTH_PT),
    )
    return any(
        abs(width - expected_width) <= A4_TOLERANCE_PT
        and abs(height - expected_height) <= A4_TOLERANCE_PT
        for expected_width, expected_height in sizes
    )


def page_has_xobjects(page: object) -> bool:
    try:
        resources = page.get("/Resources") or {}
        if hasattr(resources, "get_object"):
            resources = resources.get_object()
        return bool(resources.get("/XObject"))
    except (AttributeError, TypeError):
        return False


def check_author_metadata(
    reader: PdfReader,
    label: str,
    errors: list[str],
) -> None:
    metadata = reader.metadata or {}
    author = str(metadata.get("/Author", "")).strip()
    if author:
        errors.append(f"{label}元数据/Author未清空: {author}")


def unembedded_font_count(pdf_path: Path) -> int | None:
    pdffonts = shutil.which("pdffonts")
    if not pdffonts:
        return None
    completed = subprocess.run(
        [pdffonts, str(pdf_path)],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode:
        return None
    count = 0
    for line in completed.stdout.splitlines()[2:]:
        fields = line.split()
        if len(fields) >= 5 and fields[-5] == "no":
            count += 1
    return count


def check_staleness(
    output_path: Path,
    source_paths: list[Path],
    label: str,
    errors: list[str],
) -> None:
    if not output_path.is_file():
        return
    output_time = output_path.stat().st_mtime
    newer_sources = [
        source.name
        for source in source_paths
        if source.is_file() and source.stat().st_mtime > output_time + 1.0
    ]
    if newer_sources:
        errors.append(f"{label}早于源文件，必须重新构建: {', '.join(newer_sources)}")


def inspect_pdf(
    pdf_path: Path,
    aux_path: Path | None,
    max_main_pages: int,
    main_pages_override: int | None,
    source_paths: list[Path],
    errors: list[str],
    warnings: list[str],
    metrics: list[str],
) -> None:
    if not pdf_path.is_file():
        errors.append(f"缺少PDF文件: {pdf_path}")
        return

    check_staleness(pdf_path, source_paths, "论文PDF", errors)
    size = pdf_path.stat().st_size
    metrics.append(f"PDF文件大小={size / (1024 * 1024):.2f} MiB")
    if size > MAX_FILE_BYTES:
        errors.append("PDF文件超过20 MB提交上限")

    try:
        reader = PdfReader(pdf_path)
    except Exception as exc:  # pragma: no cover
        errors.append(f"PDF无法读取: {exc}")
        return

    page_count = len(reader.pages)
    metrics.append(f"PDF总页数={page_count}")
    if page_count == 0:
        errors.append("PDF没有页面")
        return

    non_a4_pages = [
        index
        for index, page in enumerate(reader.pages, start=1)
        if not page_is_a4(page)
    ]
    if non_a4_pages:
        errors.append("非A4页面: " + ", ".join(map(str, non_a4_pages)))
    check_author_metadata(reader, "论文PDF", errors)

    first_page_text = reader.pages[0].extract_text() or ""
    if "摘要" not in first_page_text or "关键词" not in first_page_text:
        warnings.append("PDF中文文本无法可靠提取，需人工确认摘要和关键词位于第一页")

    blank_pages: list[int] = []
    for index, page in enumerate(reader.pages, start=1):
        page_text = (page.extract_text() or "").strip()
        if not page_text and not page_has_xobjects(page):
            blank_pages.append(index)
    if blank_pages:
        warnings.append("疑似空白页面: " + ", ".join(map(str, blank_pages)))

    main_pages = main_pages_override
    if main_pages is None and aux_path and aux_path.is_file():
        aux_text = aux_path.read_text(encoding="utf-8", errors="replace")
        body_start = aux_page(aux_text, "cumcm:body-start")
        main_end = aux_page(aux_text, "cumcm:main-end")
        if body_start is not None and main_end is not None:
            if main_end < body_start:
                errors.append("正文结束页早于正文起始页")
            else:
                main_pages = main_end - body_start + 1
    if main_pages is None:
        warnings.append("无法自动核对正文页数；自定义模板请提供--main-pages")
    else:
        metrics.append(f"正文页数={main_pages}")
        if main_pages > max_main_pages:
            errors.append(f"正文页数为{main_pages}，超过{max_main_pages}页上限")

    unembedded = unembedded_font_count(pdf_path)
    if unembedded is None:
        warnings.append("未完成字体嵌入检查")
    elif unembedded:
        errors.append(f"检测到{unembedded}个未嵌入字体")


def inspect_auxiliary_pdf(
    pdf_path: Path,
    source_path: Path | None,
    errors: list[str],
    warnings: list[str],
    metrics: list[str],
) -> None:
    if not pdf_path.is_file():
        errors.append(f"缺少AI工具使用详情PDF: {pdf_path}")
        return
    if pdf_path.name not in AI_DETAIL_FILENAMES:
        errors.append("AI详情PDF应命名为“AI 工具使用详情.pdf”")
    check_staleness(pdf_path, [source_path] if source_path else [], "AI详情PDF", errors)
    size = pdf_path.stat().st_size
    metrics.append(f"AI详情PDF文件大小={size / (1024 * 1024):.2f} MiB")
    if size > MAX_FILE_BYTES:
        errors.append("AI详情PDF超过20 MB提交上限")
    try:
        reader = PdfReader(pdf_path)
    except Exception as exc:  # pragma: no cover
        errors.append(f"AI详情PDF无法读取: {exc}")
        return
    if not reader.pages:
        errors.append("AI详情PDF没有页面")
        return
    non_a4_pages = [
        index
        for index, page in enumerate(reader.pages, start=1)
        if not page_is_a4(page)
    ]
    if non_a4_pages:
        errors.append("AI详情PDF包含非A4页面: " + ", ".join(map(str, non_a4_pages)))
    check_author_metadata(reader, "AI详情PDF", errors)
    unembedded = unembedded_font_count(pdf_path)
    if unembedded is None:
        warnings.append("未完成AI详情PDF字体嵌入检查")
    elif unembedded:
        errors.append(f"AI详情PDF检测到{unembedded}个未嵌入字体")


def inspect_log(
    log_path: Path | None,
    errors: list[str],
    warnings: list[str],
) -> None:
    if not log_path or not log_path.is_file():
        warnings.append("未提供LaTeX日志，跳过引用、缺字和溢出检查")
        return
    log = log_path.read_text(encoding="utf-8", errors="replace")
    hard_patterns = (
        (r"LaTeX Warning: There were undefined references", "存在未定义交叉引用"),
        (r"Citation .* undefined", "存在未定义文献引用"),
        (r"Missing character:", "存在缺失字符"),
        (r"Rerun to get cross-references right", "交叉引用尚未稳定"),
    )
    for pattern, message in hard_patterns:
        if re.search(pattern, log):
            errors.append(message)
    overfull = [
        float(value)
        for value in re.findall(r"Overfull \\hbox \(([0-9.]+)pt", log)
    ]
    if overfull:
        maximum = max(overfull)
        if maximum > 1.0:
            errors.append(f"存在Overfull hbox，最大溢出{maximum:.2f}pt")
        else:
            warnings.append(f"存在轻微Overfull hbox，最大溢出{maximum:.2f}pt")


def length_to_mm(value: str) -> float | None:
    match = re.fullmatch(r"\s*([0-9.]+)\s*(mm|cm|in|pt)\s*", value)
    if not match:
        return None
    factors = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.27}
    return float(match.group(1)) * factors[match.group(2)]


def geometry_margins_mm(tex_path: Path, text: str) -> dict[str, float]:
    sources = [text]
    for package in re.findall(r"\\usepackage(?:\[[^]]*\])?\{([^}]+)\}", text):
        for name in package.split(","):
            style_path = tex_path.parent / f"{name.strip()}.sty"
            if style_path.is_file():
                sources.append(style_path.read_text(encoding="utf-8", errors="replace"))
    margins: dict[str, float] = {}
    for source in sources:
        matches = re.findall(
            r"\\(?:RequirePackage|usepackage)\[([^]]+)\]\{geometry\}",
            source,
            re.S,
        )
        for options in matches:
            values: dict[str, str] = {}
            for option in options.split(","):
                if "=" in option:
                    key, value = option.split("=", 1)
                    values[key.strip()] = value.strip()
            if "margin" in values:
                parsed = length_to_mm(values["margin"])
                if parsed is not None:
                    margins.update({side: parsed for side in ("top", "bottom", "left", "right")})
            for side in ("top", "bottom", "left", "right"):
                if side in values:
                    parsed = length_to_mm(values[side])
                    if parsed is not None:
                        margins[side] = parsed
    return margins


def support_file_paths(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"\\supportfile\{([^}]+)\}", text)))


def code_listing_paths(text: str) -> list[str]:
    return list(
        dict.fromkeys(
            re.findall(r"\\lstinputlisting(?:\[[^]]*\])?\{([^}]+)\}", text)
        )
    )


def is_code_path(reference: str) -> bool:
    return bool(
        re.search(
            r"\.(?:py|m|mlx|r|ipynb|jl|cpp|c|java)$",
            reference,
            re.I,
        )
    )


def normalized_delivery_path(reference: str) -> str:
    return reference.replace("\\", "/").lstrip("./")


def referenced_files(text: str) -> list[str]:
    paths = support_file_paths(text)
    paths.extend(code_listing_paths(text))
    paths.extend(re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}", text))
    return list(dict.fromkeys(paths))


def reference_exists(tex_dir: Path, reference: str) -> bool:
    if "\\" in reference or "#" in reference:
        return True
    path = tex_dir / reference
    if path.is_file():
        return True
    if path.suffix:
        return False
    return any(
        path.with_suffix(extension).is_file()
        for extension in (".pdf", ".png", ".jpg", ".jpeg")
    )


def inspect_tex(
    text: str,
    tex_path: Path,
    code_placement: str,
    errors: list[str],
    warnings: list[str],
) -> dict[str, object]:
    clean = strip_latex_comments(text)
    compact = compact_text(clean)
    margins = geometry_margins_mm(tex_path, clean)
    if all(side in margins for side in ("top", "bottom", "left", "right")):
        for side, value in margins.items():
            if value < 25.0:
                errors.append(f"{side}页边距为{value:.1f}mm，低于25mm")
    else:
        warnings.append("无法自动确认四周页边距，需人工核对均不小于25mm")

    if r"\tableofcontents" in clean:
        errors.append("电子版论文不得设置目录")
    for label, token in {
        "摘要环境": r"\begin{cumcmabstract}",
        "关键词": r"\keywords{",
        "附录": r"\appendix",
    }.items():
        if token not in clean:
            errors.append(f"缺少{label}: {token}")

    if r"\CumcmBodyStart" not in clean or r"\CumcmMainMatterEnd" not in clean:
        warnings.append("未检测到内置正文页标记；自定义模板需用--main-pages提供正文页数")
    else:
        positions = (
            clean.find(r"\begin{cumcmabstract}"),
            clean.find(r"\keywords{"),
            clean.find(r"\CumcmBodyStart"),
            clean.find(r"\appendix"),
        )
        if all(position >= 0 for position in positions) and positions != tuple(sorted(positions)):
            errors.append("摘要、关键词、正文和附录的顺序不正确")

    author = re.search(r"\\author\s*\{([^}]*)\}", clean, re.S)
    if author and author.group(1).strip():
        errors.append("电子版论文的author字段必须为空")
    if re.search(r"(?:C:\\\\Users\\\\[^\\\s]+|/home/[^/\s]+)", clean):
        errors.append("检测到可能泄露用户名的绝对路径")
    if re.search(r"(?:TODO|待补充|待确认|交付前必须|占位)", clean, re.I):
        errors.append("检测到未清理的模板提示或占位文字")
    for placeholder in MAIN_TEMPLATE_PLACEHOLDERS:
        if placeholder in clean:
            errors.append(f"检测到未替换的论文模板内容: {placeholder}")

    support_refs = support_file_paths(clean)
    listing_refs = code_listing_paths(clean)
    has_inline_code = bool(re.search(r"\\begin\{(?:lstlisting|minted)\}", clean))
    has_appendix_code = bool(listing_refs) or has_inline_code
    support_code_refs = [reference for reference in support_refs if is_code_path(reference)]
    no_program = compact_text(NO_PROGRAM_DECLARATION) in compact
    if not no_program:
        if code_placement in {"appendix", "both"} and not has_appendix_code:
            errors.append(
                f"附录缺少完整代码；未使用程序时必须声明“{NO_PROGRAM_DECLARATION}”"
            )
        if code_placement in {"support", "both"} and not support_code_refs:
            errors.append(
                f"支撑材料清单缺少源程序；未使用程序时必须声明“{NO_PROGRAM_DECLARATION}”"
            )
        if code_placement == "both" and listing_refs:
            support_paths = {normalized_delivery_path(item) for item in support_code_refs}
            for reference in listing_refs:
                if normalized_delivery_path(reference) not in support_paths:
                    errors.append(f"附录源程序未列入支撑材料清单: {reference}")

    no_support = compact_text(NO_SUPPORT_DECLARATION) in compact
    if not support_refs and not no_support:
        errors.append(f"附录缺少支撑材料清单；无支撑材料时必须声明“{NO_SUPPORT_DECLARATION}”")
    if support_refs and no_support:
        errors.append("支撑材料清单与“没有支撑材料”声明冲突")

    missing_references = [
        reference
        for reference in referenced_files(clean)
        if not reference_exists(tex_path.parent, reference)
    ]
    for reference in missing_references:
        errors.append(f"引用的交付文件不存在: {reference}")

    ai_markers = re.findall(r"\\aimark\{([^{}]+)\}", clean)
    ai_used = bool(ai_markers)
    if ai_used:
        if any(not marker.isdigit() for marker in ai_markers):
            errors.append("AI标记必须使用连续正整数，例如\\aimark{1}")
        else:
            marker_numbers = [int(marker) for marker in ai_markers]
            expected_numbers = list(range(1, len(marker_numbers) + 1))
            if marker_numbers != expected_numbers:
                errors.append(
                    "AI标记必须按正文出现顺序从1连续编号，"
                    f"当前为: {marker_numbers}"
                )
    no_ai = compact_text(NO_AI_DECLARATION) in compact
    if ai_used and no_ai:
        errors.append("论文同时包含AI标记和未使用AI声明")
    elif not ai_used and not no_ai:
        errors.append(f"未检测到AI标记；未使用AI时必须声明“{NO_AI_DECLARATION}”")
    bibliography_match = re.search(
        r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}",
        clean,
        re.S,
    )
    bibliography = bibliography_match.group(0) if bibliography_match else ""
    if ai_used and not re.search(
        r"AI\s*工具|Codex|ChatGPT|DeepSeek|Claude|OpenAI|Anthropic",
        bibliography,
        re.I,
    ):
        errors.append("使用AI时必须在参考文献中列出实际使用的AI工具")
    if no_ai and bibliography_match:
        declaration_position = compact.find(compact_text(NO_AI_DECLARATION))
        bibliography_end = compact.find(compact_text(r"\end{thebibliography}"))
        if declaration_position < bibliography_end:
            errors.append("未使用AI声明必须位于参考文献之后")

    return {
        "ai_used": ai_used,
        "ai_markers": ai_markers,
        "no_support": no_support,
        "support_refs": support_refs,
        "code_placement": code_placement,
    }


def inspect_ai_details_tex(
    tex_path: Path,
    expected_markers: list[str],
    errors: list[str],
    warnings: list[str],
) -> None:
    if not tex_path.is_file():
        errors.append(f"缺少AI工具使用详情源文件: {tex_path}")
        return
    text = strip_latex_comments(tex_path.read_text(encoding="utf-8"))
    compact = compact_text(text)
    if "\\title{AI工具使用详情}" not in compact:
        errors.append("AI工具使用详情源文件标题不正确")
    author = re.search(r"\\author\s*\{([^}]*)\}", text, re.S)
    if author and author.group(1).strip():
        errors.append("AI工具使用详情的author字段必须为空")
    if re.search(r"(?:填写|待补充|待确认|示例内容|逐项说明哪些)", text):
        errors.append("AI工具使用详情仍含模板占位内容")
    for required in ("工具", "使用目的", "关键交互", "采纳", "人工修改"):
        if required not in text:
            errors.append(f"AI工具使用详情缺少必要内容: {required}")
    detail_markers = set(re.findall(r"AI\s*[-—–]\s*([0-9]+)", text, re.I))
    for marker in expected_markers:
        if marker not in detail_markers:
            errors.append(f"AI工具使用详情缺少正文标记对应项: AI-{marker}")
    unexpected_markers = sorted(detail_markers - set(expected_markers), key=int)
    for marker in unexpected_markers:
        errors.append(f"AI工具使用详情包含正文未使用的标记: AI-{marker}")
    margins = geometry_margins_mm(tex_path, text)
    if all(side in margins for side in ("top", "bottom", "left", "right")):
        for side, value in margins.items():
            if value < 25.0:
                errors.append(f"AI详情{side}页边距为{value:.1f}mm，低于25mm")
    else:
        warnings.append("无法自动确认AI工具使用详情的四周页边距")


def archive_contains(names: set[str], required: str) -> bool:
    normalized = required.replace("\\", "/").lstrip("./")
    return any(name == normalized or name.endswith("/" + normalized) for name in names)


def inspect_support_archive(
    archive: Path | None,
    required_paths: list[str],
    ai_pdf: Path | None,
    ai_used: bool,
    no_support: bool,
    errors: list[str],
    warnings: list[str],
    metrics: list[str],
) -> None:
    archive_required = bool(required_paths) or ai_used
    if archive is None:
        if archive_required:
            errors.append("缺少支撑材料压缩包")
        elif not no_support:
            errors.append(f"无压缩包时附录必须声明“{NO_SUPPORT_DECLARATION}”")
        return
    if not archive.is_file():
        errors.append(f"缺少支撑材料压缩包: {archive}")
        return
    metrics.append(f"支撑材料大小={archive.stat().st_size / (1024 * 1024):.2f} MiB")
    if archive.suffix.lower() not in {".zip", ".rar"}:
        errors.append("支撑材料必须使用ZIP或RAR格式")
        return
    if archive.stat().st_size > MAX_FILE_BYTES:
        errors.append("支撑材料压缩包超过20 MB提交上限")
    if no_support:
        errors.append("已提供支撑材料压缩包，但附录声明没有支撑材料")

    required = list(required_paths)
    if ai_used:
        if ai_pdf is None or not ai_pdf.is_file():
            errors.append("使用AI时缺少AI工具使用详情PDF")
        else:
            required.append(ai_pdf.name)

    if archive.suffix.lower() == ".rar":
        warnings.append("RAR内容未自动展开，需人工核对清单和AI详情是否在压缩包内")
        return
    try:
        with zipfile.ZipFile(archive) as bundle:
            bad_member = bundle.testzip()
            if bad_member:
                errors.append(f"支撑材料ZIP损坏: {bad_member}")
            names = {
                name.replace("\\", "/").lstrip("./")
                for name in bundle.namelist()
                if not name.endswith("/")
            }
    except zipfile.BadZipFile:
        errors.append("支撑材料ZIP无法读取")
        return
    for required_path in required:
        if not archive_contains(names, required_path):
            errors.append(f"支撑材料压缩包缺少文件: {required_path}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tex", type=Path)
    parser.add_argument("--pdf", type=Path)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--aux", type=Path)
    parser.add_argument("--main-pages", type=int)
    parser.add_argument("--ai-details-pdf", type=Path)
    parser.add_argument("--ai-details-tex", type=Path)
    parser.add_argument("--support-archive", type=Path)
    parser.add_argument(
        "--code-placement",
        choices=("appendix", "support", "both"),
        default="both",
        help=(
            "Required source-code locations; cumcm-2026 requires both the "
            "paper appendix and support archive"
        ),
    )
    parser.add_argument("--max-main-pages", type=int, default=30)
    args = parser.parse_args()

    if not args.tex.is_file():
        parser.error(f"not a file: {args.tex}")
    text = args.tex.read_text(encoding="utf-8")
    errors: list[str] = []
    warnings: list[str] = []
    metrics: list[str] = []

    features = inspect_tex(text, args.tex, args.code_placement, errors, warnings)
    inspect_log(args.log, errors, warnings)
    if args.pdf:
        inspect_pdf(
            args.pdf,
            args.aux,
            args.max_main_pages,
            args.main_pages,
            [args.tex],
            errors,
            warnings,
            metrics,
        )
    else:
        warnings.append("未提供PDF文件，跳过成品级格式检查")

    ai_used = bool(features["ai_used"])
    if ai_used and args.ai_details_tex is None:
        errors.append("使用AI时必须提供AI工具使用详情源文件")
    if args.ai_details_tex:
        inspect_ai_details_tex(
            args.ai_details_tex,
            list(features["ai_markers"]),
            errors,
            warnings,
        )
    if ai_used and args.ai_details_pdf is None:
        errors.append("使用AI时必须提供AI工具使用详情PDF")
    if args.ai_details_pdf:
        inspect_auxiliary_pdf(
            args.ai_details_pdf,
            args.ai_details_tex,
            errors,
            warnings,
            metrics,
        )

    inspect_support_archive(
        args.support_archive,
        list(features["support_refs"]),
        args.ai_details_pdf,
        ai_used,
        bool(features["no_support"]),
        errors,
        warnings,
        metrics,
    )

    print("CUMCM format audit")
    for item in metrics:
        print(f"METRIC: {item}")
    for item in errors:
        print(f"ERROR: {item}")
    for item in warnings:
        print(f"WARN: {item}")
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
