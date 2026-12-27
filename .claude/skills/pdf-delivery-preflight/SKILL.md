---
name: pdf-delivery-preflight
description: Screen a specifically selected local PDF for incorrect page count, unrenderable output, blank rendered pages, and sparse or faint content before delivery. Use for report and document export checks, including plots and scanned pages; not a semantic PDF validator.
disable-model-invocation: true
argument-hint: "PDF path, expected page count, new output directory"
---

# PDF delivery preflight

Use only with a trusted local PDF explicitly selected by the user. Ask for the expected page count if unknown. Confirm the destination is a fresh output directory; never overwrite existing files. Do not scan unrelated folders, submit the PDF elsewhere, or inspect arbitrary PDFs found in the project.

On Linux or WSL with Python 3 and Poppler installed, run the bundled script (relative to this skill directory) using the selected paths, separately quoted:

```sh
python3 .claude/skills/pdf-delivery-preflight/scripts/preflight.py --pdf "report.pdf" --expected-pages 5 --output "report-preflight"
```

If installed as a personal skill, use the script under `~/.claude/skills/pdf-delivery-preflight/scripts/` instead. Never interpolate raw user arguments into executable shell code. Do not install dependencies without authorization.

Read `report.json` and inspect each rendered PPM thumbnail visually using a local image viewer. Interpret status:
- VISIBLE: visible pixels found; still inspect figures, labels, clipping and layout.
- BLANK_RENDER: all-white thumbnail under this renderer; check whether intentional blank page, missing content or a rendering issue.
- REVIEW_SPARSE_OR_FAINT: sparse or faint pixels; inspect at suitable zoom; do not certify content.
- COUNT_MISMATCH or exit 2: stop delivery; report mismatch, missing tools, renderer failure, or other error. Do not treat an absent report as success.

Exit 0 is only a visual-content screen, not proof of correctness. Exit 1 is a review flag. Exit 2 is a failure or invalid input. Explain found issues by page number; preserve original PDF. Rerun after corrections with a new output directory. Do not publish thumbnails or PDF unless explicitly authorized. The low-resolution render does not emulate every recipient viewer, certify text/OCR/forms, validate semantic completeness, or guarantee print fidelity. Rendering untrusted PDFs is risky even with resource caps; use a separately isolated environment where necessary.
