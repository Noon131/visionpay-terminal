/* VisionPay Terminal front end: camera capture, API calls and Bangla voice. */
"use strict";

const $ = id => document.getElementById(id);
const BN = "০১২৩৪৫৬৭৮৯";
const bn = v => String(v).replace(/\d/g, d => BN[d]);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const MODES = {
  cash:     { url: "/api/cash/scan",     hint: "নোটটি ফ্রেমের ভেতরে ধরুন",            doc: false },
  verify:   { url: "/api/cash/verify",   hint: "নোটের সামনের দিক পরিষ্কারভাবে ধরুন",  doc: false },
  mobile:   { url: "/api/scan/mobile",   hint: "মোবাইল নম্বরটি ফ্রেমে আনুন",          doc: true },
  document: { url: "/api/scan/document", hint: "NID, পাসপোর্ট বা রসিদ ফ্রেমে রাখুন",  doc: true },
};
let mode = "cash";
let sessionId = localStorage.getItem("vp-session");

/* ---------------- voice output ---------------- */
let bnVoice = null;
function pickVoice() {
  const voices = speechSynthesis.getVoices();
  bnVoice = voices.find(v => v.lang.toLowerCase().startsWith("bn")) || null;
}
if ("speechSynthesis" in window) { pickVoice(); speechSynthesis.onvoiceschanged = pickVoice; }

function speak(text) {
  if (!$("speak").checked || !("speechSynthesis" in window) || !text) return;
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "bn-BD"; u.rate = 0.95;
  if (bnVoice) u.voice = bnVoice;
  speechSynthesis.speak(u);
}

/* ---------------- voice commands ---------------- */
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
const COMMANDS = [
  [/স্ক্যান|ছবি|তোলো|নাও|scan/i, () => capture()],
  [/জাল|নকল|আসল|যাচাই|fake/i, () => setMode("verify")],
  [/মোবাইল|নম্বর|নাম্বার|phone|number/i, () => setMode("mobile")],
  [/ডকুমেন্ট|এনআইডি|পাসপোর্ট|রসিদ|document|nid|passport/i, () => setMode("document")],
  [/মোট|কত|total/i, () => announceTotal()],
  [/নতুন|রিসেট|reset/i, () => resetSession()],
  [/বাদ|undo/i, () => undo()],
  [/গণনা|টাকা|cash|count/i, () => setMode("cash")],
];
if (Recognition) {
  const rec = new Recognition();
  rec.lang = "bn-BD"; rec.interimResults = false;
  rec.onresult = e => {
    const said = e.results[0][0].transcript;
    const hit = COMMANDS.find(([re]) => re.test(said));
    hit ? hit[1]() : speak("দুঃখিত, বুঝতে পারিনি।");
  };
  rec.onend = () => $("voice-cmd").classList.remove("listening");
  $("voice-cmd").onclick = () => { $("voice-cmd").classList.add("listening"); rec.start(); };
} else {
  $("voice-cmd").title = "Voice commands need Chrome or Edge";
  $("voice-cmd").onclick = () => alert("Voice commands need Chrome or Edge.");
}

/* ---------------- camera ---------------- */
async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 800 } }, audio: false });
    $("video").srcObject = stream;
  } catch {
    $("hint").textContent = "ক্যামেরা পাওয়া যায়নি, ছবি আপলোড করুন";
  }
}

function grabFrame() {
  const v = $("video");
  if (!v.videoWidth) return Promise.resolve(null);
  const c = $("canvas");
  c.width = v.videoWidth; c.height = v.videoHeight;
  c.getContext("2d").drawImage(v, 0, 0);
  return new Promise(r => c.toBlob(r, "image/jpeg", 0.92));
}

/* ---------------- API ---------------- */
async function send(blob) {
  const form = new FormData();
  form.append("file", blob, "capture.jpg");
  let url = MODES[mode].url;
  if (mode === "cash" && sessionId) form.append("session_id", sessionId);
  if (mode === "document") url += "?kind=" + $("doc-kind").value;

  $("capture").disabled = true;
  $("result").innerHTML = '<span class="muted">প্রসেস হচ্ছে...</span>';
  try {
    const res = await fetch(url, { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || res.statusText);
    render(data);
    speak(data.speech);
    loadHistory();
  } catch (err) {
    $("result").innerHTML = `<span style="color:var(--bad)">ত্রুটি: ${esc(err.message)}</span>`;
    speak("দুঃখিত, একটি ত্রুটি হয়েছে।");
  } finally {
    $("capture").disabled = false;
  }
}

async function capture() {
  $("frame").classList.add("flash");
  setTimeout(() => $("frame").classList.remove("flash"), 250);
  const blob = await grabFrame();
  if (!blob) return $("upload").click();
  send(blob);
}

/* ---------------- rendering ---------------- */
const LABELS = {
  name_en: "Name", name_bn: "নাম", father: "পিতা", mother: "মাতা", date_of_birth: "জন্ম তারিখ",
  nid_number: "NID নম্বর", nid_format: "NID ধরন", surname: "Surname", given_names: "Given names",
  passport_number: "Passport no.", nationality: "Nationality", issuing_country: "Issued by", sex: "Sex",
  expiry_date: "মেয়াদ শেষ", personal_number: "Personal no.", mrz_valid: "MRZ check", provider: "Provider",
  transaction_id: "TrxID", amount: "পরিমাণ", fee: "চার্জ", balance: "ব্যালেন্স", date: "তারিখ", counterparty: "নম্বর",
};

function renderSession(s) {
  if (!s) return;
  sessionId = s.id; localStorage.setItem("vp-session", s.id);
  $("total").textContent = "৳ " + bn(s.total.toLocaleString("en-IN"));
  $("total").classList.remove("bump"); void $("total").offsetWidth; $("total").classList.add("bump");
  $("note-count").textContent = bn(s.count) + "টি নোট";
  $("breakdown").innerHTML = Object.entries(s.breakdown)
    .map(([d, n]) => `<div>৳${bn(d)} × <b>${bn(n)}</b></div>`).join("");
}

function render(d) {
  const raw = d.raw_text ? `<details><summary>OCR text</summary><pre>${esc(d.raw_text)}</pre></details>` : "";
  if (mode === "cash") {
    renderSession(d.session);
    $("result").innerHTML = d.recognised
      ? `<div class="big">৳${bn(d.denomination)} নোট</div><div class="muted">নিশ্চয়তা ${bn(Math.round(d.confidence * 100))}%</div>`
      : `<div>${esc(d.speech)}</div>`;
  } else if (mode === "verify") {
    const label = { likely_genuine: "আসল মনে হচ্ছে", suspicious: "সন্দেহজনক", likely_fake: "জাল হতে পারে" }[d.verdict];
    $("result").innerHTML = `
      <span class="verdict ${d.verdict}">${label}</span>
      <span class="muted"> স্কোর ${bn(Math.round(d.score * 100))}/১০০ ${d.denomination ? "· ৳" + bn(d.denomination) : ""}</span>
      <ul class="checks">${d.checks.map(c => `<li>${c.passed ? "✅" : "⚠️"} ${esc(c.detail)}</li>`).join("")}</ul>
      <p class="muted" style="font-size:.8rem">এটি সহায়ক যাচাই। সন্দেহ হলে জলছাপ, নিরাপত্তা সুতা ও UV দিয়ে পরীক্ষা করুন।</p>`;
  } else if (mode === "mobile") {
    $("result").innerHTML = d.numbers.length
      ? d.numbers.map(n => `<div class="chip"><b>${esc(n.number)}</b><span class="muted">${esc(n.operator)}</span>
          <button title="Copy" onclick="navigator.clipboard.writeText('${n.number}')">📋</button>
          <a href="tel:${n.number}" title="Call">📞</a></div>`).join("") + raw
      : `<div>${esc(d.speech)}</div>` + raw;
  } else {
    const rows = Object.entries(d.fields)
      .filter(([k, v]) => k !== "document_type" && k !== "mrz_checks" && v !== null && v !== "")
      .map(([k, v]) => `<tr><td>${esc(LABELS[k] || k)}</td><td>${esc(typeof v === "boolean" ? (v ? "✅ valid" : "❌ invalid") : v)}</td></tr>`).join("");
    $("result").innerHTML = `<div class="big" style="font-size:1.1rem">${esc(d.speech)}</div>
      ${rows ? `<table class="fields">${rows}</table>` : ""}${raw}`;
  }
}

async function loadHistory() {
  try {
    const items = await (await fetch("/api/history?limit=10")).json();
    const icon = { cash: "💵", verify: "🛡️", mobile: "📱", document: "🪪" };
    $("history").innerHTML = items.map(i => {
      const r = i.result;
      const what = i.kind === "cash" ? "৳" + r.denomination
        : i.kind === "verify" ? r.verdict.replace("_", " ")
        : i.kind === "mobile" ? (r.numbers.length + " number(s)")
        : r.document_type;
      return `<li><span>${icon[i.kind]} ${esc(what)}</span><span class="muted">${new Date(i.created_at).toLocaleTimeString()}</span></li>`;
    }).join("") || '<li class="muted">No scans yet</li>';
  } catch { /* history is optional */ }
}

/* ---------------- session actions ---------------- */
async function resetSession() {
  const s = await (await fetch("/api/cash/sessions", { method: "POST" })).json();
  renderSession(s); speak("নতুন গণনা শুরু হয়েছে।");
}
async function undo() {
  if (!sessionId) return;
  const res = await fetch(`/api/cash/sessions/${sessionId}/undo`, { method: "POST" });
  if (res.ok) { const d = await res.json(); renderSession(d.session); speak(d.speech); }
}
function announceTotal() {
  const t = $("total").textContent;
  speak("মোট " + t.replace("৳", "") + " টাকা");
}
function setMode(m) {
  mode = m;
  document.querySelectorAll("#modes button").forEach(b => b.classList.toggle("active", b.dataset.mode === m));
  $("hint").textContent = MODES[m].hint;
  $("frame").classList.toggle("doc", MODES[m].doc);
  $("doc-kind").hidden = m !== "document";
  $("cash-panel").style.display = m === "cash" ? "" : "none";
  speak({ cash: "টাকা গণনা", verify: "জাল নোট যাচাই", mobile: "মোবাইল নম্বর স্ক্যান", document: "ডকুমেন্ট স্ক্যান" }[m]);
}

/* ---------------- wiring ---------------- */
document.querySelectorAll("#modes button").forEach(b => b.onclick = () => setMode(b.dataset.mode));
$("capture").onclick = capture;
$("undo").onclick = undo;
$("reset").onclick = resetSession;
$("upload").onchange = e => {
  const f = e.target.files[0]; if (!f) return;
  $("preview").src = URL.createObjectURL(f); $("preview").hidden = false; $("video").hidden = true;
  setTimeout(() => { $("preview").hidden = true; $("video").hidden = false; }, 4000);
  send(f); e.target.value = "";
};
document.addEventListener("keydown", e => {
  if (e.code === "Space" && e.target === document.body) { e.preventDefault(); capture(); }
});

(async () => {
  startCamera();
  if (sessionId) {
    const res = await fetch(`/api/cash/sessions/${sessionId}`);
    if (res.ok) renderSession(await res.json()); else sessionId = null;
  }
  loadHistory();
})();
