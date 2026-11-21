# /// script
# requires-python = ">=3.12"
# dependencies = ["Markdown==3.8.2"]
# ///
"""Build the offline classroom handout, slides and narrated demonstration on macOS."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

import markdown

ROOT = Path(__file__).resolve().parents[2]
COURSE = ROOT / "wiki/project/course"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
STYLE = """
*{box-sizing:border-box}body{margin:0;color:#172d31;font:11pt/1.42 Arial,sans-serif}
h1,h2,h3{line-height:1.13;break-after:avoid}h1{font-size:27pt}h2{font-size:17pt}
a{color:#176560}code{font-size:.87em;overflow-wrap:anywhere}table{border-collapse:collapse;
font-size:9pt;width:100%}th,td{padding:5px 7px;text-align:left;border-bottom:1px solid #cad7d4}
thead{display:table-header-group}tr{break-inside:avoid}pre{white-space:pre-wrap}p{orphans:3;widows:3}
"""
SLIDE_STYLE = """
@page{size:320mm 180mm;margin:0}.slide{width:320mm;height:180mm;padding:13mm 15mm;
break-after:page;background:#f7f7f2;display:flex;flex-direction:column}
.slide:last-child{break-after:auto}.slide header,.slide footer{font:13pt Arial;color:#486663}
.slide header{border-bottom:2px solid #76a8a0;padding-bottom:4mm}.slide h1{font-size:31pt;
margin:6mm 0}.slide main{display:flex;align-items:center;gap:8mm;flex:1;min-height:0}
.slide p{font-size:24pt;line-height:1.28;max-width:245mm}.slide img{width:167mm;
max-height:105mm;object-fit:contain}.slide img+p{font-size:16pt}.slide footer{margin-top:4mm}
"""


def run(*args: str | Path, **kwargs: object) -> None:
    subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def html_page(title: str, body: str, style: str = "") -> str:
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>'
        + escape(title)
        + "</title><style>"
        + STYLE
        + style
        + "</style><body>"
        + body
        + "</body></html>"
    )


def print_pdf(html: Path, pdf: Path, profile: Path) -> None:
    run(
        CHROME,
        "--headless",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--user-data-dir={profile}",
        f"--print-to-pdf={pdf}",
        html.as_uri(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    if not pdf.is_file():
        raise RuntimeError(f"Missing PDF: {pdf.name}")


def chapters() -> list[tuple[str, str, str]]:
    parts = (COURSE / "classroom-notes.md").read_text().split("\n## ")[1:]
    result = []
    for part in parts:
        title, text = part.strip().split("\n", 1)
        picture = re.search(r"!\[([^\]]+)\]\((native/[a-z-]+\.png)\)", text)
        image = ""
        if picture:
            image = f'<img alt="{escape(picture[1])}" src="{picture[2]}">'
            text = text.replace(picture[0], "")
        result.append((title, text.strip(), image))
    return result


def render_report(paths: list[Path], revision: str, output: Path, temp: Path) -> None:
    sections = []
    for path in paths:
        content = markdown.markdown(path.read_text(), extensions=["tables", "fenced_code"])

        def url(match: re.Match, source: Path = path) -> str:
            href = match[1]
            if href.startswith(("https:", "http:", "#")):
                return match[0]
            name, _, fragment = href.partition("#")
            destination = (source.parent / name).resolve().relative_to(ROOT).as_posix()
            return (
                f'href="https://github.com/ulukayalperen7/HARNS/blob/{revision}/{quote(destination)}'
                + (f"#{fragment}" if fragment else "")
                + '"'
            )

        sections.append("<article>" + re.sub(r'href="([^"]+)"', url, content) + "</article>")
    contents = html_page(
        "HARNS technical report",
        "".join(sections),
        "@page{size:A4;margin:18mm}article+article{break-before:page}",
    )
    file = temp / "report.html"
    file.write_text(contents)
    print_pdf(file, output / "technical-report.pdf", temp / "chrome")


def render_demonstration(output: Path, temp: Path) -> None:
    slides = chapters()
    pages = []
    for idx, (title, text, image) in enumerate(slides, 1):
        pages.append(
            f'<section class="slide"><header>CSE-481 · Engineering Economics</header>'
            f"<h1>{escape(title)}</h1><main>{image}<p>{escape(text)}</p></main>"
            f"<footer>HARNS · {idx} / {len(slides)}</footer></section>"
        )
    html = output / "slides.html"
    html.write_text(html_page("HARNS classroom demonstration", "".join(pages), SLIDE_STYLE))
    pdf = output / "slides.pdf"
    print_pdf(html, pdf, temp / "chrome")
    run("pdftoppm", "-scale-to-x", "1280", "-scale-to-y", "720", "-png", pdf, temp / "slide")
    images = sorted(temp.glob("slide-*.png"), key=lambda p: int(p.stem.split("-")[-1]))
    if len(images) != len(slides):
        raise ValueError("A slide overflowed its page")
    segments = []
    for idx, ((title, text, _), image) in enumerate(zip(slides, images, strict=True)):
        audio = temp / f"{idx}.aiff"
        segment = temp / f"{idx}.mp4"
        run("say", "-v", "Samantha", "-r", "155", "-o", audio, f"{title} {text}")
        run(
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-framerate",
            "12",
            "-i",
            image,
            "-i",
            audio,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-tune",
            "stillimage",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-ar",
            "44100",
            "-af",
            "apad=pad_dur=0.5",
            "-shortest",
            segment,
        )
        segments.append(f"file '{segment.name}'")
    sequence = temp / "segments.txt"
    sequence.write_text("\n".join(segments))
    run(
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "1",
        "-i",
        sequence,
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        output / "demonstration.mp4",
    )


def build(
    native: Path, reports: Path, output: Path, supplements: list[Path], evidence: list[Path]
) -> None:
    receipts = json.loads((native / "receipts.json").read_text())
    for receipt in receipts:
        report = native / (receipt["kind"] + ".html")
        if hashlib.sha256(report.read_bytes()).hexdigest() != receipt["rendered_report_sha256"]:
            raise ValueError("Source report changed after the classroom capture")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(native, output / "native")
    shutil.copytree(reports, output / "scenario-packages")
    run(
        "git",
        "-C",
        ROOT,
        "archive",
        "--format=zip",
        "--prefix=HARNS/",
        "-o",
        output / "source.zip",
        revision,
    )
    docs = [
        COURSE / "delivery-report.md",
        COURSE / "macro-context-report.md",
        ROOT / "wiki/domains/research/evaluation/sector-filings.md",
        COURSE / "brief-review.md",
        *supplements,
    ]
    with TemporaryDirectory() as scratch:
        temp = Path(scratch)
        render_report(docs, revision, output, temp)
        render_demonstration(output, temp)
    links = [
        ("demonstration.mp4", "Play the narrated demonstration"),
        ("slides.pdf", "Presentation slides"),
        ("technical-report.pdf", "Technical report"),
        ("source.zip", "Python, UI, tests and wiki"),
        ("scenario-packages/descriptive/README.md", "Descriptive scenario package"),
        ("scenario-packages/strict/README.md", "Strict historical admission"),
    ]
    if evidence:
        directory = output / "evidence"
        directory.mkdir()
        for source in evidence:
            target = directory / source.name
            if target.exists():
                raise ValueError(f"Duplicate evidence file name: {source.name}")
            shutil.copyfile(source, target)
            links.append(("evidence/" + quote(source.name), escape(source.stem.replace("_", " "))))
    links.extend((f"native/{r['kind']}.html", f"Open the {r['kind']} report") for r in receipts)
    body = (
        "<h1>HARNS course submission</h1><p>CSE-481 · Engineering Economics</p><ul>"
        + "".join(f'<li><a href="{file}">{title}</a></li>' for file, title in links)
        + f"</ul><p>Source revision <code>{revision}</code></p>"
    )
    (output / "index.html").write_text(
        html_page("HARNS course submission", body, "body{margin:3em}li{margin:1em 0}")
    )
    files = sorted(p for p in output.rglob("*") if p.is_file())
    checks = [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(output)}" for p in files
    ]
    (output / "SHA256SUMS").write_text("\n".join(checks) + "\n")
    with zipfile.ZipFile(output.with_suffix(".zip"), "x", zipfile.ZIP_DEFLATED) as archive:
        for p in [*files, output / "SHA256SUMS"]:
            archive.write(p, p.relative_to(output.parent))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("native", type=Path)
    parser.add_argument("reports", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--supplement", type=Path, action="append", default=[])
    parser.add_argument("--evidence", type=Path, action="append", default=[])
    args = parser.parse_args()
    build(
        args.native.resolve(),
        args.reports.resolve(),
        args.output.resolve(),
        args.supplement,
        args.evidence,
    )
