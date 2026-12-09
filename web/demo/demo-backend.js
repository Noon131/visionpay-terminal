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

  /* Tesseract returns single words (and sometimes single characters of a large numeral, "5" "0" "0").
   * EasyOCR, which the server version uses, returns phrases. Merge words that sit close together on the
   * same line so the Python code receives the same kind of tokens. */
  function mergeWords(words) {
    const out = [];
    for (const w of words) {
      const text = (w.text || "").trim();
      if (!text) continue;
      const cur = { text, conf: w.confidence, x0: w.bbox.x0, y0: w.bbox.y0, x1: w.bbox.x1, y1: w.bbox.y1 };
      const prev = out[out.length - 1];
      if (prev) {
        const h = Math.max(prev.y1 - prev.y0, cur.y1 - cur.y0);
        const sameLine = Math.abs((prev.y0 + prev.y1) / 2 - (cur.y0 + cur.y1) / 2) < h / 2;
        const gap = cur.x0 - prev.x1;
        if (sameLine && gap >= -h / 4 && gap < h * 0.6) {
          const digits = /\d$/.test(prev.text) && /^\d/.test(cur.text);
          prev.text += (digits ? "" : " ") + cur.text;
          prev.conf = Math.min(prev.conf, cur.conf);
          prev.x1 = Math.max(prev.x1, cur.x1); prev.y0 = Math.min(prev.y0, cur.y0); prev.y1 = Math.max(prev.y1, cur.y1);
          continue;
        }
      }
      out.push(cur);
    }
    return out.map(t => ({ text: t.text, conf: t.conf, box: [t.x0, t.y0, t.x1 - t.x0, t.y1 - t.y0] }));
  }

  async function readWords(blob) {
    const worker = await ready.ocr;
    const { data } = await worker.recognize(blob);
    return mergeWords(data.words || []);
  }

  window.vpReadWords = readWords;   // handy for debugging in the console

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
