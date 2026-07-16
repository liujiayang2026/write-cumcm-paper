# Session handoff: teacher materials review

Date: 2026-07-17

## Objective

Use the teacher materials at `C:\Users\32417\Desktop\资料` to establish the first real CUMCM content benchmark. Do not expand format rules or generate a paper before the evidence map is complete.

## Repository baseline

- Branch: `master`
- Starting commit: `594e2c9 feat: harden CUMCM format validation`
- Previous baseline: `python -m unittest discover -s tests` passed 30 tests.
- `pytest` is not installed.
- Source materials were read only. Extracted files and video frames are under ignored `.tmp/`.

## Inventory and media

- 34 top-level files, 337,393,079 bytes total.
- Five exact duplicate pairs were found.
- `数学建模算法全收录.pdf` has 799 pages and 30 chapters, but was created in 2011; concepts are useful while code and some methods are dated.
- The writing archive is mostly legacy material. It contains useful principles and unsafe advice, so it is not authoritative.
- The 34-slide PPT covers team roles, contest basics, model taxonomy, MATLAB/Lingo/Python, visualization, and paper structure.
- The MP4 is 31:51, H.264 2160x1080 with mono AAC audio. Keyframes show the same PPT with live annotations and Q&A at the end.
- No local Whisper, faster-whisper, or Vosk installation was found. Visual/PPT analysis is complete; audio transcription is not.
- The EMMX mind map covers evaluation, prediction, optimization, classification, differential-equation, probability, and graph/network methods.

## Main opportunity: 2022 C benchmark

The materials nearly form a complete benchmark for `2022 C - 古代玻璃制品的成分分析与鉴别`:

- Official problem: `CUMCM-2022.rar` -> `C题.rar` -> `C题.pdf`.
- Official data: `附件.xlsx` with `表单1` (58 x 5), `表单2` (69 x 15), and `表单3` (8 x 16).
- Training papers: `80组 22C.pdf`, `81，第四次，C题.pdf`, `82-第四次-2022C.pdf`.
- Additional papers: 刘涛, 陈波, and 房子凡 from `02022数模国赛-参赛论文.zip`.
- Candidate support archives exist for all three additional papers.

This real problem, raw data, multiple answer routes, reported results, code, and output tables are more valuable for the next training phase than generic algorithm notes.

## Confirmed evidence problems

- The support ZIPs labelled for 刘涛 and 房子凡 are byte-for-byte identical.
- The shared code matches the 房子凡 route (`chi-square + K-means + decision tree`) but does not support the 刘涛 paper's claimed logistic regression, entropy weighting, hierarchical clustering, and full grey-relation workflow.
- The shared ZIP has no README, requirements file, command order, or environment declaration.
- `2022c1.py` requires SciPy; `2022c2.py` and `2022c3.py` require scikit-learn. They are absent locally, so reproduction stopped at `ModuleNotFoundError: scipy`.
- `2022c2.py` uses `[DataFrame(...)] * 2`; consequently `高钾玻璃分类.xlsx` and `铅钡玻璃分类.xlsx` both contain the same combined 67 rows.
- `2022c2.py` uses unseeded perturbations. `2022c3.py` uses an unseeded train/test split. Reported robustness and accuracy are not reproducible as supplied.
- `2022c4.py` only splits the two glass classes. No supplied script generates `灰色关联分析.xlsx`.
- The 房子凡 paper treats `1 - p` from a chi-square test as the probability of association. This is statistically invalid.
- One training paper reports `AUC = 0.283` while claiming the classifier is reliable.
- Several papers claim Monte Carlo, ablation, robustness, or cross-validation without matching evidence in the body or support files.

## Source-quality decision

- Do not import the materials wholesale as rules or gold answers.
- Keep current official documents as the compliance authority.
- Retain only stable writing principles: reasonable assumptions, problem-specific models, direct numerical answers, verification, clear exposition, and simple effective methods before complex ones.
- Use training papers as multi-answer comparisons and negative cases.
- Audit even award-labelled papers before using them as positive examples.

## Next session

1. Read this file and `TRAINING_PLAN.md` before editing the skill.
2. Resume the interrupted check of `chen-bo-support.rar`, which contains nested `支撑材料/代码.rar` and `支撑材料/图.rar`.
3. Create a small committed benchmark manifest/evidence map that references external source files without copying large or copyrighted materials into Git.
4. Map each 2022C question to requirement, method, data/code, result, validation, conflict, and verification status.
5. Define deterministic rubric checks from verified claims; do not choose one paper as the gold answer.
6. Then freeze a no-skill baseline and compare it with the current skill on the same material.
7. Run `python -m unittest discover -s tests` after project edits.

Useful commands:

```powershell
python src\write-cumcm-paper\scripts\inventory_materials.py C:\Users\32417\Desktop\资料 --format markdown
python -m unittest discover -s tests
git status --short --branch
```
