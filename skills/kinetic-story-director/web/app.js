const STORAGE_CUSTOM_DIRS = "kinetic_studio_custom_dirs_v1";

const state = {
  templates: {},
  palettes: {},
  agents: [],
  outputDirs: [],
  variety: null,
  selectedTemplate: "auto",
  ratio: "9:16",
  agent: null,
  upload: null,
  audioDurationBrowser: 0,
  outputDir: "",
  videoFormat: "mp4",
  jobId: null,
  jobRunning: false,
  eventSource: null,
  clockTimer: null,
  jobStartedAt: 0,
  estTotalSec: 100,
};

const el = {
  historyNote: document.getElementById("historyNote"),
  templateSelect: document.getElementById("templateSelect"),
  templateWorldMeta: document.getElementById("templateWorldMeta"),
  templateSwatches: document.getElementById("templateSwatches"),
  templateDesc: document.getElementById("templateDesc"),
  dropzone: document.getElementById("dropzone"),
  voiceInput: document.getElementById("voiceInput"),
  dropEmpty: document.getElementById("dropEmpty"),
  dropFilled: document.getElementById("dropFilled"),
  audioFilename: document.getElementById("audioFilename"),
  voiceMeta: document.getElementById("voiceMeta"),
  audioPreview: document.getElementById("audioPreview"),
  removeAudioBtn: document.getElementById("removeAudioBtn"),
  videoNameInput: document.getElementById("videoNameInput"),
  videoFormatSelect: document.getElementById("videoFormatSelect"),
  outputDirSelect: document.getElementById("outputDirSelect"),
  browseDirBtn: document.getElementById("browseDirBtn"),
  outputDestCaption: document.getElementById("outputDestCaption"),
  scriptInput: document.getElementById("scriptInput"),
  scriptMeta: document.getElementById("scriptMeta"),
  guidanceInput: document.getElementById("guidanceInput"),
  agentBar: document.getElementById("agentBar"),
  agentMeta: document.getElementById("agentMeta"),
  estTotal: document.getElementById("estTotal"),
  estSub: document.getElementById("estSub"),
  validationNote: document.getElementById("validationNote"),
  startBtn: document.getElementById("startBtn"),
  cancelBtn: document.getElementById("cancelBtn"),
  progressFill: document.getElementById("progressFill"),
  jobHeadline: document.getElementById("jobHeadline"),
  phaseText: document.getElementById("phaseText"),
  clockElapsed: document.getElementById("clockElapsed"),
  clockRemaining: document.getElementById("clockRemaining"),
  terminalLog: document.getElementById("terminalLog"),
  autoScrollChk: document.getElementById("autoScrollChk"),
  copyLogBtn: document.getElementById("copyLogBtn"),
  clearLogBtn: document.getElementById("clearLogBtn"),
  outputPanel: document.getElementById("outputPanel"),
  videoNameLabel: document.getElementById("videoNameLabel"),
  noveltyBadge: document.getElementById("noveltyBadge"),
  downloadLink: document.getElementById("downloadLink"),
  finalVideo: document.getElementById("finalVideo"),
  qaThumbs: document.getElementById("qaThumbs"),
  lightbox: document.getElementById("lightbox"),
  lightboxImg: document.getElementById("lightboxImg"),
  lightboxClose: document.getElementById("lightboxClose"),
};

function fmtClock(sec) {
  const s = Math.max(0, Math.round(sec));
  return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
}

function fmtHumanDur(sec) {
  const s = Math.max(1, Math.round(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m > 0 ? `~${m}m ${String(r).padStart(2, "0")}s` : `~${r}s`;
}

function safeFileStem(raw) {
  return (raw || "")
    .trim()
    .replace(/[^A-Za-z0-9._-]+/g, "-")
    .replace(/^[-.]+|[-.]+$/g, "")
    .slice(0, 64);
}

function addTerminalLine(ts, stream, text) {
  const div = document.createElement("div");
  div.className = `log-line ${stream || "stdout"}`;
  const tsSpan = document.createElement("span");
  tsSpan.className = "log-ts";
  tsSpan.textContent = fmtClock(ts || 0);
  div.appendChild(tsSpan);
  div.appendChild(document.createTextNode(text));
  el.terminalLog.appendChild(div);
  if (el.autoScrollChk.checked) {
    el.terminalLog.scrollTop = el.terminalLog.scrollHeight;
  }
}

function updateOutputPreview() {
  const stem = safeFileStem(el.videoNameInput.value) || "video-name";
  const sep = state.outputDir.includes("\\") ? "\\" : "/";
  const dir = state.outputDir.replace(/[\\/]+$/, "");
  el.outputDestCaption.textContent = dir ? `Saves to: ${dir}${sep}${stem}.${state.videoFormat}` : "";
}

function renderOutputDirs(selectPath = null) {
  let saved = [];
  try {
    saved = JSON.parse(localStorage.getItem(STORAGE_CUSTOM_DIRS) || "[]");
  } catch (_) {
    saved = [];
  }

  const merged = [];
  const seen = new Set();
  for (const item of [...state.outputDirs, ...saved.map((p) => ({ label: `Explorer · ${p}`, path: p }))]) {
    if (item.path && !seen.has(item.path)) {
      seen.add(item.path);
      merged.push(item);
    }
  }

  el.outputDirSelect.innerHTML = merged
    .map((d) => `<option value="${d.path.replace(/"/g, "&quot;")}">${d.label}</option>`)
    .join("");

  if (selectPath && seen.has(selectPath)) {
    state.outputDir = selectPath;
  } else if (!state.outputDir || !seen.has(state.outputDir)) {
    state.outputDir = merged[0]?.path || "";
  }
  el.outputDirSelect.value = state.outputDir;
  updateOutputPreview();
}

function addCustomOutputDir(folderPath) {
  let saved = [];
  try {
    saved = JSON.parse(localStorage.getItem(STORAGE_CUSTOM_DIRS) || "[]");
  } catch (_) {
    saved = [];
  }
  const next = [folderPath, ...saved.filter((p) => p !== folderPath)].slice(0, 8);
  try {
    localStorage.setItem(STORAGE_CUSTOM_DIRS, JSON.stringify(next));
  } catch (_) {}
  renderOutputDirs(folderPath);
}

function updateEstimate() {
  const words = el.scriptInput.value.trim().split(/\s+/).filter(Boolean).length;
  const speechSec = (words / 145) * 60;
  const audioDur = state.upload?.duration_sec || state.audioDurationBrowser || 0;
  const effDur = audioDur > 0 ? audioDur : Math.max(8, speechSec || 12);
  const frames = Math.max(120, Math.round(effDur * 30));
  const speed = state.agent === "claude" ? 1.05 : state.agent === "codex" ? 0.95 : 1.0;

  const total =
    4 +
    Math.round((42 + effDur * 1.15) * speed) +
    Math.round(8 + effDur * 0.42) +
    Math.round(frames * 0.16 + 10);
  state.estTotalSec = total;

  el.estTotal.textContent = fmtHumanDur(total);
  const res = state.ratio === "9:16" ? "1080×1920" : "1920×1080";
  el.estSub.textContent = `${res} · ${frames.toLocaleString()} frames`;

  if (audioDur > 0) {
    el.scriptMeta.textContent = `${words} word${words === 1 ? "" : "s"} · ~${speechSec.toFixed(0)}s script vs ${audioDur.toFixed(1)}s audio`;
  } else {
    el.scriptMeta.textContent = `${words} word${words === 1 ? "" : "s"} · ~${speechSec.toFixed(0)}s spoken`;
  }
}

function validateAll() {
  const words = el.scriptInput.value.trim().split(/\s+/).filter(Boolean).length;
  const cleanName = safeFileStem(el.videoNameInput.value);
  const agentObj = state.agents.find((a) => a.id === state.agent);

  const missing = [];
  if (!state.selectedTemplate) missing.push("template");
  if (!state.upload?.upload_id) missing.push("voiceover");
  if (!cleanName) missing.push("video name");
  if (!state.outputDir) missing.push("output directory");
  if (words < 3) missing.push("script");
  if (!el.guidanceInput.value.trim()) missing.push("guidance");
  if (!agentObj || !agentObj.available) missing.push("available AI agent");

  if (missing.length === 0) {
    el.validationNote.textContent = `Ready to produce ${cleanName}.${state.videoFormat} (${agentObj.name}).`;
    el.validationNote.classList.add("ready");
  } else {
    el.validationNote.textContent = `Required: ${missing.join(", ")}.`;
    el.validationNote.classList.remove("ready");
  }

  el.startBtn.disabled = missing.length > 0 || state.jobRunning;
  el.startBtn.textContent = state.jobRunning ? "Producing…" : "Start Production";
  updateOutputPreview();
  updateEstimate();
}

function updateTemplateDetails() {
  const bp = state.variety?.replan_blueprint || {};
  const tid = state.selectedTemplate;
  const isAuto = tid === "auto";
  const resolvedId = isAuto ? (bp.template_id || "editorial-explainer") : tid;
  const tpl = state.templates[resolvedId] || {};
  const palId = isAuto ? (bp.palette_id || tpl.default_palette) : tpl.default_palette;
  const pal = state.palettes[palId] || {};

  el.templateWorldMeta.textContent = `${tpl.opener_style || "multi-style"} opener`;
  el.templateDesc.textContent = isAuto
    ? `Rotates to ${tpl.name || resolvedId} (${bp.stage_world || "studio-clean"}) so this video looks distinct from recent runs.`
    : (tpl.best_for || "");

  el.templateSwatches.innerHTML = [pal.bgDark, pal.bgLight, pal.accent1, pal.accent2]
    .filter(Boolean)
    .map((c) => `<i style="background:${c}"></i>`)
    .join("");
}

function renderTemplates() {
  const avoid = state.variety?.avoid_from_recent || {};
  const cooled = new Set(avoid.templates || []);
  const bp = state.variety?.replan_blueprint || {};

  const opts = [
    `<option value="auto">Auto-Rotate Fresh — ${state.templates[bp.template_id]?.name || bp.template_id || "Recommended"}</option>`,
  ];
  for (const [tid, tpl] of Object.entries(state.templates)) {
    const suffix = cooled.has(tid) ? " (recently used)" : "";
    opts.push(`<option value="${tid}">${tpl.name}${suffix}</option>`);
  }
  el.templateSelect.innerHTML = opts.join("");
  el.templateSelect.value = state.selectedTemplate;
  updateTemplateDetails();
}

function renderAgents() {
  if (!state.agent) {
    const first = state.agents.find((a) => a.available);
    if (first) state.agent = first.id;
  }
  el.agentBar.innerHTML = state.agents
    .map((a) => {
      const active = state.agent === a.id ? "active" : "";
      const title = a.available ? a.tagline : `${a.name} not found on PATH`;
      return `<button type="button" class="seg-btn ${active}" data-agent="${a.id}" title="${title}" ${a.available ? "" : "disabled"}>${a.name}</button>`;
    })
    .join("");

  const readyCount = state.agents.filter((a) => a.available).length;
  el.agentMeta.textContent = `${readyCount} of ${state.agents.length} installed`;

  el.agentBar.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.agent = btn.dataset.agent;
      renderAgents();
      validateAll();
    });
  });
}

async function handleAudioFile(file) {
  if (!file) return;
  el.voiceMeta.textContent = "Uploading…";
  el.dropEmpty.hidden = true;
  el.dropFilled.hidden = false;
  el.dropzone.classList.add("has-file");
  el.audioFilename.textContent = file.name;

  el.audioPreview.src = URL.createObjectURL(file);
  el.audioPreview.onloadedmetadata = () => {
    if (Number.isFinite(el.audioPreview.duration)) {
      state.audioDurationBrowser = el.audioPreview.duration;
      validateAll();
    }
  };

  try {
    const res = await fetch("/api/voiceover", {
      method: "POST",
      headers: {
        "Content-Type": "application/octet-stream",
        "X-Filename": encodeURIComponent(file.name),
      },
      body: file,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Upload failed");
    state.upload = data;
    const dur = data.duration_sec ? `${data.duration_sec.toFixed(1)}s` : `${(state.audioDurationBrowser || 0).toFixed(1)}s`;
    const mb = (data.size_bytes / (1024 * 1024)).toFixed(2);
    el.voiceMeta.textContent = `${dur} · ${mb} MB`;
    addTerminalLine(0, "info", `Voiceover ready: ${data.filename} (${dur}, ${mb} MB)`);
  } catch (err) {
    state.upload = null;
    el.voiceMeta.textContent = `Error: ${err.message}`;
    addTerminalLine(0, "stderr", `Voiceover upload error: ${err.message}`);
  } finally {
    validateAll();
  }
}

function updateProgress(phase, status) {
  const pctMap = { scaffold: 12, agent: 42, voice: 62, audit: 70, qa: 84, render: 94, done: 100 };
  const labelMap = {
    scaffold: "Analyzing past plans & scaffolding project",
    agent: "Agent writing beats & custom animation code",
    voice: "Aligning voiceover timestamps & SFX",
    audit: "Running anti-robotic novelty audit",
    qa: "Capturing storyboard & motion QA gates",
    render: "Rendering final video export",
    done: "Finished",
  };
  const pct = status === "completed" ? 100 : (pctMap[phase] || 8);
  el.progressFill.style.width = `${pct}%`;
  if (status === "running") {
    el.phaseText.textContent = labelMap[phase] || phase;
  } else if (status === "completed") {
    el.phaseText.textContent = "Render and technical QA passed";
  }
}

function renderDeliverables(snap) {
  const arts = snap.artifacts || {};
  const hasAny = arts.video_url || arts.storyboard_url || arts.motion_grid_url;
  if (!hasAny) return;
  el.outputPanel.hidden = false;

  if (typeof arts.novelty_score === "number") {
    el.noveltyBadge.textContent = `Novelty ${arts.novelty_score}/100`;
  }
  if (arts.video_url && el.finalVideo.dataset.src !== arts.video_url) {
    el.finalVideo.dataset.src = arts.video_url;
    const fmt = (arts.output_format || state.videoFormat || "mp4").toUpperCase();
    el.downloadLink.href = arts.video_url;
    el.downloadLink.download = arts.video_name || `export.${fmt.toLowerCase()}`;
    el.downloadLink.textContent = `Download ${fmt}`;
    el.downloadLink.hidden = false;
    el.videoNameLabel.textContent = arts.saved_path ? `Saved: ${arts.saved_path}` : (arts.video_name || "Output");

    if (fmt === "GIF") {
      el.finalVideo.hidden = true;
    } else {
      el.finalVideo.src = arts.video_url;
      el.finalVideo.hidden = false;
    }
  } else if (arts.saved_path) {
    el.videoNameLabel.textContent = `Saved: ${arts.saved_path}`;
  }

  const thumbs = [];
  if (arts.storyboard_url) {
    thumbs.push(`<div class="qa-card" data-full="${arts.storyboard_url}"><img src="${arts.storyboard_url}" alt="Storyboard" /><span>Storyboard Stills</span></div>`);
  }
  if (arts.motion_grid_url) {
    thumbs.push(`<div class="qa-card" data-full="${arts.motion_grid_url}"><img src="${arts.motion_grid_url}" alt="Motion Grid" /><span>Motion Flipbook</span></div>`);
  }
  el.qaThumbs.innerHTML = thumbs.join("");
  el.qaThumbs.querySelectorAll(".qa-card").forEach((card) => {
    card.addEventListener("click", () => {
      el.lightboxImg.src = card.dataset.full;
      el.lightbox.hidden = false;
    });
  });
}

function stopClocks() {
  if (state.clockTimer) {
    clearInterval(state.clockTimer);
    state.clockTimer = null;
  }
}

async function startProduction() {
  if (state.jobRunning) return;
  el.terminalLog.innerHTML = "";
  el.outputPanel.hidden = true;
  el.finalVideo.hidden = true;
  el.downloadLink.hidden = true;
  el.qaThumbs.innerHTML = "";
  el.finalVideo.dataset.src = "";
  el.progressFill.style.width = "5%";

  const payload = {
    template_id: state.selectedTemplate,
    ratio: state.ratio,
    agent: state.agent,
    upload_id: state.upload?.upload_id,
    video_name: safeFileStem(el.videoNameInput.value),
    video_format: state.videoFormat,
    output_dir: state.outputDir,
    script: el.scriptInput.value.trim(),
    guidance: el.guidanceInput.value.trim(),
  };

  state.jobRunning = true;
  el.cancelBtn.hidden = false;
  validateAll();

  try {
    const res = await fetch("/api/jobs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const job = await res.json();
    if (!res.ok) throw new Error(job.error || "Failed to start production");

    state.jobId = job.id;
    state.jobStartedAt = Date.now();
    el.jobHeadline.textContent = `Running · ${payload.video_name}.${payload.video_format}`;

    stopClocks();
    state.clockTimer = setInterval(() => {
      const elapsed = (Date.now() - state.jobStartedAt) / 1000;
      const rem = Math.max(0, state.estTotalSec - elapsed);
      el.clockElapsed.textContent = fmtClock(elapsed);
      el.clockRemaining.textContent = rem > 0 ? `~${fmtClock(rem)}` : "finishing…";
    }, 500);

    if (state.eventSource) state.eventSource.close();
    const es = new EventSource(`/api/jobs/${job.id}/events`);
    state.eventSource = es;

    es.addEventListener("log", (ev) => {
      const msg = JSON.parse(ev.data);
      addTerminalLine(msg.ts, msg.stream, msg.text);
    });

    es.addEventListener("state", (ev) => {
      const snap = JSON.parse(ev.data);
      updateProgress(snap.phase, snap.status);
      renderDeliverables(snap);

      if (["completed", "failed", "cancelled"].includes(snap.status)) {
        state.jobRunning = false;
        el.cancelBtn.hidden = true;
        stopClocks();
        el.clockElapsed.textContent = fmtClock(snap.elapsed_sec || 0);
        el.clockRemaining.textContent = snap.status === "completed" ? "00:00" : snap.status;
        el.jobHeadline.textContent =
          snap.status === "completed"
            ? `Completed · ${snap.artifacts?.video_name || snap.slug}`
            : `Stopped (${snap.status}, exit ${snap.exit_code ?? "-"})`;
        es.close();
        validateAll();
      }
    });
  } catch (err) {
    state.jobRunning = false;
    el.cancelBtn.hidden = true;
    stopClocks();
    el.progressFill.style.width = "0%";
    el.jobHeadline.textContent = "Error";
    el.phaseText.textContent = err.message;
    addTerminalLine(0, "stderr", err.message);
    validateAll();
  }
}

async function init() {
  const res = await fetch("/api/bootstrap");
  const data = await res.json();
  state.templates = data.templates || {};
  state.palettes = data.palettes || {};
  state.agents = data.agents || [];
  state.outputDirs = data.output_dirs || [];
  state.variety = data.variety_analysis || {};

  const analyzed = state.variety.history_analyzed || 0;
  const avoidTpls = state.variety.avoid_from_recent?.templates || [];
  el.historyNote.textContent =
    analyzed > 0
      ? `Analyzed ${analyzed} prior render${analyzed === 1 ? "" : "s"} — avoiding ${avoidTpls.join(", ") || "recent motifs"}.`
      : "No cached renders yet — fresh canvas ready.";

  renderTemplates();
  renderAgents();
  renderOutputDirs();
  validateAll();

  el.templateSelect.addEventListener("change", () => {
    state.selectedTemplate = el.templateSelect.value;
    updateTemplateDetails();
    validateAll();
  });

  el.videoNameInput.addEventListener("input", validateAll);
  el.videoFormatSelect.addEventListener("change", () => {
    state.videoFormat = el.videoFormatSelect.value;
    validateAll();
  });
  el.outputDirSelect.addEventListener("change", () => {
    state.outputDir = el.outputDirSelect.value;
    validateAll();
  });

  el.browseDirBtn.addEventListener("click", async () => {
    el.browseDirBtn.disabled = true;
    el.browseDirBtn.textContent = "Opening Explorer…";
    try {
      const r = await fetch("/api/browse-dir", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_dir: state.outputDir }),
      });
      const out = await r.json();
      if (out.selected) {
        addCustomOutputDir(out.selected);
        validateAll();
      }
    } finally {
      el.browseDirBtn.disabled = false;
      el.browseDirBtn.textContent = "Browse Explorer…";
    }
  });

  document.querySelectorAll(".ratio-seg .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".ratio-seg .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.ratio = btn.dataset.ratio;
      validateAll();
    });
  });

  el.voiceInput.addEventListener("change", (e) => {
    if (e.target.files?.[0]) handleAudioFile(e.target.files[0]);
  });
  el.dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    el.dropzone.classList.add("dragover");
  });
  el.dropzone.addEventListener("dragleave", () => el.dropzone.classList.remove("dragover"));
  el.dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    el.dropzone.classList.remove("dragover");
    if (e.dataTransfer?.files?.[0]) handleAudioFile(e.dataTransfer.files[0]);
  });
  el.removeAudioBtn.addEventListener("click", (e) => {
    e.preventDefault();
    e.stopPropagation();
    state.upload = null;
    state.audioDurationBrowser = 0;
    el.voiceInput.value = "";
    el.audioPreview.removeAttribute("src");
    el.dropFilled.hidden = true;
    el.dropEmpty.hidden = false;
    el.dropzone.classList.remove("has-file");
    el.voiceMeta.textContent = "MP3, WAV, M4A, OGG";
    el.voiceInput.click();
    validateAll();
  });

  el.scriptInput.addEventListener("input", validateAll);
  el.guidanceInput.addEventListener("input", validateAll);
  el.startBtn.addEventListener("click", startProduction);
  el.cancelBtn.addEventListener("click", async () => {
    if (!state.jobId) return;
    await fetch(`/api/jobs/${state.jobId}/cancel`, { method: "POST" });
  });

  el.copyLogBtn.addEventListener("click", () => {
    navigator.clipboard?.writeText(el.terminalLog.innerText || "");
  });
  el.clearLogBtn.addEventListener("click", () => {
    el.terminalLog.innerHTML = "";
  });
  el.lightboxClose.addEventListener("click", () => (el.lightbox.hidden = true));
  el.lightbox.addEventListener("click", (e) => {
    if (e.target === el.lightbox) el.lightbox.hidden = true;
  });
}

init();
