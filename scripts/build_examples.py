"""Rebuild the example output and the live demo page from the demo data.

Run from the repo root after changing the demo or the report:  python scripts/build_examples.py
"""
import contextlib
import io
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from whynow import cli  # noqa: E402


def main():
    out = ROOT / "examples" / "demo-output"
    with contextlib.redirect_stdout(io.StringIO()):
        cli.main(["demo", "--out", str(out)])
    for extra in ("demo.db", "whynow.toml"):
        (out / extra).unlink(missing_ok=True)
    site = ROOT / "docs" / "demo"
    site.mkdir(parents=True, exist_ok=True)
    shutil.copy(out / "report.html", site / "index.html")
    print(f"Updated {out} and {site / 'index.html'}")


if __name__ == "__main__":
    main()
