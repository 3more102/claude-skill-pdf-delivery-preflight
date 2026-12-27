#!/usr/bin/env python3
"""Offline low-resolution visual-content screen for one trusted local PDF."""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import re
import resource
import shutil
import stat
import subprocess
import sys
import tempfile
import time

MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 40
MAX_SIDE = 1000
RENDER_TIMEOUT = 15
TOTAL_TIMEOUT = 90

class PreflightError(Exception):
    pass

def limits():
    # Linux/WSL resource caps are defense in depth, not a PDF security sandbox.
    for key, cap in ((resource.RLIMIT_FSIZE, 4*1024*1024),
                     (resource.RLIMIT_AS, 1024*1024*1024),
                     (resource.RLIMIT_CPU, RENDER_TIMEOUT)):
        soft, hard = resource.getrlimit(key)
        bound = min(cap, hard) if hard != resource.RLIM_INFINITY else cap
        if soft != resource.RLIM_INFINITY:
            bound = min(bound, soft)
        resource.setrlimit(key, (bound, hard))

def command(argv, deadline, *, stdout=subprocess.DEVNULL):
    env = dict(os.environ, LC_ALL="C")
    timeout = min(RENDER_TIMEOUT, deadline-time.monotonic())
    if timeout <= 0:
        raise PreflightError("total renderer deadline exceeded")
    try:
        with tempfile.TemporaryFile() as warnings:
            result = subprocess.run(argv, stdout=stdout, stderr=warnings,
                                    check=False, timeout=timeout, env=env,
                                    preexec_fn=limits)
            if result.returncode:
                raise PreflightError("renderer failed (exit %d)" % result.returncode)
            if warnings.tell():
                raise PreflightError("renderer emitted diagnostics; review separately")
    except (OSError, subprocess.SubprocessError) as exc:
        raise PreflightError("renderer could not start or exceeded timeout") from exc


def page_count(pdf, scratch, deadline):
    metadata = scratch / "metadata"
    with metadata.open("wb") as stream:
        command(["pdfinfo", str(pdf)], deadline, stdout=stream)
    if metadata.stat().st_size > 1024 * 1024:
        raise PreflightError("unexpected metadata size")
    contents = metadata.read_bytes()
    matches = re.findall(rb"^Pages:[ \t]*(\d+)[ \t]*\r?$", contents, re.M)
    if len(matches) != 1 or len(matches[0]) > 6:
        raise PreflightError("ambiguous or missing page count")
    n = int(matches[0])
    if not 1 <= n <= MAX_PAGES:
        raise PreflightError("page count outside supported 1-40")
    return n

def read_ppm(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 3 * MAX_SIDE**2 + 4096:
        raise PreflightError("missing or oversized PPM render")
    raw = path.read_bytes()
    # Poppler emits P6; comments are permitted in the header, not pixel bytes.
    header = re.match(rb"P6\s+(?:(?:\#[^\n]*\n)\s*)*(\d+)\s+(\d+)\s+(255)(?:\r\n|[ \t\n\r])", raw)
    if not header:
        raise PreflightError("invalid P6 render header")
    w, h = map(int, header.groups()[:2])
    pixels = raw[header.end():]
    if not 1 <= w <= MAX_SIDE or not 1 <= h <= MAX_SIDE or len(pixels) != 3*w*h:
        raise PreflightError("unexpected render dimensions or byte count")
    return w, h, pixels

def classify(w, h, rgb):
    count = w*h
    changed = sum(1 for i in range(0, len(rgb), 3)
                  if min(rgb[i:i+3]) < 255)
    strong = sum(1 for i in range(0, len(rgb), 3)
                 if min(rgb[i:i+3]) <= 225)
    # Exact-white thumbnail is flagged, not asserted to be semantically empty.
    if changed == 0:
        label = "BLANK_RENDER"
    elif changed/count < 0.0005 or strong/count < 0.0002 or strong/changed < 0.02:
        label = "REVIEW_SPARSE_OR_FAINT"
    else:
        label = "VISIBLE"
    return {"width":w, "height":h, "nonwhite_pixels":changed,
            "strong_pixels":strong, "nonwhite_fraction":round(changed/count, 8),
            "strong_fraction":round(strong/count, 8), "status":label}

def run(src, dst, expected):
    if not shutil.which("pdfinfo") or not shutil.which("pdftoppm"):
        raise PreflightError("Poppler pdfinfo and pdftoppm must both be on PATH")
    src = src.expanduser().absolute()
    try:
        st = src.lstat()
    except OSError as exc:
        raise PreflightError("input not accessible") from exc
    if not stat.S_ISREG(st.st_mode) or not 0 < st.st_size <= MAX_BYTES:
        raise PreflightError("input must be a regular nonempty PDF <=25 MiB (no symlink)")
    if src.suffix.lower() != ".pdf":
        raise PreflightError("selected input must have .pdf suffix")
    if not 1 <= expected <= MAX_PAGES:
        raise PreflightError("expected count must be in 1-40")
    dst = dst.expanduser().absolute()
    if not dst.parent.is_dir() or dst.exists() or dst.is_symlink():
        raise PreflightError("choose a nonexistent output directory with existing parent")
    with tempfile.TemporaryDirectory(prefix="pdf-preflight-") as td:
        scratch = pathlib.Path(td)
        # Snapshot selected file to avoid relying on a moving input during rendering.
        pdf = scratch/"input.pdf"
        fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as f, pdf.open("wb") as g:
            opened = os.fstat(f.fileno())
            if not stat.S_ISREG(opened.st_mode) or not 0 < opened.st_size <= MAX_BYTES:
                raise PreflightError("input changed or is not a supported file")
            data = f.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES or not data.startswith(b"%PDF-"):
                raise PreflightError("invalid PDF header or changed file size")
            g.write(data)
        deadline = time.monotonic()+TOTAL_TIMEOUT
        actual = page_count(pdf, scratch, deadline)
        report = {"expected_pages":expected, "actual_pages":actual, "pages":[]}
        if actual != expected:
            report["status"] = "COUNT_MISMATCH"
        else:
            for number in range(1, actual+1):
                prefix = scratch / f"page-{number:03d}"
                command(["pdftoppm", "-f", str(number), "-l", str(number),
                          "-singlefile", "-scale-to", str(MAX_SIDE), str(pdf), str(prefix)],
                        deadline)
                thumb = prefix.with_suffix(".ppm")
                row = classify(*read_ppm(thumb))
                report["pages"].append(dict(page=number, file=thumb.name, **row))
            labels = {row["status"] for row in report["pages"]}
            report["status"] = ("BLANK_RENDER" if "BLANK_RENDER" in labels else
                "REVIEW_SPARSE_OR_FAINT" if "REVIEW_SPARSE_OR_FAINT" in labels else "VISIBLE")
        # Do not reuse or overwrite an output directory.
        dst.mkdir(mode=0o700)
        for row in report["pages"]:
            shutil.copyfile(scratch/row["file"], dst/row["file"])
        (dst/"report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=pathlib.Path, required=True)
    parser.add_argument("--expected-pages", type=int, required=True)
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    try:
        report = run(args.pdf, args.output, args.expected_pages)
    except (PreflightError, OSError, ValueError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report))
    return {"VISIBLE":0,"REVIEW_SPARSE_OR_FAINT":1,"BLANK_RENDER":1,"COUNT_MISMATCH":2}[report["status"]]

if __name__ == "__main__":
    sys.exit(main())
