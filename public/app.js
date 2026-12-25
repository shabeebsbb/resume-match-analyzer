import { SAMPLE_PAIRS } from "./samples.js";

const STORAGE_KEYS = {
  theme: "rma_theme_v1",
  history: "rma_history_v1",
};

const MAX_HISTORY = 12;
const GAUGE_CIRCUMFERENCE = 2 * Math.PI * 76;

const state = {
  report: null,
  resumeText: "",
  jdText: "",
  activeTab: "skills",
};

// DOM references
const els = {
  themeToggle: document.getElementById("themeToggle"),
  sampleSelect: document.getElementById("sampleSelect"),
  historyBtn: document.getElementById("historyBtn"),
  historyCount: document.getElementById("historyCount"),
  historyDrawer: document.getElementById("historyDrawer"),
  historyBackdrop: document.getElementById("historyBackdrop"),
  historyList: document.getElementById("historyList"),
  closeHistoryBtn: document.getElementById("closeHistoryBtn"),
  clearHistoryBtn: document.getElementById("clearHistoryBtn"),

  alertBanner: document.getElementById("alertBanner"),
  resumeInput: document.getElementById("resumeInput"),
  jdInput: document.getElementById("jdInput"),
  resumeFile: document.getElementById("resumeFile"),
  jdFile: document.getElementById("jdFile"),
  resumeMeta: document.getElementById("resumeMeta"),
  jdMeta: document.getElementById("jdMeta"),
  resumeUploadNote: document.getElementById("resumeUploadNote"),
  jdUploadNote: document.getElementById("jdUploadNote"),
  clearResumeBtn: document.getElementById("clearResumeBtn"),
  clearJdBtn: document.getElementById("clearJdBtn"),
  swapBtn: document.getElementById("swapBtn"),
  analyzeBtn: document.getElementById("analyzeBtn"),
  analyzeBtnLabel: document.getElementById("analyzeBtnLabel"),

  resultsSection: document.getElementById("resultsSection"),
  reportTimestamp: document.getElementById("reportTimestamp"),
  gaugeProgress: document.getElementById("gaugeProgress"),
  overallScoreValue: document.getElementById("overallScoreValue"),
  gradeBadge: document.getElementById("gradeBadge"),
  verdictTitle: document.getElementById("verdictTitle"),
  verdictSummary: document.getElementById("verdictSummary"),
  expStatusPill: document.getElementById("expStatusPill"),
  subscoreGrid: document.getElementById("subscoreGrid"),
  kpiGrid: document.getElementById("kpiGrid"),

  tabSkills: document.getElementById("tab-skills"),
  tabActions: document.getElementById("tab-actions"),
  tabAts: document.getElementById("tab-ats"),
  tabKeywords: document.getElementById("tab-keywords"),
  tabHighlight: document.getElementById("tab-highlight"),

  exportMdBtn: document.getElementById("exportMdBtn"),
  exportJsonBtn: document.getElementById("exportJsonBtn"),
  printBtn: document.getElementById("printBtn"),
  toast: document.getElementById("toast"),
};

// Utilities
function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function escapeRegex(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function scoreColor(score) {
  if (score >= 80) return "var(--success)";
  if (score >= 62) return "var(--primary)";
  if (score >= 45) return "var(--warn)";
  return "var(--danger)";
}

function countStats(text) {
  const trimmed = text.trim();
  const words = trimmed ? trimmed.split(/\s+/).length : 0;
  return `${words.toLocaleString()} words · ${text.length.toLocaleString()} chars`;
}

let toastTimer = null;
function showToast(message) {
  els.toast.textContent = message;
  els.toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.add("hidden"), 2400);
}

function showAlert(message, type = "error") {
  els.alertBanner.textContent = message;
  els.alertBanner.classList.remove("hidden", "warn");
  if (type === "warn") els.alertBanner.classList.add("warn");
}

function hideAlert() {
  els.alertBanner.classList.add("hidden");
}

// Theme
function initTheme() {
  const saved = localStorage.getItem(STORAGE_KEYS.theme);
  const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
  const theme = saved || (prefersDark ? "dark" : "light");
  document.documentElement.setAttribute("data-theme", theme);
}

function toggleTheme() {
  const current = document.documentElement.getAttribute("data-theme") || "light";
  const next = current === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem(STORAGE_KEYS.theme, next);
}

// History (localStorage)
function loadHistory() {
  try {
    const raw = localStorage.getItem(STORAGE_KEYS.history);
    const parsed = JSON.parse(raw || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveHistory(items) {
  try {
    localStorage.setItem(STORAGE_KEYS.history, JSON.stringify(items.slice(0, MAX_HISTORY)));
  } catch {
    // Ignore quota errors gracefully.
  }
  updateHistoryBadge();
}

function addToHistory(report, resumeText, jdText) {
  const items = loadHistory();
  const jdTitle = jdText
    .split("\n")
    .map((line) => line.trim())
    .find((line) => line.length > 3)
    ?.slice(0, 68) || "Untitled Job Description";

  const entry = {
    id: `${Date.now()}`,
    title: jdTitle,
    score: report.overall_score,
    grade: report.grade,
    verdict: report.verdict,
    analyzedAt: report.analyzed_at,
    matchedCount: report.skills.total_matched,
    totalSkills: report.skills.total_jd_skills,
    resumeText,
    jdText,
    report,
  };
  saveHistory([entry, ...items]);
}

function updateHistoryBadge() {
  const count = loadHistory().length;
  els.historyCount.textContent = String(count);
  els.historyCount.classList.toggle("hidden", count === 0);
}

function renderHistoryDrawer() {
  const items = loadHistory();
  if (!items.length) {
    els.historyList.innerHTML = `<div class="empty-state">No saved analyses yet.<br />Run a match check to save it locally in your browser.</div>`;
    return;
  }

  els.historyList.innerHTML = items
    .map((item) => {
      const dateStr = new Date(item.analyzedAt).toLocaleString();
      return `
        <div class="history-item" data-history-id="${escapeHtml(item.id)}" role="button" tabindex="0">
          <div class="history-item-top">
            <span class="history-score">${Math.round(item.score)}/100 (${escapeHtml(item.grade)})</span>
            <span class="meta-text">${item.matchedCount}/${item.totalSkills} skills</span>
          </div>
          <div class="history-snippet">${escapeHtml(item.title)}</div>
          <div class="meta-text">${escapeHtml(item.verdict)} · ${escapeHtml(dateStr)}</div>
        </div>
      `;
    })
    .join("");

  els.historyList.querySelectorAll(".history-item").forEach((node) => {
    const load = () => {
      const id = node.getAttribute("data-history-id");
      const entry = loadHistory().find((x) => x.id === id);
      if (!entry) return;
      els.resumeInput.value = entry.resumeText;
      els.jdInput.value = entry.jdText;
      updateInputMeta();
      state.resumeText = entry.resumeText;
      state.jdText = entry.jdText;
      state.report = entry.report;
      renderReport(entry.report, entry.resumeText, entry.jdText);
      closeHistoryDrawer();
      els.resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
      showToast("Loaded analysis from history");
    };
    node.addEventListener("click", load);
    node.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        load();
      }
    });
  });
}

function openHistoryDrawer() {
  renderHistoryDrawer();
  els.historyBackdrop.classList.remove("hidden");
  els.historyDrawer.classList.remove("hidden");
  els.closeHistoryBtn.focus();
}

function closeHistoryDrawer() {
  els.historyBackdrop.classList.add("hidden");
  els.historyDrawer.classList.add("hidden");
}

// File Upload & Extraction
function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Could not read file."));
    reader.readAsDataURL(file);
  });
}

async function handleFileUpload(file, target) {
  if (!file) return;
  hideAlert();

  const textarea = target === "resume" ? els.resumeInput : els.jdInput;
  const noteEl = target === "resume" ? els.resumeUploadNote : els.jdUploadNote;
  noteEl.textContent = `Reading ${file.name}…`;
  noteEl.classList.remove("warn");

  try {
    const ext = file.name.toLowerCase().slice(file.name.lastIndexOf("."));
    if (ext === ".txt" || ext === ".md" || ext === ".csv") {
      const text = await file.text();
      textarea.value = text;
      updateInputMeta();
      noteEl.textContent = `Loaded ${file.name}`;
      return;
    }

    const b64 = await fileToBase64(file);
    const resp = await fetch("/api/extract", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: file.name, content_base64: b64 }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || "Could not extract text from file.");
    }

    textarea.value = data.text;
    updateInputMeta();
    if (data.warnings?.length) {
      noteEl.textContent = `Loaded ${data.filename} (check formatting)`;
      noteEl.classList.add("warn");
      showAlert(data.warnings[0], "warn");
    } else {
      noteEl.textContent = `Extracted ${data.word_count} words from ${data.filename}`;
    }
  } catch (err) {
    noteEl.textContent = "";
    showAlert(err.message || "File upload failed.");
  }
}

function setupDropzone(zoneEl, target) {
  ["dragenter", "dragover"].forEach((evt) => {
    zoneEl.addEventListener(evt, (e) => {
      e.preventDefault();
      zoneEl.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    zoneEl.addEventListener(evt, (e) => {
      e.preventDefault();
      zoneEl.classList.remove("drag-over");
    });
  });
  zoneEl.addEventListener("drop", (e) => {
    const file = e.dataTransfer?.files?.[0];
    if (file) handleFileUpload(file, target);
  });
}

function updateInputMeta() {
  els.resumeMeta.textContent = countStats(els.resumeInput.value);
  els.jdMeta.textContent = countStats(els.jdInput.value);
}

// Tabs
function setActiveTab(tabName) {
  state.activeTab = tabName;
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    const active = btn.dataset.tab === tabName;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  document.querySelectorAll(".tab-content").forEach((panel) => {
    panel.classList.toggle("hidden", panel.id !== `tab-${tabName}`);
  });
}

// Render Report
function renderReport(report, resumeText, jdText) {
  els.resultsSection.classList.remove("hidden");
  els.reportTimestamp.textContent = `Analyzed ${new Date(report.analyzed_at).toLocaleString()} · Weights: Skills ${report.weights.skills}%, Keywords ${report.weights.keywords}%, Experience ${report.weights.experience}%, ATS ${report.weights.ats_quality}%`;

  // Gauge animation
  const score = report.overall_score;
  const color = scoreColor(score);
  els.gaugeProgress.style.strokeDasharray = `${GAUGE_CIRCUMFERENCE}`;
  els.gaugeProgress.style.stroke = color;
  // Reset then animate on next frame
  els.gaugeProgress.style.strokeDashoffset = `${GAUGE_CIRCUMFERENCE}`;
  requestAnimationFrame(() => {
    const offset = GAUGE_CIRCUMFERENCE * (1 - Math.max(0, Math.min(100, score)) / 100);
    els.gaugeProgress.style.strokeDashoffset = `${offset}`;
  });

  els.overallScoreValue.textContent = String(Math.round(score));
  els.overallScoreValue.style.color = color;
  els.gradeBadge.textContent = `Grade ${report.grade}`;
  els.verdictTitle.textContent = report.verdict;
  els.expStatusPill.textContent = report.experience.status;

  const missingReqCount = report.skills.missing.filter((s) => s.priority === "required").length;
  els.verdictSummary.textContent =
    missingReqCount > 0
      ? `Your resume matches ${report.skills.total_matched} of ${report.skills.total_jd_skills} detected JD skills. Closing ${missingReqCount} required gap${missingReqCount !== 1 ? "s" : ""} offers the biggest score lift.`
      : `Great skill coverage! Your resume matches ${report.skills.total_matched} of ${report.skills.total_jd_skills} detected JD skills with no missing required skills found.`;

  // Subscore bars
  const subscores = [
    { key: "skills", label: "Skills Match", weight: report.weights.skills, val: report.scores.skills },
    { key: "keywords", label: "Keyword Alignment", weight: report.weights.keywords, val: report.scores.keywords },
    { key: "experience", label: "Experience Fit", weight: report.weights.experience, val: report.scores.experience },
    { key: "ats_quality", label: "ATS Quality", weight: report.weights.ats_quality, val: report.scores.ats_quality },
  ];
  els.subscoreGrid.innerHTML = subscores
    .map(
      (s) => `
      <div class="subscore-item">
        <div class="subscore-head">
          <span class="subscore-label">${escapeHtml(s.label)} <span class="subscore-weight">(${s.weight}%)</span></span>
          <span class="subscore-value" style="color:${scoreColor(s.val)}">${s.val.toFixed(0)}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${Math.max(2, s.val)}%; background:${scoreColor(s.val)}"></div>
        </div>
      </div>`
    )
    .join("");

  // KPI strip
  const expText =
    report.experience.resume_detected_years !== null
      ? `${report.experience.resume_detected_years} yrs`
      : "N/A";
  const reqExpText =
    report.experience.jd_required_years !== null
      ? `JD asks ${report.experience.jd_required_years}+ yrs`
      : "No min listed";

  els.kpiGrid.innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">Skills Matched</div>
      <div class="kpi-value">${report.skills.total_matched} / ${report.skills.total_jd_skills}</div>
      <div class="kpi-sub">${report.skills.missing.length} missing · ${report.skills.bonus.length} extra</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Cosine Similarity</div>
      <div class="kpi-value">${report.similarity.cosine}%</div>
      <div class="kpi-sub">${report.similarity.matched_terms}/${report.similarity.total_terms} top JD terms</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Experience Found</div>
      <div class="kpi-value">${escapeHtml(expText)}</div>
      <div class="kpi-sub">${escapeHtml(reqExpText)}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Impact Signals</div>
      <div class="kpi-value">${report.ats.quantified_metrics} metrics</div>
      <div class="kpi-sub">${report.ats.action_verbs_count} action verbs · ${report.ats.word_count} words</div>
    </div>
  `;

  renderSkillsTab(report);
  renderActionsTab(report);
  renderAtsTab(report);
  renderKeywordsTab(report);
  renderHighlightTab(report, resumeText, jdText);
}

function renderSkillsTab(report) {
  const { matched, missing, bonus } = report.skills;
  const missingReq = missing.filter((s) => s.priority === "required");
  const missingPref = missing.filter((s) => s.priority === "preferred");

  const chipList = (items, cls, emptyMsg, countKey = "resume_count") => {
    if (!items.length) return `<span class="meta-text">${escapeHtml(emptyMsg)}</span>`;
    return `<div class="chip-group">${items
      .map(
        (s) =>
          `<span class="chip ${cls}" title="${escapeHtml(s.category)}">${escapeHtml(s.name)}<span class="chip-meta">×${s[countKey]}</span></span>`
      )
      .join("")}</div>`;
  };

  const catHtml = report.categories.length
    ? report.categories
        .map(
          (c) => `
          <div class="cat-row">
            <div class="cat-row-head">
              <span class="cat-name">${escapeHtml(c.category)}</span>
              <span class="cat-stat">${c.matched}/${c.total} (${c.percentage.toFixed(0)}%)</span>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width:${Math.max(c.percentage > 0 ? 4 : 0, c.percentage)}%; background:${scoreColor(c.percentage)}"></div>
            </div>
          </div>`
        )
        .join("")
    : `<span class="meta-text">No catalogued skill categories detected in the JD.</span>`;

  els.tabSkills.innerHTML = `
    <div class="skills-layout">
      <div>
        <div class="section-block">
          <h3 class="section-title">Missing Required Skills <span class="meta-text">${missingReq.length}</span></h3>
          ${chipList(missingReq, "chip-missing-req", "No required skill gaps found!", "jd_count")}
        </div>
        <div class="section-block">
          <h3 class="section-title">Missing Preferred Skills <span class="meta-text">${missingPref.length}</span></h3>
          ${chipList(missingPref, "chip-missing-pref", "None missing.", "jd_count")}
        </div>
        <div class="section-block">
          <h3 class="section-title">Matched Skills <span class="meta-text">${matched.length}</span></h3>
          ${chipList(matched, "chip-matched", "No matching catalogued skills found.", "resume_count")}
        </div>
        <div class="section-block">
          <h3 class="section-title">Additional Resume Skills <span class="meta-text">${bonus.length}</span></h3>
          ${chipList(bonus, "chip-bonus", "None detected outside the JD.", "resume_count")}
        </div>
      </div>

      <div>
        <div class="info-card">
          <h4>Coverage by Category</h4>
          <div class="category-list">${catHtml}</div>
        </div>
        ${
          report.matched_phrases.length
            ? `<div class="info-card">
                <h4>Matched Key Phrases</h4>
                <div class="chip-group">
                  ${report.matched_phrases
                    .map((p) => `<span class="chip chip-bonus">${escapeHtml(p)}</span>`)
                    .join("")}
                </div>
              </div>`
            : ""
        }
      </div>
    </div>
  `;
}

function renderActionsTab(report) {
  const recHtml = report.recommendations
    .map(
      (r) => `
      <article class="rec-card priority-${escapeHtml(r.priority)}">
        <div class="rec-top">
          <div class="rec-badges">
            <span class="priority-badge ${escapeHtml(r.priority)}">${escapeHtml(r.priority)}</span>
            <span class="rec-cat">${escapeHtml(r.category)}</span>
          </div>
          <span class="impact-badge">${escapeHtml(r.impact)}</span>
        </div>
        <h4>${escapeHtml(r.title)}</h4>
        <p>${escapeHtml(r.action)}</p>
      </article>`
    )
    .join("");

  els.tabActions.innerHTML = `
    <div class="rec-list">${recHtml}</div>
    <div class="template-card">
      <div class="template-card-head">
        <h4>Starter Summary Draft</h4>
        <button type="button" class="btn btn-secondary btn-sm" id="copySummaryBtn">Copy draft</button>
      </div>
      <p id="summaryDraftText">${escapeHtml(report.summary_template)}</p>
    </div>
  `;

  document.getElementById("copySummaryBtn")?.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(report.summary_template);
      showToast("Summary draft copied!");
    } catch {
      showToast("Select and copy the text manually.");
    }
  });
}

function renderAtsTab(report) {
  const iconMap = { pass: "✓", warn: "!", fail: "✕" };
  const checksHtml = report.ats.checks
    .map(
      (c) => `
      <div class="check-item">
        <span class="check-icon ${escapeHtml(c.status)}" aria-label="${escapeHtml(c.status)}">${iconMap[c.status] || "•"}</span>
        <div>
          <strong>${escapeHtml(c.label)}</strong>
          <span>${escapeHtml(c.detail)}</span>
        </div>
      </div>`
    )
    .join("");

  const eduJd = report.education.jd_degrees.join(", ") || "Not specified";
  const eduRes = report.education.resume_degrees.join(", ") || "None detected";
  const ranges = report.experience.date_ranges.join(", ") || "No date ranges detected";

  els.tabAts.innerHTML = `
    <div class="ats-layout">
      <div class="check-list">${checksHtml}</div>
      <div>
        <div class="info-card">
          <h4>Experience &amp; Education</h4>
          <div class="info-kv"><span>JD Requirement</span><strong>${report.experience.jd_required_years ? `${report.experience.jd_required_years}+ yrs` : "Not stated"}</strong></div>
          <div class="info-kv"><span>Resume Detected</span><strong>${report.experience.resume_detected_years !== null ? `${report.experience.resume_detected_years} yrs` : "Unknown"}</strong></div>
          <div class="info-kv"><span>Date Ranges</span><strong>${escapeHtml(ranges)}</strong></div>
          <div class="info-kv"><span>JD Education</span><strong>${escapeHtml(eduJd)}</strong></div>
          <div class="info-kv"><span>Resume Education</span><strong>${escapeHtml(eduRes)}</strong></div>
        </div>
        <div class="info-card">
          <h4>Action Verbs Detected (${report.ats.action_verbs_count})</h4>
          <div class="chip-group">
            ${
              report.ats.action_verbs.length
                ? report.ats.action_verbs.map((v) => `<span class="chip chip-bonus">${escapeHtml(v)}</span>`).join("")
                : `<span class="meta-text">Add verbs like led, built, optimized, scaled.</span>`
            }
          </div>
        </div>
      </div>
    </div>
  `;
}

function renderKeywordsTab(report) {
  const rows = report.keywords
    .map((kw) => {
      const statusCls = kw.matched ? "chip-matched" : "chip-missing-req";
      const statusLabel = kw.matched ? "Matched" : "Missing";
      return `
        <tr>
          <td class="kw-term">${escapeHtml(kw.term)}</td>
          <td>${kw.jd_count}</td>
          <td>${kw.resume_count}</td>
          <td><span class="chip ${statusCls}" style="padding:2px 9px;font-size:0.75rem">${statusLabel}</span></td>
        </tr>`;
    })
    .join("");

  els.tabKeywords.innerHTML = `
    <div class="table-wrap">
      <table class="kw-table">
        <thead>
          <tr>
            <th>Top JD Term</th>
            <th>In Job Description</th>
            <th>In Resume</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  `;
}

function highlightText(rawText, matchedTerms, missingTerms) {
  // Build safe single-pass regex from longest terms first.
  const entries = [];
  matchedTerms.forEach((t) => entries.push({ term: t, cls: "hl-hit" }));
  missingTerms.forEach((t) => entries.push({ term: t, cls: "hl-miss" }));

  const unique = new Map();
  entries
    .filter((e) => e.term && e.term.length >= 2)
    .sort((a, b) => b.term.length - a.term.length)
    .forEach((e) => {
      const key = e.term.toLowerCase();
      if (!unique.has(key)) unique.set(key, e);
    });

  if (!unique.size) return escapeHtml(rawText);

  const ordered = [...unique.values()];
  const pattern = new RegExp(
    `(?<![A-Za-z0-9_])(${ordered.map((e) => escapeRegex(e.term)).join("|")})(?![A-Za-z0-9_+#])`,
    "gi"
  );

  let html = "";
  let lastIndex = 0;
  for (const match of rawText.matchAll(pattern)) {
    const idx = match.index ?? 0;
    html += escapeHtml(rawText.slice(lastIndex, idx));
    const info = unique.get(match[0].toLowerCase());
    html += `<mark class="${info ? info.cls : "hl-hit"}">${escapeHtml(match[0])}</mark>`;
    lastIndex = idx + match[0].length;
  }
  html += escapeHtml(rawText.slice(lastIndex));
  return html;
}

function renderHighlightTab(report, resumeText, jdText) {
  const matched = [
    ...report.skills.matched.map((s) => s.name),
    ...report.keywords.filter((k) => k.matched).map((k) => k.term),
  ];
  const missing = report.skills.missing.map((s) => s.name);

  els.tabHighlight.innerHTML = `
    <div class="hl-legend">
      <span><span class="hl-swatch hit"></span>Matched skills &amp; keywords</span>
      <span><span class="hl-swatch miss"></span>Missing JD skills (shown in Job Description)</span>
    </div>
    <div class="hl-grid">
      <div class="hl-pane">
        <div class="hl-pane-head">Your Resume</div>
        <div class="hl-body">${highlightText(resumeText, matched, [])}</div>
      </div>
      <div class="hl-pane">
        <div class="hl-pane-head">Job Description</div>
        <div class="hl-body">${highlightText(jdText, matched, missing)}</div>
      </div>
    </div>
  `;
}

// Exports
function downloadFile(filename, content, mimeType) {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function reportToMarkdown(r) {
  const reqMiss = r.skills.missing.filter((s) => s.priority === "required").map((s) => s.name);
  const prefMiss = r.skills.missing.filter((s) => s.priority === "preferred").map((s) => s.name);
  const matched = r.skills.matched.map((s) => s.name);

  return [
    `# Resume Match Report`,
    ``,
    `- **Overall Score:** ${r.overall_score}/100 (Grade ${r.grade} — ${r.verdict})`,
    `- **Skills Match:** ${r.scores.skills}% (${r.skills.total_matched}/${r.skills.total_jd_skills})`,
    `- **Keyword Alignment:** ${r.scores.keywords}% (Cosine: ${r.similarity.cosine}%)`,
    `- **Experience Fit:** ${r.scores.experience}% (${r.experience.status})`,
    `- **ATS Quality:** ${r.scores.ats_quality}%`,
    `- **Analyzed:** ${r.analyzed_at}`,
    ``,
    `## Matched Skills`,
    matched.length ? matched.map((s) => `- ${s}`).join("\n") : "_None detected_",
    ``,
    `## Missing Required Skills`,
    reqMiss.length ? reqMiss.map((s) => `- ${s}`).join("\n") : "_None_",
    ``,
    `## Missing Preferred Skills`,
    prefMiss.length ? prefMiss.map((s) => `- ${s}`).join("\n") : "_None_",
    ``,
    `## Prioritized Recommendations`,
    ...r.recommendations.map(
      (rec) => `- **[${rec.priority.toUpperCase()}] ${rec.title}** (${rec.impact}): ${rec.action}`
    ),
    ``,
    `## Starter Summary Draft`,
    `> ${r.summary_template}`,
    ``,
  ].join("\n");
}

// Run Analysis
async function runAnalysis() {
  hideAlert();
  const resumeText = els.resumeInput.value.trim();
  const jdText = els.jdInput.value.trim();

  if (resumeText.length < 20 || jdText.length < 20) {
    showAlert("Please paste at least 20 characters in both the Resume and Job Description fields (or load a sample).");
    return;
  }

  if (window.location.protocol === "file:") {
    showAlert("Please start the local server with `python3 server.py` and open http://127.0.0.1:8000.");
    return;
  }

  const spinner = els.analyzeBtn.querySelector(".btn-spinner");
  const icon = els.analyzeBtn.querySelector(".btn-icon-lead");
  els.analyzeBtn.disabled = true;
  spinner.classList.remove("hidden");
  icon.classList.add("hidden");
  els.analyzeBtnLabel.textContent = "Analyzing…";

  try {
    const resp = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ resume_text: resumeText, job_description: jdText }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || "Analysis failed.");
    }

    state.report = data;
    state.resumeText = resumeText;
    state.jdText = jdText;
    renderReport(data, resumeText, jdText);
    addToHistory(data, resumeText, jdText);
    els.resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showAlert(err.message || "Unable to reach the local analyzer server.");
  } finally {
    els.analyzeBtn.disabled = false;
    spinner.classList.add("hidden");
    icon.classList.remove("hidden");
    els.analyzeBtnLabel.textContent = "Analyze Match";
  }
}

// Event Wiring
initTheme();
updateHistoryBadge();
updateInputMeta();

els.themeToggle.addEventListener("click", toggleTheme);

els.sampleSelect.addEventListener("change", (e) => {
  const key = e.target.value;
  if (!key || !SAMPLE_PAIRS[key]) return;
  const pair = SAMPLE_PAIRS[key];
  els.resumeInput.value = pair.resume;
  els.jdInput.value = pair.jd;
  els.resumeUploadNote.textContent = `Sample: ${pair.label}`;
  els.jdUploadNote.textContent = `Sample: ${pair.label}`;
  updateInputMeta();
  hideAlert();
  e.target.value = "";
  showToast(`Loaded ${pair.label} sample`);
});

els.resumeInput.addEventListener("input", updateInputMeta);
els.jdInput.addEventListener("input", updateInputMeta);

els.resumeFile.addEventListener("change", (e) => handleFileUpload(e.target.files?.[0], "resume"));
els.jdFile.addEventListener("change", (e) => handleFileUpload(e.target.files?.[0], "jd"));

setupDropzone(document.querySelector('[data-dropzone="resume"]'), "resume");
setupDropzone(document.querySelector('[data-dropzone="jd"]'), "jd");

els.clearResumeBtn.addEventListener("click", () => {
  els.resumeInput.value = "";
  els.resumeUploadNote.textContent = "";
  els.resumeFile.value = "";
  updateInputMeta();
});

els.clearJdBtn.addEventListener("click", () => {
  els.jdInput.value = "";
  els.jdUploadNote.textContent = "";
  els.jdFile.value = "";
  updateInputMeta();
});

els.swapBtn.addEventListener("click", () => {
  const tmp = els.resumeInput.value;
  els.resumeInput.value = els.jdInput.value;
  els.jdInput.value = tmp;
  updateInputMeta();
  showToast("Swapped resume and job description");
});

els.analyzeBtn.addEventListener("click", runAnalysis);

document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    runAnalysis();
  } else if (e.key === "Escape" && !els.historyDrawer.classList.contains("hidden")) {
    closeHistoryDrawer();
  }
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => setActiveTab(btn.dataset.tab));
});

els.historyBtn.addEventListener("click", openHistoryDrawer);
els.closeHistoryBtn.addEventListener("click", closeHistoryDrawer);
els.historyBackdrop.addEventListener("click", closeHistoryDrawer);
els.clearHistoryBtn.addEventListener("click", () => {
  saveHistory([]);
  renderHistoryDrawer();
  showToast("History cleared");
});

els.exportMdBtn.addEventListener("click", () => {
  if (!state.report) return;
  downloadFile("resume-match-report.md", reportToMarkdown(state.report), "text/markdown;charset=utf-8");
  showToast("Exported Markdown report");
});

els.exportJsonBtn.addEventListener("click", () => {
  if (!state.report) return;
  downloadFile("resume-match-report.json", JSON.stringify(state.report, null, 2), "application/json;charset=utf-8");
  showToast("Exported JSON report");
});

els.printBtn.addEventListener("click", () => {
  if (!state.report) return;
  window.print();
});
