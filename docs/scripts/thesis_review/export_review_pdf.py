"""Export an edited thesis DOCX without rebuilding it."""
import argparse
from collections import Counter
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

import pymupdf


def words(page):
    text = page.get_text().casefold().replace("’", "'")
    return Counter(re.findall(r"\w+(?:['-]\w+)*", text))


def export(source, output, prior_formal, soffice):
    if source.suffix.lower() != ".docx" or not source.is_file():
        raise ValueError("Source must be an existing DOCX.")
    if output.suffix.lower() != ".pdf" or not output.parent.is_dir():
        raise ValueError("Output must be a PDF in an existing directory.")
    with TemporaryDirectory(prefix=".thesis-export-", dir=output.parent) as tmp:
        work = Path(tmp)
        rendered_dir = work / 'rendered'
        rendered_dir.mkdir()
        result = subprocess.run(
            [soffice, f"-env:UserInstallation={(work / 'profile').as_uri()}",
             "--headless", "--convert-to", "pdf:writer_pdf_Export",
             "--outdir", str(rendered_dir), str(source)],
            capture_output=True, text=True, timeout=180, check=True,
        )
        rendered = rendered_dir / source.with_suffix(".pdf").name
        if not rendered.is_file():
            raise ValueError(f"LibreOffice did not export a PDF: {result.stderr.strip()}")
        if prior_formal is None:
            with pymupdf.open(rendered) as pdf:
                if not len(pdf):
                    raise ValueError("LibreOffice exported an empty PDF.")
            os.replace(rendered, output)
            return
        candidate = work / "review.pdf"
        with pymupdf.open(rendered) as raw, pymupdf.open(prior_formal) as approved:
            if len(approved) < 5 or len(raw) < 6:
                raise ValueError("Expected five formal pages followed by the thesis body.")
            for i in range(5):
                if words(raw[i]) != words(approved[i]):
                    raise ValueError(f"Formal page {i + 1} text changed. Review it instead of copying the approved page.")
            with pymupdf.open() as final:
                final.insert_pdf(approved, from_page=0, to_page=4)
                final.insert_pdf(raw, from_page=5)
                final.set_metadata(raw.metadata)
                if raw.get_toc():
                    final.set_toc(raw.get_toc())
                # Physical page 3 is the first Roman-numbered sheet.
                labels = [
                    {"startpage": 0, "prefix": "Cover-"},
                    {"startpage": 2, "style": "r", "firstpagenum": 1},
                ]
                for i in range(5, len(raw)):
                    lines = [x.strip() for x in raw[i].get_text().splitlines() if x.strip()]
                    if "CHAPTER 1" in lines and "INTRODUCTION" in lines:
                        labels.append({"startpage": i, "style": "D", "firstpagenum": 1})
                        break
                final.set_page_labels(labels)
                final.save(candidate, garbage=4, deflate=True)
        os.replace(candidate, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--preserve-formal-from", type=Path,
                        help="Use pages 1–5 from this approved PDF (only for body edits).")
    parser.add_argument("--soffice", default=shutil.which("soffice") or shutil.which("libreoffice"),
                        help="Path to LibreOffice, if not on PATH.")
    run = parser.parse_args()
    if not run.soffice:
        parser.error("LibreOffice was not found. Supply --soffice.")
    try:
        export(run.source.resolve(), run.output.resolve(), run.preserve_formal_from, run.soffice)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Export failed: {exc}\n")


if __name__ == "__main__":
    main()
