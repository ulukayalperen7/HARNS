"""Capture and verify the five retained reports in the native Mac window."""

import argparse
import hashlib
import json
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from typing import Any
from uuid import UUID

from AppKit import NSBitmapImageFileTypePNG, NSBitmapImageRep
from forms import KINDS, launch
from PyObjCTools.AppHelper import callAfter
from webview.platforms.cocoa import BrowserView


def snapshot(window: Any, target: Path) -> None:
    ready = Event()
    errors = []

    def save(image: Any, error: Any) -> None:
        try:
            if error or image is None:
                raise RuntimeError(str(error))
            pixels = NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
            target.write_bytes(
                bytes(pixels.representationUsingType_properties_(NSBitmapImageFileTypePNG, {}))
            )
        except Exception as exc:
            errors.append(exc)
        finally:
            ready.set()

    def capture() -> None:
        BrowserView.instances[window.uid].webview.takeSnapshotWithConfiguration_completionHandler_(
            None, save
        )

    callAfter(capture)
    if not ready.wait(30):
        raise TimeoutError("Native window capture timed out")
    if errors:
        raise errors[0]


def demonstrate(rehearsal: Path, output: Path) -> None:
    receipts = json.loads((rehearsal / "forms.json").read_bytes())
    if sorted(r["kind"] for r in receipts) != sorted(KINDS):
        raise ValueError("A verified five-form rehearsal is required")
    output.mkdir(parents=True, exist_ok=False)

    def drive(window: Any) -> None:
        def wait(script: str) -> Any:
            end = monotonic() + 300
            while monotonic() < end:
                value = window.evaluate_js(script)
                if value:
                    return value
                sleep(0.4)
            raise TimeoutError(script[:120])

        wait("""(()=>{const b=[...document.querySelectorAll("button")].find(
            x=>x.textContent.trim()==="History" && x.offsetWidth && !x.disabled);
            if(b){b.click(); return true}})()""")
        for receipt in receipts:
            identity = UUID(receipt["operation_id"])
            wait(f"""(()=>{{const marker=document.querySelector('tr [title="{identity}"]');
                const row=marker?.closest("tr");
                const b=[...(row?.querySelectorAll("button") || [])].find(
                x=>x.textContent.trim()==="Open report" && !x.disabled);
                if(b){{b.click(); return true}}}})()""")
            end = monotonic() + 300
            while monotonic() < end:
                html = window.evaluate_js("""document.querySelector(
                    'iframe[title="Verified retained research report"]')?.getAttribute("srcdoc")""")
                if html and (
                    hashlib.sha256(html.encode()).hexdigest() == receipt["rendered_report_sha256"]
                ):
                    break
                sleep(0.5)
            else:
                raise ValueError(f"Displayed report differs for {identity}")
            window.run_js("""document.querySelector(
                'iframe[title="Verified retained research report"]')
                .scrollIntoView({block:"start",behavior:"instant"})""")
            sleep(0.7)
            name = receipt["kind"]
            snapshot(window, output / f"{name}.png")
            (output / f"{name}.html").write_bytes(html.encode())
            print(f"Captured {name} from {identity}", flush=True)
        (output / "receipts.json").write_text(json.dumps(receipts, indent=2) + "\n")

    launch(rehearsal / "restored", drive)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rehearsal", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    demonstrate(args.rehearsal.resolve(), args.output.resolve())
