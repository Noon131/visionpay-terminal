"""Build the GitHub Pages demo into docs/.

The demo is the real web UI (app/static) plus web/demo/demo-backend.js, which answers the /api calls in the
browser: Tesseract.js does the OCR and Pyodide runs this repository's Python code.

    python scripts/build_pages.py
"""
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS, STATIC, DEMO = ROOT / "docs", ROOT / "app" / "static", ROOT / "web" / "demo"
PY = ["__init__.py", "db.py", "imaging.py", "ocr.py",
      "services/__init__.py", "services/bangla.py", "services/currency.py", "services/extractors.py"]

PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js"
TESSERACT = "https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js"

DEMO_BAR = """
<div class="demo-bar">
  <b>Live demo</b>
  <span id="demo-status" data-state="loading"><span>Loading…</span></span>
  <div class="samples">
    <span class="muted">ক্যামেরা নেই? নমুনা ছবি:</span>
    <button onclick="vpDemoSample('note-500.jpg')">৳৫০০ নোট</button>
    <button onclick="vpDemoSample('note-100.jpg')">৳১০০ নোট</button>
    <button onclick="vpDemoSample('mobile.jpg')">মোবাইল নম্বর</button>
    <button onclick="vpDemoSample('receipt.jpg')">bKash রসিদ</button>
  </div>
</div>
"""


def main():
    if DOCS.exists():
        shutil.rmtree(DOCS)
    (DOCS / "py" / "app" / "services").mkdir(parents=True)
    for f in ("style.css", "app.js"):
        shutil.copy(STATIC / f, DOCS / f)
    for f in ("demo-backend.js", "demo.css"):
        shutil.copy(DEMO / f, DOCS / f)
    shutil.copytree(DEMO / "samples", DOCS / "samples")
    shutil.copy(DEMO / "bridge.py", DOCS / "py" / "bridge.py")
    for f in PY:
        shutil.copy(ROOT / "app" / f, DOCS / "py" / "app" / f)

    # a content hash on each local file, so browsers never mix an old script with a new one
    def v(name):
        return name + "?v=" + hashlib.sha1((DOCS / name).read_bytes()).hexdigest()[:8]

    html = (STATIC / "index.html").read_text(encoding="utf-8")
    html = html.replace('href="/static/style.css">', f'href="{v("style.css")}">\n  <link rel="stylesheet" href="{v("demo.css")}">')
    html = html.replace("</nav>", "</nav>\n" + DEMO_BAR, 1)
    html = html.replace('<script src="/static/app.js"></script>',
                        f'<script src="{PYODIDE}"></script>\n<script src="{TESSERACT}"></script>\n'
                        f'<script src="{v("demo-backend.js")}"></script>\n<script src="{v("app.js")}"></script>')
    assert "demo-backend.js" in html and "demo.css" in html, "index.html layout changed; update build_pages.py"
    (DOCS / "index.html").write_text(html, encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")
    print("Built", DOCS)


if __name__ == "__main__":
    main()
