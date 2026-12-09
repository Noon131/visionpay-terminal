/* VisionPay Terminal, GitHub Pages demo backend.
 *
 * There is no server on GitHub Pages, so this file answers the app's /api requests inside the browser:
 *   - Tesseract.js reads the text in the image (Bangla + English),
 *   - Pyodide runs the project's own Python code (app/services, app/imaging, app/ocr) on the result.
 * Nothing leaves the browser. Load this before app.js.
 */
"use strict";

(() => {
  const PY_FILES = [
    "bridge.py", "app/__init__.py", "app/db.py", "app/imaging.py", "app/ocr.py",
    "app/services/__init__.py", "app/services/bangla.py", "app/services/currency.py",
    "app/services/extractors.py",
  ];
  const realFetch = window.fetch.bind(window);
  const status = document.getElementById("demo-status");

  function setStatus(text, state) {
    if (!status) return;
    status.querySelector("span").textContent = text;
    status.dataset.state = state;
  }

  async function startPython() {
    const py = await loadPyodide();
    await py.loadPackage(["numpy", "pillow"]);
    for (const f of PY_FILES) {
      const src = await (await realFetch("py/" + f)).text();
      const dir = "/home/pyodide/" + f.split("/").slice(0, -1).join("/");
      py.FS.mkdirTree(dir);
      py.FS.writeFile("/home/pyodide/" + f, src);
    }
    py.runPython("import sys; sys.path.insert(0, '/home/pyodide')");
    return py.pyimport("bridge");
  }

  async function startOcr() {
    return Tesseract.createWorker(["eng", "ben"]);
  }

  const ready = { py: startPython(), ocr: startOcr() };
  setStatus("AI মডেল লোড হচ্ছে… (প্রথমবার ২০-৪০ সেকেন্ড লাগতে পারে)", "loading");
  Promise.all([ready.py, ready.ocr])
    .then(() => setStatus("প্রস্তুত · সব কাজ আপনার browser এর ভেতরেই হচ্ছে", "ready"))
    .catch(err => { console.error(err); setStatus("মডেল লোড হয়নি। পেজটি আবার লোড করুন।", "error"); });

  async function readWords(blob) {
    const worker = await ready.ocr;
    const { data } = await worker.recognize(blob);
    return (data.words || []).map(w => ({
      text: w.text, conf: w.confidence,
      box: [w.bbox.x0, w.bbox.y0, w.bbox.x1 - w.bbox.x0, w.bbox.y1 - w.bbox.y0],
    }));
  }

  window.fetch = async (input, opts = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, location.href);
    if (url.origin !== location.origin || !url.pathname.startsWith("/api/")) return realFetch(input, opts);

    const bridge = await ready.py;
    const method = (opts.method || "GET").toUpperCase();
    let sessionId = null, image = null, words = "[]";
    if (opts.body instanceof FormData) {
      sessionId = opts.body.get("session_id");
      const file = opts.body.get("file");
      if (file) {
        image = new Uint8Array(await file.arrayBuffer());
        words = JSON.stringify(await readWords(file));
      }
    }
    const query = JSON.stringify(Object.fromEntries(url.searchParams));
    const [code, body] = JSON.parse(await bridge.handle(method, url.pathname, query, sessionId, image, words));
    return new Response(JSON.stringify(body), { status: code, headers: { "Content-Type": "application/json" } });
  };

  /* sample images, for trying the demo without a camera */
  const SAMPLES = { cash: "note-500.jpg", verify: "note-100.jpg", mobile: "mobile.jpg", document: "receipt.jpg" };
  window.vpDemoSample = async which => {
    const mode = document.querySelector("#modes button.active")?.dataset.mode || "cash";
    const name = which || SAMPLES[mode];
    const blob = await (await realFetch("samples/" + name)).blob();
    const file = new File([blob], name, { type: "image/jpeg" });
    const input = document.getElementById("upload");
    const dt = new DataTransfer(); dt.items.add(file); input.files = dt.files;
    input.dispatchEvent(new Event("change"));
  };
})();
