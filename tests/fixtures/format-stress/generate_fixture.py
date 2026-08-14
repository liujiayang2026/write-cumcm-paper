#!/usr/bin/env python3
"""Generate and optionally build a deterministic CUMCM format stress fixture."""

from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream
from reportlab.pdfgen import canvas


REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_ROOT = REPO_ROOT / "src" / "write-cumcm-paper"
BUILD_SCRIPT = SKILL_ROOT / "scripts" / "build_latex.py"
STYLE_SOURCE = SKILL_ROOT / "assets" / "latex-template" / "cumcm-paper.sty"
AI_PDF_NAME = "AI 工具使用详情.pdf"
BUILD_SUFFIXES = (".aux", ".fdb_latexmk", ".fls", ".log", ".out", ".pdf", ".xdv")

PARAGRAPHS = (
    "本页用于验证中文正文在固定版心中的换行、缩进和段间衔接。测试文字只描述排版目标，不承担真实赛题论证功能。所有数值均由生成器确定，因此图、表、公式和支撑文件之间可以进行机械核对。",
    "版式检查关注标题层级、行距、页边距、页码、浮动体位置和跨页连续性。生成过程保持确定性，相同参数应产生相同的文件结构和页面组成，从而适合作为回归测试夹具。",
    "图形采用矢量 PDF 与高分辨率 PNG 两种格式，用于检查多子图、宽图、灰度曲线和位图缩放。表格同时覆盖普通三线表、宽表和跨页长表，并包含中文文件名与较长字段。",
    "公式部分包含矩阵、分段函数、多行对齐式和带上下标的变量。代码附录包含多个较长源文件，用于观察行号、自动换行、分页和中文路径在最终 PDF 中的表现。",
    "本夹具不以字数、公式数量或图表数量评价论文内容，只验证最终交付格式。正文页数由 AUX 标签计算，生成器通过增加或减少稳定分页单元，使通过版与失败版精确落在三十页边界两侧。",
)


def run(command: list[str], cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, check=False)
    if completed.returncode:
        raise SystemExit(completed.returncode)


def remove_build_products(root: Path, stem: str) -> None:
    for suffix in BUILD_SUFFIXES:
        (root / f"{stem}{suffix}").unlink(missing_ok=True)


def aux_page(aux_text: str, label: str) -> int | None:
    match = re.search(
        rf"\\newlabel\{{{re.escape(label)}\}}\{{\{{.*?\}}\{{(\d+)\}}",
        aux_text,
    )
    return int(match.group(1)) if match else None


def main_page_count(aux_path: Path) -> int:
    text = aux_path.read_text(encoding="utf-8", errors="replace")
    start = aux_page(text, "cumcm:body-start")
    end = aux_page(text, "cumcm:main-end")
    if start is None or end is None or end < start:
        raise RuntimeError("Unable to read body page labels from AUX")
    return end - start + 1


def remove_unused_font_resources(path: Path) -> None:
    """Remove ReportLab's empty text setup and default font from a text-free PDF."""
    reader = PdfReader(path)
    writer = PdfWriter()
    for source_page in reader.pages:
        writer.add_page(source_page)
    for page in writer.pages:
        content = ContentStream(page.get_contents(), writer)
        content.operations = [
            operation
            for operation in content.operations
            if operation[1] not in {b"BT", b"Tf", b"TL", b"ET"}
        ]
        page.replace_contents(content)
        resources = page["/Resources"].get_object()
        resources.pop("/Font", None)
    temporary = path.with_name(f"{path.stem}.clean{path.suffix}")
    with temporary.open("wb") as stream:
        writer.write(stream)
    temporary.replace(path)


def draw_vector_chart(path: Path, index: int, width: int = 460, height: int = 260) -> None:
    pdf = canvas.Canvas(str(path), pagesize=(width, height))
    pdf.setFillColorRGB(0.98, 0.98, 0.98)
    pdf.rect(0, 0, width, height, stroke=0, fill=1)
    pdf.setStrokeColorRGB(0.15, 0.15, 0.15)
    pdf.setLineWidth(1)
    pdf.line(48, 38, width - 24, 38)
    pdf.line(48, 38, 48, height - 24)
    for grid in range(1, 5):
        y = 38 + grid * (height - 70) / 5
        pdf.setStrokeColorRGB(0.82, 0.82, 0.82)
        pdf.line(48, y, width - 24, y)
    colors = ((0.12, 0.35, 0.62), (0.70, 0.22, 0.18), (0.20, 0.55, 0.32))
    for curve, color in enumerate(colors):
        pdf.setStrokeColorRGB(*color)
        pdf.setLineWidth(1.6)
        points: list[tuple[float, float]] = []
        for step in range(81):
            x = 48 + step * (width - 78) / 80
            phase = index * 0.31 + curve * 0.9
            value = 0.50 + 0.24 * math.sin(step / 9 + phase) + 0.06 * curve
            y = 38 + value * (height - 72)
            points.append((x, y))
        path_object = pdf.beginPath()
        path_object.moveTo(*points[0])
        for point in points[1:]:
            path_object.lineTo(*point)
        pdf.drawPath(path_object, stroke=1, fill=0)
    pdf.save()
    remove_unused_font_resources(path)


def draw_panorama(path: Path) -> None:
    draw_vector_chart(path, 99, width=760, height=250)


def draw_heatmap(path: Path) -> None:
    width, height = 1400, 820
    image = Image.new("RGB", (width, height), "white")
    drawing = ImageDraw.Draw(image)
    left, top, right, bottom = 100, 70, 1320, 740
    columns, rows = 24, 14
    cell_width = (right - left) / columns
    cell_height = (bottom - top) / rows
    for row in range(rows):
        for column in range(columns):
            value = (math.sin(column / 3.2) + math.cos(row / 2.4) + 2) / 4
            shade = int(245 - 165 * value)
            color = (shade, min(250, shade + 18), min(255, shade + 35))
            x0 = left + column * cell_width
            y0 = top + row * cell_height
            drawing.rectangle(
                (x0, y0, x0 + cell_width + 1, y0 + cell_height + 1),
                fill=color,
            )
    drawing.rectangle((left, top, right, bottom), outline=(30, 30, 30), width=3)
    drawing.text((left, 24), "High-resolution deterministic heatmap", fill=(20, 20, 20))
    image.save(path, dpi=(320, 320))


def write_assets(root: Path) -> None:
    figures = root / "figures"
    data = root / "data"
    code = root / "code"
    figures.mkdir(parents=True, exist_ok=True)
    data.mkdir(parents=True, exist_ok=True)
    code.mkdir(parents=True, exist_ok=True)
    for index in range(1, 9):
        draw_vector_chart(figures / f"vector-{index:02d}.pdf", index)
    draw_panorama(figures / "panorama-wide.pdf")
    draw_heatmap(figures / "heatmap-320dpi.png")

    rows = ["index,value,error,category"]
    for index in range(1, 181):
        value = 50 + 8 * math.sin(index / 11)
        error = abs(math.cos(index / 7)) / 20
        rows.append(f"{index},{value:.6f},{error:.6f},group-{index % 7}")
    (data / "long-results.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    (data / "中文字段与长文件名结果表.csv").write_text(
        "序号,目标值,误差,说明\n1,1.000000,0.000000,确定性校验\n",
        encoding="utf-8",
    )

    solver_lines = [
        '"""Deterministic solver used by the format fixture."""',
        "from __future__ import annotations",
        "",
        "import math",
        "",
    ]
    for index in range(1, 181):
        solver_lines.extend(
            (
                f"def component_{index:03d}(x: float) -> float:",
                f"    \"\"\"Return deterministic component {index:03d}.\"\"\"",
                f"    return math.sin(x / {index + 1}) + {index / 1000:.3f}",
                "",
            )
        )
    solver_lines.extend(("if __name__ == '__main__':", "    print(component_001(1.0))", ""))
    (code / "solver.py").write_text("\n".join(solver_lines), encoding="utf-8")

    validation_lines = [
        '"""Validation pipeline for the format fixture."""',
        "from __future__ import annotations",
        "",
    ]
    for index in range(1, 141):
        validation_lines.extend(
            (
                f"def check_{index:03d}(value: float) -> bool:",
                f"    return abs(value - {index / 100:.2f}) <= 1e-9",
                "",
            )
        )
    (code / "validation_pipeline.py").write_text(
        "\n".join(validation_lines), encoding="utf-8"
    )
    (code / "路径与文件名测试_最终版本.py").write_text(
        "# 中文文件名与路径压力测试\n"
        "from pathlib import Path\n\n"
        + "\n".join(
            f"RESULT_{index:03d} = {index}  # deterministic fixture line"
            for index in range(1, 181)
        )
        + "\n\nPath('data/marker.txt').write_text('ok', encoding='utf-8')\n",
        encoding="utf-8",
    )


def longtable_rows() -> str:
    rows: list[str] = []
    for index in range(1, 111):
        value = 40 + 6 * math.sin(index / 8)
        error = abs(math.cos(index / 13)) / 30
        rows.append(
            f"{index} & {value:.3f} & {error:.4f} & 第{index}组确定性记录 \\\\"
        )
    return "\n".join(rows)


def filler_page(index: int) -> str:
    paragraph_text = "\n\n".join(PARAGRAPHS[:4])
    return rf"""
\clearpage
\section{{稳定分页单元 {index:02d}}}
{paragraph_text}
\begin{{equation}}
  q_{{{index}}}=\frac{{{index}+1}}{{{index}+2}}+\sum_{{j=1}}^{{6}}\frac{{j}}{{{index}+j}}.
\end{{equation}}
\begin{{table}}[H]
\centering
\caption{{稳定分页单元 {index:02d} 的校验值}}
\begin{{tabular}}{{ccc}}
\toprule 指标 & 数值 & 状态 \\ \midrule
页内编号 & {index} & 正常 \\
固定精度 & 1.000 & 正常 \\
\bottomrule
\end{{tabular}}
\end{{table}}
"""


def main_tex(filler_pages: int) -> str:
    overview = "\n\n".join(PARAGRAPHS)
    fillers = "\n".join(filler_page(index) for index in range(1, filler_pages + 1))
    return rf"""
\documentclass[UTF8,zihao=-4,a4paper,fontset=fandol]{{ctexart}}
\usepackage{{cumcm-paper}}
\title{{CUMCM 格式压力测试文档}}
\author{{}}
\date{{}}
\begin{{document}}
\maketitle
\begin{{cumcmabstract}}
本文构造确定性的格式压力夹具，对摘要首页、正文三十页边界、多图、多表、跨页长表、复杂公式、代码附录、中文文件名和支撑材料压缩包进行联合验证。生成器自动校准正文页数，并核对全部资产与清单一致。\aimark{{1}}
\end{{cumcmabstract}}
\keywords{{格式压力测试；分页边界；跨页长表；交付审计}}
\CumcmBodyStart
\section{{测试范围与判定方法}}
{overview}
\clearpage
\section{{公式与符号压力测试}}
\begin{{align}}
  y_t &= \alpha_0+\sum_{{i=1}}^{{8}}\alpha_i x_{{t-i}}+\varepsilon_t, \\
  J(\boldsymbol{{x}}) &= \sum_{{i=1}}^{{n}}w_i\lvert x_i-\hat x_i\rvert
  +\lambda\lVert D\boldsymbol{{x}}\rVert_2^2, \\
  \boldsymbol{{A}} &=
  \begin{{bmatrix}}
    1 & 0 & \rho & 0 \\
    0 & 1 & 0 & \rho \\
    \rho & 0 & 1 & 0 \\
    0 & \rho & 0 & 1
  \end{{bmatrix}}, \\
  f(x) &=
  \begin{{cases}}
    x^2+\sin x, & x<0,\\
    \log(1+x)+\dfrac{{1}}{{1+x^2}}, & x\ge 0.
  \end{{cases}}
\end{{align}}
{PARAGRAPHS[3]}
\clearpage
\section{{多子图与矢量图}}
\begin{{figure}}[H]
\centering
\begin{{subfigure}}[t]{{0.48\textwidth}}
\includegraphics[width=\linewidth]{{figures/vector-01.pdf}}
\caption{{第一组曲线}}
\end{{subfigure}}\hfill
\begin{{subfigure}}[t]{{0.48\textwidth}}
\includegraphics[width=\linewidth]{{figures/vector-02.pdf}}
\caption{{第二组曲线}}
\end{{subfigure}}
\begin{{subfigure}}[t]{{0.48\textwidth}}
\includegraphics[width=\linewidth]{{figures/vector-03.pdf}}
\caption{{第三组曲线}}
\end{{subfigure}}\hfill
\begin{{subfigure}}[t]{{0.48\textwidth}}
\includegraphics[width=\linewidth]{{figures/vector-04.pdf}}
\caption{{第四组曲线}}
\end{{subfigure}}
\caption{{四组矢量曲线的双栏子图布局}}
\label{{fig:vector-grid}}
\end{{figure}}
\clearpage
\section{{宽图与高分辨率位图}}
\begin{{figure}}[H]
\centering
\includegraphics[width=\textwidth]{{figures/panorama-wide.pdf}}
\caption{{跨越版心宽度的全景矢量图}}
\end{{figure}}
\begin{{figure}}[H]
\centering
\includegraphics[width=0.88\textwidth]{{figures/heatmap-320dpi.png}}
\caption{{三百二十 DPI 位图缩放结果}}
\end{{figure}}
\clearpage
\section{{跨页长表}}
\begin{{longtable}}{{L{{0.10\textwidth}}L{{0.18\textwidth}}L{{0.18\textwidth}}L{{0.40\textwidth}}}}
\caption{{一百一十行跨页结果表}}\label{{tab:long-results}}\\
\toprule 序号 & 目标值 & 绝对误差 & 记录说明 \\ \midrule
\endfirsthead
\caption[]{{一百一十行跨页结果表（续）}}\\
\toprule 序号 & 目标值 & 绝对误差 & 记录说明 \\ \midrule
\endhead
\midrule \multicolumn{{4}}{{r}}{{续下页}}\\
\endfoot
\bottomrule
\endlastfoot
{longtable_rows()}
\end{{longtable}}
\clearpage
\section{{宽表、算法与长链接}}
\noindent\resizebox{{\textwidth}}{{!}}{{%
\begin{{tabular}}{{cccccccccc}}
\toprule
字段一 & 字段二 & 字段三 & 字段四 & 字段五 & 字段六 & 字段七 & 字段八 & 字段九 & 字段十 \\ \midrule
1.000 & 2.000 & 3.000 & 4.000 & 5.000 & 6.000 & 7.000 & 8.000 & 9.000 & 10.000 \\
\bottomrule
\end{{tabular}}}}
\begin{{algorithm}}[H]
\caption{{确定性分页校准算法}}
\begin{{algorithmic}}[1]
\State 初始化目标正文页数与稳定分页单元数量
\While{{当前页数不等于目标页数}}
  \State 编译文档并读取 AUX 页码标签
  \State 按页数差调整稳定分页单元数量
\EndWhile
\State 输出论文、AI 详情和支撑材料压缩包
\end{{algorithmic}}
\end{{algorithm}}
长链接断行测试：\url{{https://example.com/cumcm/format/stress/fixture/with/a/very/long/path/component-and-query?target=thirty-pages&mode=deterministic}}。
{PARAGRAPHS[1]}
{fillers}
\clearpage
\section{{最终一致性检查}}
\begin{{figure}}[H]
\centering
\includegraphics[width=0.47\textwidth]{{figures/vector-05.pdf}}\hfill
\includegraphics[width=0.47\textwidth]{{figures/vector-06.pdf}}
\caption{{末页浮动体与题注一致性检查}}
\end{{figure}}
{PARAGRAPHS[4]}
\begin{{thebibliography}}{{9}}
\bibitem{{ai}} Codex, GPT-5, OpenAI, 2026-07-10.
\bibitem{{format}} 全国大学生数学建模竞赛组委会. 全国大学生数学建模竞赛论文格式规范（2026年修订稿）.
\end{{thebibliography}}
\CumcmMainMatterEnd
\clearpage
\appendix
\ctexset{{section={{name={{附录,、}},number=\Alph{{section}}}}}}
\section{{支撑材料索引}}
\begin{{longtable}}{{L{{0.37\textwidth}}L{{0.13\textwidth}}L{{0.29\textwidth}}}}
\caption{{格式压力夹具支撑材料清单}}\label{{tab:support-stress}}\\
\toprule 文件名 & 对应部分 & 用途 \\ \midrule
\supportfile{{figures/vector-01.pdf}}{{多子图}}{{第一组矢量曲线}}
\supportfile{{figures/vector-02.pdf}}{{多子图}}{{第二组矢量曲线}}
\supportfile{{figures/vector-03.pdf}}{{多子图}}{{第三组矢量曲线}}
\supportfile{{figures/vector-04.pdf}}{{多子图}}{{第四组矢量曲线}}
\supportfile{{figures/vector-05.pdf}}{{末页检查}}{{第五组矢量曲线}}
\supportfile{{figures/vector-06.pdf}}{{末页检查}}{{第六组矢量曲线}}
\supportfile{{figures/vector-07.pdf}}{{备用资产}}{{第七组矢量曲线}}
\supportfile{{figures/vector-08.pdf}}{{备用资产}}{{第八组矢量曲线}}
\supportfile{{figures/panorama-wide.pdf}}{{宽图}}{{全景矢量图}}
\supportfile{{figures/heatmap-320dpi.png}}{{位图}}{{高分辨率热图}}
\supportfile{{data/long-results.csv}}{{长表}}{{完整一百八十行结果}}
\supportfile{{data/中文字段与长文件名结果表.csv}}{{文件名}}{{中文字段与路径检查}}
\supportfile{{code/solver.py}}{{代码附录}}{{主求解程序}}
\supportfile{{code/validation_pipeline.py}}{{代码附录}}{{验证程序}}
\supportfile{{code/路径与文件名测试_最终版本.py}}{{代码附录}}{{中文文件名程序}}
\supportfile{{AI 工具使用详情.pdf}}{{全文}}{{关键交互与人工核验记录}}
\bottomrule
\end{{longtable}}
\section{{完整源程序代码}}
\subsection{{主求解程序}}
\lstinputlisting[language=Python]{{code/solver.py}}
\subsection{{验证程序}}
\lstinputlisting[language=Python]{{code/validation_pipeline.py}}
\subsection{{中文文件名程序}}
\lstinputlisting[language=Python]{{code/路径与文件名测试_最终版本.py}}
\end{{document}}
"""


def ai_details_tex() -> str:
    rows = []
    for index in range(1, 13):
        marker = "AI-1" if index == 1 else f"记录-{index}"
        rows.append(
            f"{marker} & Codex，GPT-5 & 第{index}组格式检查 & "
            f"重要提示词为检查第{index}组页面、图表和文件结构；回复指出分页或命名风险。"
            f"仅采纳排版建议，数值和文件由生成器及审计脚本人工核验。 \\\\"
        )
    return rf"""
\documentclass[UTF8,zihao=-4,a4paper,fontset=fandol]{{ctexart}}
\usepackage[a4paper,margin=25mm]{{geometry}}
\usepackage{{booktabs,longtable,array,hyperref}}
\newcolumntype{{L}}[1]{{>{{\raggedright\arraybackslash}}p{{#1}}}}
\hypersetup{{hidelinks,pdfauthor={{}}}}
\title{{AI 工具使用详情}}
\author{{}}
\date{{}}
\begin{{document}}
\maketitle
\begin{{longtable}}{{L{{0.07\textwidth}}L{{0.18\textwidth}}L{{0.18\textwidth}}L{{0.41\textwidth}}}}
\toprule 正文标记/记录 & 工具与模型 & 对应位置与使用目的 & 关键交互记录、采纳内容及人工修改核验 \\ \midrule
\endfirsthead
\toprule 正文标记/记录 & 工具与模型 & 对应位置与使用目的 & 关键交互记录、采纳内容及人工修改核验 \\ \midrule
\endhead
{chr(10).join(rows)}
\bottomrule
\end{{longtable}}
\section*{{责任说明}}
夹具结构、生成代码、数据、页面目标与最终判断由测试维护者确定；AI 仅用于文字整理和排版风险检查。
\end{{document}}
"""


def write_sources(root: Path, filler_pages: int) -> None:
    (root / "main.tex").write_text(main_tex(filler_pages), encoding="utf-8")
    (root / "ai-use-details.tex").write_text(ai_details_tex(), encoding="utf-8")


def build_and_calibrate(root: Path, target_pages: int) -> int:
    remove_build_products(root, "main")
    filler_pages = max(1, target_pages - 10)
    for _ in range(6):
        write_sources(root, filler_pages)
        run([sys.executable, str(BUILD_SCRIPT), str(root / "main.tex")], root)
        actual = main_page_count(root / "main.aux")
        if actual == target_pages:
            break
        filler_pages += target_pages - actual
        if filler_pages < 0:
            raise RuntimeError("Core fixture is longer than requested target")
    else:
        raise RuntimeError("Unable to calibrate target body page count")

    remove_build_products(root, "ai-use-details")
    run([sys.executable, str(BUILD_SCRIPT), str(root / "ai-use-details.tex")], root)
    shutil.copy2(root / "ai-use-details.pdf", root / AI_PDF_NAME)
    archive = root / "支撑材料.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for folder in ("figures", "data", "code"):
            for path in sorted((root / folder).rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(root).as_posix())
        bundle.write(root / AI_PDF_NAME, AI_PDF_NAME)
    return filler_pages


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--target-main-pages", type=int, default=30)
    parser.add_argument("--build", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STYLE_SOURCE, root / "cumcm-paper.sty")
    write_assets(root)
    filler_pages = max(1, args.target_main_pages - 10)
    write_sources(root, filler_pages)
    if args.build:
        filler_pages = build_and_calibrate(root, args.target_main_pages)
        actual = main_page_count(root / "main.aux")
        print(f"TARGET_MAIN_PAGES={args.target_main_pages}")
        print(f"ACTUAL_MAIN_PAGES={actual}")
        print(f"FILLER_PAGES={filler_pages}")
        print(f"PDF={root / 'main.pdf'}")
        print(f"ARCHIVE={root / '支撑材料.zip'}")
    else:
        print(f"Generated source fixture at {root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
