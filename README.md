# PDF Delivery Preflight — Claude Code skill

A lightweight, offline visual-content check for a selected trusted PDF. It renders rather than relying on text extraction: text-free vector plots and raster scans can be visibly populated, and completely white renderings are flagged. Sparse or faint content prompts review rather than being declared blank.

## Install and use

Requires Linux or Windows Subsystem for Linux (WSL), Python 3.9+ and Poppler tools `pdfinfo` and `pdftoppm`. No Python packages or network calls. If needed, on Debian/Ubuntu install Poppler using your normal package manager (e.g. `sudo apt install poppler-utils`). Native Windows is not supported due to POSIX resource limits. Use Linux paths inside WSL (Windows files accessible via `/mnt/c/...`).

The repository already contains the project skill at `.claude/skills/pdf-delivery-preflight/SKILL.md`. Open Claude Code from the repository root or copy this folder to another project's `.claude/skills/` directory. To install personally instead, copy the skill folder to `~/.claude/skills/`:

```bash
mkdir -p ~/.claude/skills
cp -R .claude/skills/pdf-delivery-preflight ~/.claude/skills/
```

In Claude Code (explicit invocation): `/pdf-delivery-preflight`, then supply the PDF path, required page count, and new output-directory path. Review every thumbnail locally. See [official Claude Code skill documentation](https://code.claude.com/docs/en/skills) for discovery and invocation.

Standalone demonstration from the repository:

```bash
python3 .claude/skills/pdf-delivery-preflight/scripts/preflight.py \
  --pdf examples/demo.pdf --expected-pages 5 --output demo-preflight
```

The supplied original synthetic fixture contains vector lines without text, a raster-only image, a blank page, a faint rectangle, and a sparse dot. Expect exit 1 and statuses VISIBLE, VISIBLE, BLANK_RENDER, REVIEW_SPARSE_OR_FAINT, REVIEW_SPARSE_OR_FAINT. A new directory contains `report.json` and page-numbered PPM thumbnails (open with a local image viewer). Exit 0 indicates all pages render visible pixel content, exit 1 indicates a review flag, exit 2 indicates mismatch or failure. A count mismatch writes a JSON report without thumbnails; a render failure does not create a successful report. The source PDF is not modified.

## Tests

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

The fixture can be recreated with `python3 examples/make_demo.py examples/demo.pdf`. Tests invoke the actual CLI and renderer. The repository does not demonstrate an authenticated Claude Code runtime invocation.

## Method and limits

At 1000 pixels maximum side, the renderer produces RGB PPM thumbnails. All-white RGB pixels flag BLANK_RENDER. Sparse/faint means changed pixel fraction below 0.0005, stronger-than-225 pixel fraction below 0.0002, or stronger pixels below 2% of changed pixels. Pixel screening is intentionally heuristic; nonwhite backgrounds, defects, intentional blank pages and tiny or pale content can require human review. It is not semantic validation, OCR, form validation, a high-resolution inspection, printer proof, or a guarantee of recipient viewer behavior. Full-page visual inspection remains necessary.

The input is restricted to one regular non-symlink PDF of 25 MiB or less and 1–40 pages. An exclusive new output directory preserves existing work. Render subprocesses have 15-second per-call and 90-second total rendering deadlines, 1 GiB address-space and 4 MiB per-file limits, and a CPU resource limit. The output may contain private page images, so keep it local and do not commit real PDFs or thumbnails. Only use trusted input: Poppler is not made a security sandbox by resource limits, and temporary files, renderer parsing, and fonts may still expose local attack surfaces. No URLs, uploads, or network resources are fetched by the script itself.

Source documents, fixtures, code, and tests are original; external software and its respective licensing remain separate.
