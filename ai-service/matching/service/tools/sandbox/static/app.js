"use strict";
// cvmatch sandbox: giao dien so sanh 1 JD voi nhieu CV. Moi tinh toan nam o server (duong Services that).

const FEATURE_LABEL = {
  A1: "Kỹ năng bắt buộc", A2: "Kỹ năng ưu tiên", A3: "Kỹ năng liên quan", A4: "Bằng chứng sử dụng",
  B1: "Bao phủ trách nhiệm", B2: "Bao phủ tối thiểu", B3: "Trách nhiệm đạt", B4: "Hành động và vai trò",
  C1: "Kinh nghiệm tổng", C2: "Kinh nghiệm liên quan", C3: "Thời gian dùng kỹ năng", C4: "Độ gần đây (tháng)",
  D1: "Tương đồng chức danh", D2: "Nhóm vai trò", D3: "Cấp bậc", E1: "Tương đồng ngữ nghĩa",
  G1: "Bối cảnh", G2: "Thời gian trong bối cảnh", G3: "Miền nghiệp vụ", G4: "Kỹ năng dùng gần đây",
  H1: "Học vấn", H2: "Chứng chỉ", H3: "Ngoại ngữ",
  I1: "Bắt buộc đạt", I2: "Bắt buộc đạt một phần hoặc chưa đạt", I3: "Bắt buộc thiếu bằng chứng", I4: "Ưu tiên đạt",
};
const STATUS = {met: "Đạt", partial: "Một phần", not_met: "Chưa đạt", unknown: "Thiếu bằng chứng"};
const STORE_KEY = "cvmatch-sandbox-v1";

const $ = (s) => document.querySelector(s);
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = (v, d = 3) => (v === null || v === undefined ? "—" : typeof v === "number" ? (Number.isInteger(v) ? String(v) : v.toFixed(d)) : String(v));
const tag = (cls, text) => `<span class="tag t-${esc(cls)}">${esc(text)}</span>`;

let INFO = null;
let SAMPLES = { cv: [], jd: [] };
let cvSeq = 0;

// ------------------------------------------------------------------ luu nhap (chi tien loi, loi thi bo qua)

function saveDraft() {
  try {
    const draft = {
      jd: $("#jd-text").value, ref: $("#ref-ym").value,
      cvs: [...document.querySelectorAll(".cv-card")].map((c) => ({ label: c.querySelector(".label").value, text: c.querySelector("textarea").value })),
    };
    localStorage.setItem(STORE_KEY, JSON.stringify(draft));
  } catch (_) { /* private mode / bi chan */ }
}

function loadDraft() {
  try { return JSON.parse(localStorage.getItem(STORE_KEY) || "null"); } catch (_) { return null; }
}

// ------------------------------------------------------------------ o nhap lieu

function sampleOptions(kind) {
  const groups = {};
  for (const s of SAMPLES[kind]) (groups[s.group] ||= []).push(s);
  let html = '<option value="">— chọn mẫu —</option>';
  for (const [g, items] of Object.entries(groups)) {
    html += `<optgroup label="${esc(g)}">` + items.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("") + "</optgroup>";
  }
  return html;
}

async function fetchSample(id) {
  const r = await fetch(`/api/sample?id=${encodeURIComponent(id)}`);
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function addCv(label, text) {
  cvSeq += 1;
  const card = document.createElement("div");
  card.className = "card cv-card";
  card.innerHTML = `
    <div class="card-head">
      <input class="label" value="${esc(label || "CV " + cvSeq)}" title="Tên hiển thị">
      <select class="sample">${sampleOptions("cv")}</select>
      <span class="sp"></span>
      <button class="icon dup" title="Nhân bản CV này để sửa một chi tiết">Nhân bản</button>
      <button class="icon del" title="Xoá">✕</button>
    </div>
    <textarea spellcheck="false" placeholder='{"skills": [...], "experiences": [...]}'></textarea>
    <div class="err"></div>`;
  card.querySelector("textarea").value = text || "";
  card.querySelector(".sample").addEventListener("change", async (e) => {
    if (!e.target.value) return;
    try {
      const data = await fetchSample(e.target.value);
      card.querySelector("textarea").value = JSON.stringify(data, null, 1);
      card.querySelector(".label").value = e.target.selectedOptions[0].textContent.replace(/\.json$/, "").slice(0, 40);
      saveDraft();
    } catch (err) { card.querySelector(".err").textContent = String(err); }
    e.target.value = "";
  });
  card.querySelector(".dup").addEventListener("click", () => {
    addCv(card.querySelector(".label").value + " (sửa)", card.querySelector("textarea").value);
    saveDraft();
  });
  card.querySelector(".del").addEventListener("click", () => { card.remove(); saveDraft(); });
  card.querySelector("textarea").addEventListener("input", saveDraft);
  card.querySelector(".label").addEventListener("input", saveDraft);
  $("#cv-list").appendChild(card);
  return card;
}

function parseBox(textarea, errEl, what) {
  errEl.textContent = "";
  const t = textarea.value.trim();
  if (!t) { errEl.textContent = `${what} đang trống`; return null; }
  try {
    const v = JSON.parse(t);
    if (typeof v !== "object" || Array.isArray(v) || v === null) throw new Error("phải là một object JSON");
    return v;
  } catch (e) { errEl.textContent = `${what}: JSON lỗi (${e.message})`; return null; }
}

// ------------------------------------------------------------------ chay

let LAST_INPUT = null;

async function run() {
  const jd = parseBox($("#jd-text"), $("#jd-err"), "JD");
  const cards = [...document.querySelectorAll(".cv-card")];
  const cvs = [];
  let bad = !jd;
  for (const c of cards) {
    const data = parseBox(c.querySelector("textarea"), c.querySelector(".err"), "CV");
    if (!data) bad = true;
    cvs.push({ label: c.querySelector(".label").value.trim() || "CV", data });
  }
  if (!cards.length) { $("#status").textContent = "Thêm ít nhất 1 CV"; return; }
  if (bad) { $("#status").textContent = "Sửa lỗi JSON trước khi chạy"; return; }
  const labels = cvs.map((c) => c.label);
  if (new Set(labels).size !== labels.length) { $("#status").textContent = "Tên CV phải khác nhau"; return; }

  const ref = $("#ref-ym").value.trim();
  const body = { jd, cvs, ref_ym: ref || null };
  LAST_INPUT = body;
  $("#run").disabled = true;
  $("#status").textContent = "Đang nạp CV, JD → retrieve → rerank → explain…";
  const t0 = performance.now();
  try {
    const r = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const out = await r.json();
    if (!r.ok) throw new Error(typeof out.detail === "string" ? out.detail : JSON.stringify(out.detail));
    $("#status").textContent = `Xong trong ${((performance.now() - t0) / 1000).toFixed(1)} s` + (out.error ? ` — ${out.error}` : "");
    render(out, body);
  } catch (e) {
    $("#status").textContent = "Lỗi: " + e.message;
  } finally {
    $("#run").disabled = false;
  }
}

// ------------------------------------------------------------------ hien thi

const TABS = [
  ["overview", "Tổng quan"], ["criteria", "Tiêu chí và bằng chứng"],
  ["understand", "Hệ thống hiểu CV"], ["diff", "Khác biệt đầu vào"], ["explain", "Giải thích"], ["raw", "JSON thô"],
];

function render(out, input) {
  const cols = out.columns;
  const panels = {
    overview: renderOverview(out, cols),
    criteria: renderCriteria(out, cols),
    understand: renderUnderstand(cols),
    diff: renderDiff(input),
    explain: cols.map((c) => `<h3>${esc(c.label)}</h3><div class="explain">${esc(c.explain || "(không có)")}</div>`).join(""),
    raw: `<pre class="raw">${esc(JSON.stringify(out, null, 2))}</pre>`,
  };
  $("#tabs").innerHTML = TABS.map(([k, t], i) => `<button data-k="${k}" class="${i === 0 ? "active" : ""}">${t}</button>`).join("");
  $("#panels").innerHTML = TABS.map(([k], i) => `<div class="panel ${i === 0 ? "" : "hidden"}" data-k="${k}">${panels[k]}</div>`).join("");
  $("#tabs").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    $("#tabs").querySelectorAll("button").forEach((x) => x.classList.toggle("active", x === b));
    $("#panels").querySelectorAll(".panel").forEach((p) => p.classList.toggle("hidden", p.dataset.k !== b.dataset.k));
  }));
  $("#results").classList.remove("hidden");
}

function head(cols) {
  return `<thead><tr><th class="rowh"></th>${cols.map((c) => `<th>${esc(c.label)}</th>`).join("")}</tr></thead>`;
}

// Hang so sanh: o nao khac cot dau thi to vang.
function row(title, cols, cellFn, keyFn, cls = "") {
  const base = cols.length ? keyFn(cols[0]) : null;
  return `<tr><th class="rowh">${title}</th>${cols.map((c, i) => {
    const diff = i > 0 && JSON.stringify(keyFn(c)) !== JSON.stringify(base);
    return `<td class="${cls} ${diff ? "diff" : ""}">${cellFn(c)}</td>`;
  }).join("")}</tr>`;
}

function renderOverview(out, cols) {
  const en = out.config.features_enabled;
  const okCols = cols.filter((c) => c.score !== undefined);
  let html = out.degraded ? `<p class="note">Model L · ${esc(out.degraded)}</p>` : "";
  html += ingestNotes(out);
  html += `<table>${head(cols)}<tbody>`;
  html += row("Hạng", cols, (c) => c.rank ?? "—", (c) => c.rank, "num");
  html += row("Điểm", cols, (c) => c.score === undefined ? tag("bad", c.ingest_status) : `<span class="big">${c.score}</span> ${tag(c.band, c.band_label || c.band)}`, (c) => c.score);
  html += row("S_raw", cols, (c) => fmt(c.score_raw, 4), (c) => c.score_raw, "num");
  html += row("Điều kiện quyết định", cols, (c) => c.gated ? tag("warn", "bị chặn") : "—", (c) => c.gated);
  for (const f of en) {
    html += row(`${f} · ${FEATURE_LABEL[f] || ""}`, cols, (c) => {
      const value = c.features?.[f];
      const missing = c.missing?.[f];
      return value == null && missing ? tag("warn", missing) : fmt(value);
    }, (c) => [c.features?.[f], c.missing?.[f]], "num");
  }
  for (const [sign, label] of [["pos", "Đóng góp dương"], ["neg", "Đóng góp âm"]]) {
    html += row(label, cols, (c) => (c.contributions?.[sign] || []).map((x) =>
      `${esc(x.feature)} (${esc(x.criterion_ids.join(", "))})`).join("<br>") || "—", (c) => c.contributions?.[sign]);
  }
  html += row("Cờ", cols, (c) => [...(c.flags || []), ...(c.cv_flags || [])].map((f) => tag("plain", f)).join(" ") || "—", (c) => [c.flags, c.cv_flags]);
  html += `</tbody></table>`;
  if (!okCols.length) html += `<p class="err">Không có CV nào được chấm.</p>`;
  const t = out.timings || {};
  html += `<p class="note">Thời gian: nạp CV ${fmt(t.ingest_cv_s, 2)} s · nạp JD ${fmt(t.ingest_jd_s, 2)} s · retrieve ${fmt(t.retrieve_s, 2)} s · rerank ${fmt(t.rerank_s, 2)} s · run_id <code>${esc(out.run_id || "")}</code></p>`;
  return html;
}

function ingestNotes(out) {
  const items = [];
  const jd = out.jd || {};
  if (jd.status && jd.status !== "ok") items.push(`JD: ${tag("bad", jd.status)} <code>${esc(JSON.stringify(jd.detail || {}))}</code>`);
  for (const w of jd.warnings || []) items.push(`JD ${tag("warn", w.code || "cảnh báo")} ${esc(w.message || "")} ${w.hint ? `<span class="sub">— ${esc(w.hint)}</span>` : ""}`);
  for (const i of out.ingest || []) {
    if (i.status !== "ok") items.push(`${esc(i.label)}: ${tag("bad", i.status)} <code>${esc(JSON.stringify(i.detail || {}))}</code>`);
  }
  for (const w of out.warnings || []) items.push(`Match ${tag("warn", w.code || "cảnh báo")} ${esc(w.message || "")}`);
  return items.length ? `<ul class="flat">${items.map((x) => `<li>${x}</li>`).join("")}</ul>` : "";
}

function renderCriteria(out, cols) {
  const criteria = out.jd.criteria || [];
  if (!criteria.length) return "<p>JD chưa có tiêu chí.</p>";
  let html = `<table>${head(cols)}<tbody>`;
  for (const criterion of criteria) {
    const title = `${esc(criterion.criterion_id)} · ${esc(criterion.text_raw)} ${tag("plain", criterion.required ? "bắt buộc" : "ưu tiên")}`;
    const pick = (c) => c.criteria?.find((x) => x.criterion_id === criterion.criterion_id);
    html += row(title, cols, (c) => {
      const x = pick(c);
      if (!x) return "—";
      const evidence = x.evidence.map((e) => `<div class="ev">${esc(e.span_id)} <q>${esc(e.quote)}</q></div>`).join("");
      const uncovered = x.uncovered_jd_terms.map((word) => `<span class="w-miss">${esc(word)}</span>`).join(" ");
      return `${tag(x.status, STATUS[x.status])}${evidence}${uncovered}`;
    }, (c) => pick(c));
  }
  return html + "</tbody></table>";
}

function renderUnderstand(cols) {
  let html = `<p class="note">Dữ liệu sau khi nạp (Luồng A): đây là những gì rerank thực sự nhìn thấy. Sai ở đây thì sửa tầng nạp, không phải tầng chấm.</p>`;
  html += `<table>${head(cols)}<tbody>`;
  const m = (k, d = 1) => (c) => fmt(c.meta?.[k], d);
  html += row("Vai trò (role_group)", cols, (c) => esc(c.meta?.role_group ?? "—"), (c) => c.meta?.role_group);
  html += row("Số năm kinh nghiệm", cols, m("years_experience"), (c) => c.meta?.years_experience, "num");
  html += row("Tháng thực tập", cols, m("intern_months", 0), (c) => c.meta?.intern_months, "num");
  html += row("Cấp bậc (level_rank)", cols, (c) => `${fmt(c.meta?.level_rank)} <span class="sub">${esc(c.meta?.level_source || "")}</span>`, (c) => c.meta?.level_rank);
  html += row("Ngành (major_group)", cols, (c) => esc(c.meta?.major_group ?? "—"), (c) => c.meta?.major_group);
  html += row("Địa điểm", cols, (c) => esc(c.meta?.location ?? "—"), (c) => c.meta?.location);
  html += row("Số gạch mô tả", cols, m("n_bullets", 0), (c) => c.meta?.n_bullets, "num");
  html += row("Kinh nghiệm / dự án", cols, (c) => (c.experiences || []).map((e) =>
    `<div>${tag("plain", e.kind)} <b>${esc(e.title_raw || "—")}</b> <span class="sub">→ ${esc(e.role_group || "?")} (${esc(e.role_group_src || "")} ${fmt(e.role_group_conf, 2)}) · ${esc(e.start_ym || "?")}–${e.is_current ? "nay" : esc(e.end_ym || "?")} · ${fmt(e.months, 0)} th · ngày ${esc(e.dates_quality)}</span></div>`).join("") || "—",
    (c) => (c.experiences || []).map((e) => [e.kind, e.role_group, e.months]));
  html += row("Kỹ năng nhận ra (cv_skill)", cols, (c) => (c.cv_skills || []).map((s) =>
    `<div><b>${esc(s.name)}</b> <span class="sub">ev ${fmt(s.ev, 2)} · ${esc(s.source_field)}${s.last_used ? " · " + esc(s.last_used) : ""}</span></div>`).join("") || "—",
    (c) => (c.cv_skills || []).map((s) => [s.skill_id, s.ev]));
  return html + `</tbody></table>`;
}

// Diff dong (LCS) giua JSON CV thu i va CV dau tien: thay ngay minh vua sua gi.
function lineDiff(a, b) {
  const n = a.length, m = b.length;
  if (n * m > 4e6) return null;
  const dp = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const out = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { out.push([" ", a[i]]); i++; j++; }
    else if (dp[i + 1][j] >= dp[i][j + 1]) out.push(["-", a[i++]]);
    else out.push(["+", b[j++]]);
  }
  while (i < n) out.push(["-", a[i++]]);
  while (j < m) out.push(["+", b[j++]]);
  return out;
}

function renderDiff(input) {
  const cvs = input.cvs;
  if (cvs.length < 2) return `<p class="note">Cần ít nhất 2 CV để so khác biệt.</p>`;
  const base = JSON.stringify(cvs[0].data, null, 2).split("\n");
  let html = `<p class="note">So JSON đầu vào của từng CV với <b>${esc(cvs[0].label)}</b> (chỉ hiện dòng đổi và 2 dòng xung quanh).</p>`;
  for (const cv of cvs.slice(1)) {
    const d = lineDiff(base, JSON.stringify(cv.data, null, 2).split("\n"));
    html += `<h3>${esc(cvs[0].label)} → ${esc(cv.label)}</h3>`;
    if (!d) { html += `<p class="note">CV quá dài để so.</p>`; continue; }
    const keep = d.map(() => false);
    d.forEach(([k], idx) => { if (k !== " ") for (let x = Math.max(0, idx - 2); x <= Math.min(d.length - 1, idx + 2); x++) keep[x] = true; });
    if (!keep.some(Boolean)) { html += `<p class="note">Giống hệt nhau.</p>`; continue; }
    let lines = "", skipped = false;
    d.forEach(([k, text], idx) => {
      if (!keep[idx]) { if (!skipped) lines += `<div class="gap">…</div>`; skipped = true; return; }
      skipped = false;
      lines += `<div class="${k === "+" ? "add" : k === "-" ? "del" : ""}">${k} ${esc(text)}</div>`;
    });
    html += `<div class="diff-view">${lines}</div>`;
  }
  return html;
}

// ------------------------------------------------------------------ khoi dong

async function init() {
  try {
    INFO = await (await fetch("/api/info")).json();
    const v = INFO.versions || {};
    const files = INFO.config_files || {};
    $("#info").innerHTML = [
      `encoder <b>${esc(INFO.encoder)}</b>`, `KB <b>${esc(v.ontology_version)}</b>`,
      `rerank <b>${esc(files.rerank || "")}</b>`, `prep <b>${esc(files.prep || "")}</b>`,
      `DB <b>${esc(INFO.db)}</b>`, `CV trong DB <b>${INFO.n_cv_in_db}</b>`,
    ].map((x) => `<span class="chip">${x}</span>`).join("");
    if (INFO.fake_encoder) $("#fake-banner").classList.remove("hidden");
  } catch (e) { $("#info").textContent = "Không đọc được /api/info: " + e.message; }
  try { SAMPLES = await (await fetch("/api/samples")).json(); } catch (_) { /* khong co mau van chay duoc */ }
  $("#jd-sample").innerHTML = sampleOptions("jd");
  $("#jd-sample").addEventListener("change", async (e) => {
    if (!e.target.value) return;
    try { $("#jd-text").value = JSON.stringify(await fetchSample(e.target.value), null, 1); saveDraft(); }
    catch (err) { $("#jd-err").textContent = String(err); }
    e.target.value = "";
  });
  $("#jd-text").addEventListener("input", saveDraft);
  $("#ref-ym").addEventListener("input", saveDraft);
  $("#add-cv").addEventListener("click", () => { addCv(); saveDraft(); });
  $("#run").addEventListener("click", run);
  document.addEventListener("keydown", (e) => { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") run(); });

  const draft = loadDraft();
  if (draft && draft.cvs && draft.cvs.length) {
    $("#jd-text").value = draft.jd || "";
    $("#ref-ym").value = draft.ref || "";
    for (const c of draft.cvs) addCv(c.label, c.text);
  } else {
    addCv("CV A"); addCv("CV B");
  }
}

init();
