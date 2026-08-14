#!/usr/bin/env python3
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from pypdf import PdfWriter


REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = REPO_ROOT / "src" / "write-cumcm-paper" / "scripts" / "audit_format.py"


def complete_tex(
    *,
    ai_used: bool = False,
    with_code: bool = False,
    with_support: bool = False,
    appendix_code: bool | None = None,
    support_code: bool | None = None,
    markers: bool = True,
) -> str:
    appendix_code = with_code if appendix_code is None else appendix_code
    support_code = with_code if support_code is None else support_code
    uses_program = appendix_code or support_code
    ai_abstract = r"\aimark{1}" if ai_used else ""
    ai_reference = (
        r"\item[]\textbf{AI工具使用说明：}Codex, GPT-5, OpenAI, 2026-07-10."
        if ai_used
        else ""
    )
    no_ai = "" if ai_used else "本参赛队未使用任何 AI 工具。"
    body_start = r"\CumcmBodyStart" if markers else r"\newpage"
    main_end = r"\CumcmMainMatterEnd" if markers else ""
    if appendix_code:
        program = r"\lstinputlisting{code.py}"
    elif uses_program:
        program = ""
    else:
        program = "本论文没有用到程序。"
    support_entries: list[str] = []
    if support_code:
        support_entries.append(r"\supportfile{code.py}{全部问题}{完整源程序}")
    if with_support:
        support_entries.append(r"\supportfile{data/result.csv}{问题一}{问题一结果}")
    if ai_used:
        support_entries.append(
            r"\supportfile{AI 工具使用详情.pdf}{全文}{AI工具使用详情}"
        )
    support = " ".join(support_entries) if support_entries else "本论文没有支撑材料。"
    return rf"""
\usepackage[a4paper,margin=25mm]{{geometry}}
\author{{}}
\begin{{cumcmabstract}}摘要包含结果123。{ai_abstract}\end{{cumcmabstract}}
\keywords{{建模；检验；结果}}
{body_start}
\section{{问题重述}}正文
\begin{{thebibliography}}{{9}}\bibitem{{x}}参考文献{ai_reference}\end{{thebibliography}}
{no_ai}
{main_end}
\appendix
支撑材料清单：{support}
完整源程序代码：{program}
"""


VALID_AI_TEX = r"""
\usepackage[a4paper,margin=25mm]{geometry}
\title{AI 工具使用详情}
\author{}
AI-1；工具与模型；对应位置与使用目的；关键交互记录；采纳内容；人工修改与核验。
"""


class FormatAuditTests(unittest.TestCase):
    def run_audit(
        self,
        tex: str,
        *,
        pdf_size: tuple[float, float] | None = None,
        aux: str | None = None,
        main_pages: int | None = None,
        ai_tex_content: str | None = None,
        ai_pdf_name: str | None = None,
        archive_name: str | None = None,
        archive_members: list[str] | None = None,
        corrupt_archive: bool = False,
        pdf_metadata: dict[str, str] | None = None,
        stale_pdf: bool = False,
        code_placement: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tex_path = root / "main.tex"
            tex_path.write_text(tex, encoding="utf-8")
            (root / "code.py").write_text("print('ok')\n", encoding="utf-8")
            data_dir = root / "data"
            data_dir.mkdir()
            (data_dir / "result.csv").write_text(
                "metric,value\nx,1\n", encoding="utf-8"
            )
            arguments = [sys.executable, str(AUDIT_SCRIPT), str(tex_path)]
            if code_placement is not None:
                arguments.extend(["--code-placement", code_placement])

            if pdf_size:
                pdf_path = root / "main.pdf"
                self.write_pdf(pdf_path, pdf_size, pdf_metadata)
                if stale_pdf:
                    newer = pdf_path.stat().st_mtime + 5
                    os.utime(tex_path, (newer, newer))
                arguments.extend(["--pdf", str(pdf_path)])
            if aux is not None:
                aux_path = root / "main.aux"
                aux_path.write_text(aux, encoding="utf-8")
                arguments.extend(["--aux", str(aux_path)])
            if main_pages is not None:
                arguments.extend(["--main-pages", str(main_pages)])

            ai_tex_path: Path | None = None
            if ai_tex_content is not None:
                ai_tex_path = root / "ai-use-details.tex"
                ai_tex_path.write_text(ai_tex_content, encoding="utf-8")
                arguments.extend(["--ai-details-tex", str(ai_tex_path)])

            ai_pdf_path: Path | None = None
            if ai_pdf_name is not None:
                ai_pdf_path = root / ai_pdf_name
                self.write_pdf(ai_pdf_path, (595.28, 841.89))
                arguments.extend(["--ai-details-pdf", str(ai_pdf_path)])

            if archive_name is not None:
                archive_path = root / archive_name
                if corrupt_archive:
                    archive_path.write_bytes(b"not a zip")
                elif archive_path.suffix.lower() == ".zip":
                    with zipfile.ZipFile(archive_path, "w") as bundle:
                        for member in archive_members or []:
                            if ai_pdf_path and member == ai_pdf_path.name:
                                bundle.write(ai_pdf_path, member)
                            else:
                                bundle.writestr(member, "fixture")
                else:
                    archive_path.write_bytes(b"archive")
                arguments.extend(["--support-archive", str(archive_path)])

            environment = os.environ.copy()
            environment["PYTHONUTF8"] = "1"
            return subprocess.run(
                arguments,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=environment,
            )

    @staticmethod
    def write_pdf(
        path: Path,
        size: tuple[float, float],
        metadata: dict[str, str] | None = None,
    ) -> None:
        writer = PdfWriter()
        writer.add_blank_page(width=size[0], height=size[1])
        if metadata:
            writer.add_metadata(metadata)
        with path.open("wb") as stream:
            writer.write(stream)

    def test_no_ai_no_program_no_support_paper_passes_source_gate(self) -> None:
        result = self.run_audit(complete_tex())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_margin_below_25mm_is_rejected(self) -> None:
        result = self.run_audit(
            complete_tex().replace("margin=25mm", "margin=20mm")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("页边距为20.0mm", result.stdout)

    def test_no_ai_declaration_is_required(self) -> None:
        tex = complete_tex().replace("本参赛队未使用任何 AI 工具。", "")
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("未使用AI时必须声明", result.stdout)

    def test_no_ai_declaration_must_follow_references(self) -> None:
        declaration = "本参赛队未使用任何 AI 工具。"
        tex = complete_tex().replace(declaration, "")
        tex = tex.replace(
            r"\begin{thebibliography}{9}",
            declaration + "\n" + r"\begin{thebibliography}{9}",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须位于参考文献之后", result.stdout)

    def test_ai_tool_must_be_listed_in_references(self) -> None:
        tex = complete_tex(ai_used=True).replace(
            r"\item[]\textbf{AI工具使用说明：}Codex, GPT-5, OpenAI, 2026-07-10.",
            "",
        )
        result = self.run_audit(
            tex,
            ai_tex_content=VALID_AI_TEX,
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["AI 工具使用详情.pdf"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须在参考文献中列出", result.stdout)

    def test_no_program_declaration_is_required_without_code(self) -> None:
        result = self.run_audit(
            complete_tex().replace("本论文没有用到程序。", "")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("附录缺少完整代码", result.stdout)

    def test_no_support_declaration_is_required_without_list(self) -> None:
        result = self.run_audit(
            complete_tex().replace("本论文没有支撑材料。", "")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("附录缺少支撑材料清单", result.stdout)

    def test_template_placeholder_is_rejected(self) -> None:
        result = self.run_audit(complete_tex() + "赛题原题目")
        self.assertEqual(result.returncode, 1)
        self.assertIn("未替换的论文模板内容", result.stdout)

    def test_custom_template_can_supply_manual_page_count(self) -> None:
        result = self.run_audit(complete_tex(markers=False), main_pages=12)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("未检测到内置正文页标记", result.stdout)

    def test_table_of_contents_is_rejected(self) -> None:
        result = self.run_audit(complete_tex() + r"\tableofcontents")
        self.assertEqual(result.returncode, 1)
        self.assertIn("不得设置目录", result.stdout)

    def test_nonempty_author_is_rejected(self) -> None:
        result = self.run_audit(
            complete_tex().replace(r"\author{}", r"\author{某同学}")
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("author字段必须为空", result.stdout)

    def test_non_a4_pdf_is_rejected(self) -> None:
        result = self.run_audit(complete_tex(), pdf_size=(612, 792))
        self.assertEqual(result.returncode, 1)
        self.assertIn("非A4页面", result.stdout)

    def test_subject_and_keywords_metadata_are_allowed(self) -> None:
        result = self.run_audit(
            complete_tex(),
            pdf_size=(595.28, 841.89),
            main_pages=1,
            pdf_metadata={"/Subject": "数学建模", "/Keywords": "优化,预测"},
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_pdf_author_metadata_is_rejected(self) -> None:
        result = self.run_audit(
            complete_tex(),
            pdf_size=(595.28, 841.89),
            main_pages=1,
            pdf_metadata={"/Author": "某同学"},
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("元数据/Author未清空", result.stdout)

    def test_stale_pdf_is_rejected(self) -> None:
        result = self.run_audit(
            complete_tex(),
            pdf_size=(595.28, 841.89),
            main_pages=1,
            stale_pdf=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须重新构建", result.stdout)

    def test_missing_referenced_file_is_rejected(self) -> None:
        tex = complete_tex(with_code=True).replace("code.py", "missing.py")
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("引用的交付文件不存在: missing.py", result.stdout)

    def test_cumcm_2026_default_requires_code_in_appendix_and_support(self) -> None:
        result = self.run_audit(
            complete_tex(with_code=True),
            archive_name="support.zip",
            archive_members=["code.py"],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_default_rejects_appendix_code_missing_from_support_list(self) -> None:
        result = self.run_audit(
            complete_tex(appendix_code=True, support_code=False)
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("支撑材料清单缺少源程序", result.stdout)

    def test_support_only_policy_accepts_code_without_appendix_listing(self) -> None:
        result = self.run_audit(
            complete_tex(appendix_code=False, support_code=True),
            archive_name="support.zip",
            archive_members=["code.py"],
            code_placement="support",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_appendix_only_policy_accepts_code_without_support_archive(self) -> None:
        result = self.run_audit(
            complete_tex(appendix_code=True, support_code=False),
            code_placement="appendix",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_support_archive_must_contain_listed_source_code(self) -> None:
        result = self.run_audit(
            complete_tex(with_code=True),
            archive_name="support.zip",
            archive_members=["notes.txt"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("压缩包缺少文件: code.py", result.stdout)

    def test_main_page_limit_uses_aux_markers(self) -> None:
        aux = "\n".join(
            (
                r"\newlabel{cumcm:body-start}{{}{2}}",
                r"\newlabel{cumcm:main-end}{{}{32}}",
            )
        )
        result = self.run_audit(
            complete_tex(), pdf_size=(595.28, 841.89), aux=aux
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("正文页数为31", result.stdout)

    def test_main_page_limit_accepts_manual_override(self) -> None:
        result = self.run_audit(
            complete_tex(markers=False),
            pdf_size=(595.28, 841.89),
            main_pages=31,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("正文页数为31", result.stdout)

    def test_ai_use_requires_details_files_and_archive(self) -> None:
        result = self.run_audit(complete_tex(ai_used=True))
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须提供AI工具使用详情源文件", result.stdout)
        self.assertIn("缺少支撑材料压缩包", result.stdout)

    def test_ai_details_placeholders_are_rejected(self) -> None:
        result = self.run_audit(
            complete_tex(ai_used=True),
            ai_tex_content=VALID_AI_TEX + "填写工具和模型",
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["AI 工具使用详情.pdf"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("仍含模板占位内容", result.stdout)

    def test_ai_markers_must_be_continuous(self) -> None:
        tex = complete_tex(ai_used=True).replace(r"\aimark{1}", r"\aimark{2}")
        result = self.run_audit(
            tex,
            ai_tex_content=VALID_AI_TEX.replace("AI-1", "AI-2"),
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["AI 工具使用详情.pdf"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须按正文出现顺序从1连续编号", result.stdout)

    def test_ai_details_must_map_every_body_marker(self) -> None:
        tex = complete_tex(ai_used=True)
        result = self.run_audit(
            tex,
            ai_tex_content=VALID_AI_TEX.replace("AI-1", "AI-2"),
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["AI 工具使用详情.pdf"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("缺少正文标记对应项: AI-1", result.stdout)
        self.assertIn("包含正文未使用的标记: AI-2", result.stdout)

    def test_ai_details_official_filename_is_accepted(self) -> None:
        result = self.run_audit(
            complete_tex(ai_used=True),
            ai_tex_content=VALID_AI_TEX,
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["AI 工具使用详情.pdf"],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_zip_with_listed_support_file_passes(self) -> None:
        result = self.run_audit(
            complete_tex(with_support=True),
            archive_name="support.zip",
            archive_members=["data/result.csv"],
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_zip_must_contain_listed_support_file(self) -> None:
        result = self.run_audit(
            complete_tex(with_support=True),
            archive_name="support.zip",
            archive_members=["other.csv"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("压缩包缺少文件: data/result.csv", result.stdout)

    def test_ai_pdf_must_be_inside_support_zip(self) -> None:
        result = self.run_audit(
            complete_tex(ai_used=True),
            ai_tex_content=VALID_AI_TEX,
            ai_pdf_name="AI 工具使用详情.pdf",
            archive_name="support.zip",
            archive_members=["notes.txt"],
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("压缩包缺少文件: AI 工具使用详情.pdf", result.stdout)

    def test_corrupt_zip_is_rejected(self) -> None:
        result = self.run_audit(
            complete_tex(with_support=True),
            archive_name="support.zip",
            corrupt_archive=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("ZIP无法读取", result.stdout)


if __name__ == "__main__":
    unittest.main()
