const STORAGE_CUSTOM_DIRS = "kinetic_studio_custom_dirs_v1";

const state = {
  templates: {},
  palettes: {},
  agents: [],
  outputDirs: [],
  variety: null,
  settings: {},
  aistudioVoices: [],
  elevenlabsVoices: [],
  selectedTemplate: "auto",
  ratio: "9:16",
  agent: null,
  voiceMode: "file",
  ttsProvider: "elevenlabs",
  ttsVoicesSelected: { elevenlabs: "", aistudio: "Kore" },
  fileUpload: null,
  scriptUpload: null,
  audioDurationBrowser: 0,
  outputDir: "",
  videoFormat: "mp4",
  rightPane: "chat",
  chatMessages: [],
  chatBusy: false,
  ttsGenerating: false,
  settingsClearEleven: false,
  settingsClearGemini: false,
  settingsDefaultProvider: "elevenlabs",
  jobId: null,
  jobRunning: false,
  eventSource: null,
  clockTimer: null,
  jobStartedAt: 0,
  estTotalSec: 100,
};

const el = {
  historyNote: document.getElementById("historyNote"),
  openSettingsBtn: document.getElementById("openSettingsBtn"),
  apiKeyDot: document.getElementById("apiKeyDot"),
  templateSelect: document.getElementById("templateSelect"),
  templateWorldMeta: document.getElementById("templateWorldMeta"),
  templateSwatches: document.getElementById("templateSwatches"),
  templateDesc: document.getElementById("templateDesc"),

  voiceModeSeg: document.getElementById("voiceModeSeg"),
  voiceFilePane: document.getElementById("voiceFilePane"),
  voiceScriptPane: document.getElementById("voiceScriptPane"),
  dropzone: document.getElementById("dropzone"),
  voiceInput: document.getElementById("voiceInput"),
  dropEmpty: document.getElementById("dropEmpty"),
  dropFilled: document.getElementById("dropFilled"),
  audioFilename: document.getElementById("audioFilename"),
  voiceMeta: document.getElementById("voiceMeta"),
  audioPreview: document.getElementById("audioPreview"),
  removeAudioBtn: document.getElementById("removeAudioBtn"),

  ttsProviderSeg: document.getElementById("ttsProviderSeg"),
  ttsVoiceSelect: document.getElementById("ttsVoiceSelect"),
  refreshVoicesBtn: document.getElementById("refreshVoicesBtn"),
  ttsKeyStatus: document.getElementById("ttsKeyStatus"),
  ttsScriptSlot: document.getElementById("ttsScriptSlot"),
  generateTtsBtn: document.getElementById("generateTtsBtn"),
  ttsPreviewWrap: document.getElementById("ttsPreviewWrap"),
  ttsAudioName: document.getElementById("ttsAudioName"),
  ttsAudioMeta: document.getElementById("ttsAudioMeta"),
  ttsAudioPreview: document.getElementById("ttsAudioPreview"),

  videoNameInput: document.getElementById("videoNameInput"),
  videoFormatSelect: document.getElementById("videoFormatSelect"),
  outputDirSelect: document.getElementById("outputDirSelect"),
  browseDirBtn: document.getElementById("browseDirBtn"),
  outputDestCaption: document.getElementById("outputDestCaption"),
  scriptSlot: document.getElementById("scriptSlot"),
  scriptGroup: document.getElementById("scriptGroup"),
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
  rightTabSeg: document.getElementById("rightTabSeg"),
  liveDot: document.getElementById("liveDot"),
  clockElapsed: document.getElementById("clockElapsed"),
  clockRemaining: document.getElementById("clockRemaining"),

  chatPane: document.getElementById("chatPane"),
  chatBackendLabel: document.getElementById("chatBackendLabel"),
  chatTtsSeg: document.getElementById("chatTtsSeg"),
  clearChatBtn: document.getElementById("clearChatBtn"),
  chatMessages: document.getElementById("chatMessages"),
  chatInput: document.getElementById("chatInput"),
  chatGenVoiceBtn: document.getElementById("chatGenVoiceBtn"),
  chatSendBtn: document.getElementById("chatSendBtn"),

  terminalPane: document.getElementById("terminalPane"),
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

  settingsModal: document.getElementById("settingsModal"),
  closeSettingsBtn: document.getElementById("closeSettingsBtn"),
  cancelSettingsBtn: document.getElementById("cancelSettingsBtn"),
  saveSettingsBtn: document.getElementById("saveSettingsBtn"),
  elevenStatusPill: document.getElementById("elevenStatusPill"),
  setElevenKey: document.getElementById("setElevenKey"),
  clearElevenBtn: document.getElementById("clearElevenBtn"),
  setElevenVoice: document.getElementById("setElevenVoice"),
  setElevenModel: document.getElementById("setElevenModel"),
  geminiStatusPill: document.getElementById("geminiStatusPill"),
  setGeminiKey: document.getElementById("setGeminiKey"),
  clearGeminiBtn: document.getElementById("clearGeminiBtn"),
  setGeminiVoice: document.getElementById("setGeminiVoice"),
  setGeminiTtsModel: document.getElementById("setGeminiTtsModel"),
  setGeminiChatModel: document.getElementById("setGeminiChatModel"),
  setDefaultProviderSeg: document.getElementById("setDefaultProviderSeg"),
  settingsFeedback: document.getElementById("settingsFeedback"),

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

function isProviderConfigured(provider) {
  if (provider === "elevenlabs") return Boolean(state.settings?.elevenlabs_configured);
  if (provider === "aistudio") return Boolean(state.settings?.gemini_configured);
  return false;
}

function getSelectedTtsVoice() {
  return el.ttsVoiceSelect.value || state.ttsVoicesSelected[state.ttsProvider] || "";
}

function scriptUploadMatchesCurrent() {
  if (!state.scriptUpload?.upload_id) return false;
  return (
    state.scriptUpload.text === el.scriptInput.value.trim() &&
    state.scriptUpload.provider === state.ttsProvider &&
    state.scriptUpload.voice_id === getSelectedTtsVoice()
  );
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

function setRightPane(pane) {
  state.rightPane = pane === "terminal" ? "terminal" : "chat";
  el.chatPane.hidden = state.rightPane !== "chat";
  el.terminalPane.hidden = state.rightPane !== "terminal";
  el.rightTabSeg.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.pane === state.rightPane);
  });
}

function setVoiceMode(mode) {
  state.voiceMode = mode === "script" ? "script" : "file";
  const isScript = state.voiceMode === "script";
  el.voiceFilePane.hidden = isScript;
  el.voiceScriptPane.hidden = !isScript;
  el.scriptSlot.hidden = isScript;
  (isScript ? el.ttsScriptSlot : el.scriptSlot).appendChild(el.scriptGroup);
  el.voiceModeSeg.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.voiceMode === state.voiceMode);
  });
  validateAll();
}

function setTtsProvider(provider) {
  state.ttsProvider = provider === "aistudio" ? "aistudio" : "elevenlabs";
  el.ttsProviderSeg.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.provider === state.ttsProvider);
  });
  el.chatTtsSeg.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.provider === state.ttsProvider);
  });
  renderTtsVoices();
  updateTtsStatusUI();
  validateAll();
}

function renderTtsVoices() {
  const list = state.ttsProvider === "aistudio" ? state.aistudioVoices : state.elevenlabsVoices;
  const preferred =
    state.ttsVoicesSelected[state.ttsProvider] ||
    (state.ttsProvider === "aistudio" ? state.settings?.gemini_tts_voice : state.settings?.elevenlabs_voice_id) ||
    list[0]?.id ||
    "";

  el.ttsVoiceSelect.innerHTML = "";
  list.forEach((v) => {
    const note = v.tone || v.accent || v.category || "";
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = note ? `${v.name} (${note})` : v.name;
    el.ttsVoiceSelect.appendChild(opt);
  });

  if (preferred && !list.some((v) => v.id === preferred)) {
    const opt = document.createElement("option");
    opt.value = preferred;
    opt.textContent = `Custom (${preferred})`;
    el.ttsVoiceSelect.appendChild(opt);
  }
  el.ttsVoiceSelect.value = preferred || list[0]?.id || "";
  state.ttsVoicesSelected[state.ttsProvider] = el.ttsVoiceSelect.value;
  el.refreshVoicesBtn.hidden = state.ttsProvider !== "elevenlabs";
}

function updateTtsStatusUI() {
  const ok = isProviderConfigured(state.ttsProvider);
  const label = state.ttsProvider === "elevenlabs" ? "ElevenLabs" : "Google AI Studio";
  const anyReady = isProviderConfigured("elevenlabs") || isProviderConfigured("aistudio");
  el.apiKeyDot.classList.toggle("ready", anyReady);

  if (ok) {
    el.ttsKeyStatus.className = "tts-status ok";
    if (scriptUploadMatchesCurrent()) {
      el.ttsKeyStatus.textContent = `${label} voiceover ready`;
    } else if (state.scriptUpload?.upload_id) {
      el.ttsKeyStatus.textContent = `${label} ready · Script/voice changed (click Generate or Start)`;
    } else {
      el.ttsKeyStatus.textContent = `${label} API ready`;
    }
  } else {
    el.ttsKeyStatus.className = "tts-status warn";
    el.ttsKeyStatus.textContent = `${label} API key missing — click to configure`;
  }

  const chatModel = state.settings?.gemini_chat_model || "gemini-2.5-flash";
  const availAgent = state.agents.find((a) => a.available);
  if (state.settings?.gemini_configured) {
    el.chatBackendLabel.textContent = `Chat: Google AI Studio (${chatModel})`;
  } else if (availAgent) {
    el.chatBackendLabel.textContent = `Chat: ${availAgent.name} CLI (or add AI Studio key in Settings)`;
  } else {
    el.chatBackendLabel.textContent = "Chat: Add Google AI Studio key in API Settings";
  }

  const scriptReady = el.scriptInput.value.trim().split(/\s+/).filter(Boolean).length >= 1;
  el.generateTtsBtn.disabled = state.ttsGenerating || !ok || !scriptReady;
  el.generateTtsBtn.textContent = state.ttsGenerating ? "Generating…" : "Generate Voiceover";
  el.chatGenVoiceBtn.disabled = state.ttsGenerating || state.chatBusy;
}

async function refreshElevenLabsVoices(quiet = false) {
  try {
    const res = await fetch("/api/voices?provider=elevenlabs");
    const data = await res.json();
    if (Array.isArray(data.voices) && data.voices.length > 0) {
      state.elevenlabsVoices = data.voices;
      if (state.ttsProvider === "elevenlabs") renderTtsVoices();
    }
    if (!quiet && data.warning) {
      addTerminalLine(0, "stderr", `ElevenLabs voice list fallback: ${data.warning}`);
    }
  } catch (_) {}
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
  let audioDur = 0;
  if (state.voiceMode === "file") {
    audioDur = state.fileUpload?.duration_sec || state.audioDurationBrowser || 0;
  } else if (scriptUploadMatchesCurrent()) {
    audioDur = state.scriptUpload?.duration_sec || 0;
  }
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
  if (state.voiceMode === "file") {
    if (!state.fileUpload?.upload_id) missing.push("voiceover file");
  } else {
    const provLabel = state.ttsProvider === "elevenlabs" ? "ElevenLabs" : "Google AI Studio";
    if (!scriptUploadMatchesCurrent() && !isProviderConfigured(state.ttsProvider)) {
      missing.push(`${provLabel} API key in Settings`);
    }
  }
  if (!cleanName) missing.push("video name");
  if (!state.outputDir) missing.push("output directory");
  if (words < 3) missing.push("script");
  if (!el.guidanceInput.value.trim()) missing.push("guidance");
  if (!agentObj || !agentObj.available) missing.push("available AI agent");

  if (missing.length === 0) {
    const voiceTag =
      state.voiceMode === "file"
        ? "attached audio"
        : state.ttsProvider === "elevenlabs"
        ? "ElevenLabs TTS"
        : "Google AI Studio TTS";
    el.validationNote.textContent = `Ready to produce ${cleanName}.${state.videoFormat} (${agentObj.name} · ${voiceTag}).`;
    el.validationNote.classList.add("ready");
  } else {
    el.validationNote.textContent = `Required: ${missing.join(", ")}.`;
    el.validationNote.classList.remove("ready");
  }

  el.startBtn.disabled = missing.length > 0 || state.jobRunning;
  el.startBtn.textContent = state.jobRunning ? "Producing…" : "Start Production";
  updateOutputPreview();
  updateEstimate();
  updateTtsStatusUI();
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
    state.fileUpload = data;
    const dur = data.duration_sec ? `${data.duration_sec.toFixed(1)}s` : `${(state.audioDurationBrowser || 0).toFixed(1)}s`;
    const mb = (data.size_bytes / (1024 * 1024)).toFixed(2);
    el.voiceMeta.textContent = `${dur} · ${mb} MB`;
    addTerminalLine(0, "info", `Voiceover ready: ${data.filename} (${dur}, ${mb} MB)`);
  } catch (err) {
    state.fileUpload = null;
    el.voiceMeta.textContent = `Error: ${err.message}`;
    addTerminalLine(0, "stderr", `Voiceover upload error: ${err.message}`);
  } finally {
    validateAll();
  }
}

async function generateVoiceoverFromText(text, opts = {}) {
  const cleanText = (text || "").trim();
  if (!cleanText) {
    throw new Error("Write or apply a narration script before generating voiceover.");
  }
  const provider = opts.provider || state.ttsProvider;
  const voiceId = opts.voiceId || getSelectedTtsVoice();

  state.ttsGenerating = true;
  updateTtsStatusUI();
  try {
    const res = await fetch("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: cleanText,
        provider,
        voice_id: voiceId,
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Voice synthesis failed");

    state.scriptUpload = {
      ...data,
      text: cleanText,
      provider,
      voice_id: data.voice_id || voiceId,
    };

    const provLabel = provider === "elevenlabs" ? "ElevenLabs" : "Google AI Studio";
    const dur = data.duration_sec ? `${data.duration_sec.toFixed(1)}s` : "ready";
    el.ttsAudioName.textContent = `${provLabel} · ${data.filename}`;
    el.ttsAudioMeta.textContent = `${dur}${data.cached ? " · cached" : ""}`;
    el.ttsAudioPreview.src = data.audio_url;
    el.ttsPreviewWrap.hidden = false;

    if (opts.syncScript !== false && el.scriptInput.value.trim() !== cleanText) {
      el.scriptInput.value = cleanText;
    }
    if (opts.switchToScriptMode !== false && state.voiceMode !== "script") {
      setVoiceMode("script");
    }
    addTerminalLine(0, "info", `Generated ${provLabel} voiceover: ${data.filename} (${dur})`);
    return state.scriptUpload;
  } finally {
    state.ttsGenerating = false;
    validateAll();
  }
}

/* ---------- STUDIO CHAT RENDER & INTERACTION ---------- */
function stripFencedBlocks(raw) {
  return raw
    .replace(/```(?:script|guidance)\s*\r?\n[\s\S]*?```/gi, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function renderChat() {
  if (state.chatMessages.length === 0) {
    el.chatMessages.innerHTML = `
      <div class="chat-welcome">
        <h3>Plan scripts &amp; generate voiceovers right here</h3>
        <div>Brainstorm hooks, tighten narration pacing, apply scripts/guidance to your brief, and synthesize voiceovers with <strong>ElevenLabs</strong> or <strong>Google AI Studio</strong> before starting full video production.</div>
        <div class="chat-chips">
          <button type="button" class="chat-chip" data-prompt="Write a punchy 40-second explainer script with a strong curiosity hook about why focus drops after lunch, plus visual guidance.">40s Curiosity Hook</button>
          <button type="button" class="chat-chip" data-prompt="Rewrite my current narration script to be tighter, punchier, and more conversational under 45 seconds.">Tighten Current Script</button>
          <button type="button" class="chat-chip" data-prompt="Suggest creative visual metaphors, camera pacing, and scene style transitions for my current script.">Plan Visual Guidance</button>
        </div>
      </div>`;
    el.chatMessages.querySelectorAll(".chat-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        el.chatInput.value = chip.dataset.prompt;
        sendChatMessage();
      });
    });
    return;
  }

  el.chatMessages.innerHTML = "";
  state.chatMessages.forEach((msg, idx) => {
    const wrap = document.createElement("div");
    wrap.className = `chat-msg ${msg.role}`;

    if (msg.role === "assistant" && (msg.model || msg.backend)) {
      const meta = document.createElement("div");
      meta.className = "chat-msg-meta";
      meta.textContent = `${msg.backend === "aistudio" ? "Google AI Studio" : msg.backend} · ${msg.model || ""}`;
      wrap.appendChild(meta);
    }

    const displayText =
      msg.role === "assistant" && (msg.extracted_script || msg.extracted_guidance)
        ? stripFencedBlocks(msg.content)
        : msg.content;
    if (displayText) {
      const body = document.createElement("div");
      body.textContent = displayText;
      wrap.appendChild(body);
    }

    if (msg.extracted_script) {
      const card = document.createElement("div");
      card.className = "chat-code-card";
      card.innerHTML = `<div class="chat-code-label">Proposed Narration Script</div>`;
      const pre = document.createElement("div");
      pre.textContent = msg.extracted_script;
      card.appendChild(pre);
      wrap.appendChild(card);
    }

    if (msg.extracted_guidance) {
      const card = document.createElement("div");
      card.className = "chat-code-card";
      card.innerHTML = `<div class="chat-code-label">Visual Direction Guidance</div>`;
      const pre = document.createElement("div");
      pre.textContent = msg.extracted_guidance;
      card.appendChild(pre);
      wrap.appendChild(card);
    }

    if (msg.role === "assistant" && (msg.extracted_script || msg.extracted_guidance)) {
      const actions = document.createElement("div");
      actions.className = "chat-msg-actions";
      if (msg.extracted_script) {
        const useScriptBtn = document.createElement("button");
        useScriptBtn.type = "button";
        useScriptBtn.className = "chat-act-btn";
        useScriptBtn.textContent = "Use Script";
        useScriptBtn.addEventListener("click", () => {
          el.scriptInput.value = msg.extracted_script;
          validateAll();
        });
        actions.appendChild(useScriptBtn);

        const genBtn = document.createElement("button");
        genBtn.type = "button";
        genBtn.className = "chat-act-btn primary";
        const provLabel = state.ttsProvider === "elevenlabs" ? "ElevenLabs" : "AI Studio";
        genBtn.textContent = `Generate Voiceover (${provLabel})`;
        genBtn.disabled = state.ttsGenerating;
        genBtn.addEventListener("click", async () => {
          genBtn.disabled = true;
          genBtn.textContent = "Generating…";
          try {
            const audio = await generateVoiceoverFromText(msg.extracted_script, {
              syncScript: true,
              switchToScriptMode: true,
            });
            state.chatMessages[idx].audio = audio;
            renderChat();
          } catch (err) {
            state.chatMessages.push({ role: "error", content: `Voiceover error: ${err.message}` });
            renderChat();
          }
        });
        actions.appendChild(genBtn);
      }
      if (msg.extracted_guidance) {
        const useGuideBtn = document.createElement("button");
        useGuideBtn.type = "button";
        useGuideBtn.className = "chat-act-btn";
        useGuideBtn.textContent = "Use Guidance";
        useGuideBtn.addEventListener("click", () => {
          el.guidanceInput.value = msg.extracted_guidance;
          validateAll();
        });
        actions.appendChild(useGuideBtn);
      }
      wrap.appendChild(actions);
    }

    if (msg.audio?.audio_url) {
      const audioBox = document.createElement("div");
      audioBox.className = "chat-audio-card";
      const provName = msg.audio.provider === "elevenlabs" ? "ElevenLabs" : "Google AI Studio";
      const dur = msg.audio.duration_sec ? `${msg.audio.duration_sec.toFixed(1)}s` : "";
      const lbl = document.createElement("span");
      lbl.textContent = `${provName} (${msg.audio.voice_id}) · ${dur} · Synced to brief`;
      const player = document.createElement("audio");
      player.controls = true;
      player.preload = "metadata";
      player.src = msg.audio.audio_url;
      audioBox.appendChild(lbl);
      audioBox.appendChild(player);
      wrap.appendChild(audioBox);
    }

    el.chatMessages.appendChild(wrap);
  });
  el.chatMessages.scrollTop = el.chatMessages.scrollHeight;
}

async function sendChatMessage() {
  if (state.chatBusy) return;
  const text = el.chatInput.value.trim();
  if (!text) return;

  state.chatMessages.push({ role: "user", content: text });
  el.chatInput.value = "";
  state.chatBusy = true;
  el.chatSendBtn.disabled = true;
  el.chatSendBtn.textContent = "Thinking…";
  updateTtsStatusUI();
  renderChat();

  try {
    const history = state.chatMessages
      .filter((m) => m.role === "user" || m.role === "assistant")
      .map((m) => ({ role: m.role, content: m.content }));
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        messages: history,
        agent: state.agent,
        context: {
          template_id: state.selectedTemplate,
          ratio: state.ratio,
          script: el.scriptInput.value.trim(),
          guidance: el.guidanceInput.value.trim(),
        },
      }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Chat request failed");
    state.chatMessages.push({
      role: "assistant",
      content: data.reply,
      backend: data.backend,
      model: data.model,
      extracted_script: data.extracted_script,
      extracted_guidance: data.extracted_guidance,
    });
  } catch (err) {
    state.chatMessages.push({ role: "error", content: err.message });
  } finally {
    state.chatBusy = false;
    el.chatSendBtn.disabled = false;
    el.chatSendBtn.textContent = "Send";
    updateTtsStatusUI();
    renderChat();
  }
}

/* ---------- SETTINGS MODAL ---------- */
function populateSettingsModal() {
  const s = state.settings || {};
  state.settingsClearEleven = false;
  state.settingsClearGemini = false;
  state.settingsDefaultProvider = s.default_tts_provider || "elevenlabs";

  el.setElevenKey.value = "";
  el.setElevenKey.type = "password";
  el.setElevenKey.placeholder = s.elevenlabs_configured
    ? `Saved (${s.elevenlabs_masked}) — leave blank to keep`
    : "xi-api-key";
  el.elevenStatusPill.textContent = s.elevenlabs_configured ? `Ready (${s.elevenlabs_source})` : "Not set";
  el.elevenStatusPill.className = `status-pill ${s.elevenlabs_configured ? "ok" : ""}`;
  el.setElevenVoice.value = s.elevenlabs_voice_id || "JBFqnCBsd6RMkjVDRZzb";
  el.setElevenModel.value = s.elevenlabs_model_id || "eleven_multilingual_v2";

  el.setGeminiKey.value = "";
  el.setGeminiKey.type = "password";
  el.setGeminiKey.placeholder = s.gemini_configured
    ? `Saved (${s.gemini_masked}) — leave blank to keep`
    : "AIza…";
  el.geminiStatusPill.textContent = s.gemini_configured ? `Ready (${s.gemini_source})` : "Not set";
  el.geminiStatusPill.className = `status-pill ${s.gemini_configured ? "ok" : ""}`;

  document.querySelectorAll(".toggle-vis-btn").forEach((b) => (b.textContent = "Show"));

  el.setGeminiVoice.innerHTML = "";
  state.aistudioVoices.forEach((v) => {
    const opt = document.createElement("option");
    opt.value = v.id;
    opt.textContent = `${v.name} — ${v.tone}`;
    el.setGeminiVoice.appendChild(opt);
  });
  el.setGeminiVoice.value = s.gemini_tts_voice || "Kore";
  el.setGeminiTtsModel.value = s.gemini_tts_model || "gemini-2.5-flash-preview-tts";
  el.setGeminiChatModel.value = s.gemini_chat_model || "gemini-2.5-flash";

  el.setDefaultProviderSeg.querySelectorAll(".seg-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.provider === state.settingsDefaultProvider);
  });
  el.settingsFeedback.textContent = "Stored locally in ~/.kinetic-studio/settings.json";
}

function openSettingsModal() {
  populateSettingsModal();
  el.settingsModal.hidden = false;
}

function closeSettingsModal() {
  el.settingsModal.hidden = true;
}

async function saveSettings() {
  el.saveSettingsBtn.disabled = true;
  el.saveSettingsBtn.textContent = "Saving…";
  try {
    const payload = {
      elevenlabs_voice_id: el.setElevenVoice.value.trim(),
      elevenlabs_model_id: el.setElevenModel.value,
      gemini_tts_voice: el.setGeminiVoice.value,
      gemini_tts_model: el.setGeminiTtsModel.value,
      gemini_chat_model: el.setGeminiChatModel.value,
      default_tts_provider: state.settingsDefaultProvider,
      clear_elevenlabs_key: state.settingsClearEleven,
      clear_gemini_key: state.settingsClearGemini,
    };
    if (el.setElevenKey.value.trim()) payload.elevenlabs_api_key = el.setElevenKey.value.trim();
    if (el.setGeminiKey.value.trim()) payload.gemini_api_key = el.setGeminiKey.value.trim();

    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const saved = await res.json();
    if (!res.ok) throw new Error(saved.error || "Failed to save settings");
    state.settings = saved;
    state.ttsVoicesSelected.elevenlabs = saved.elevenlabs_voice_id || state.ttsVoicesSelected.elevenlabs;
    state.ttsVoicesSelected.aistudio = saved.gemini_tts_voice || state.ttsVoicesSelected.aistudio;
    setTtsProvider(saved.default_tts_provider || state.ttsProvider);
    if (saved.elevenlabs_configured) {
      await refreshElevenLabsVoices(true);
    }
    validateAll();
    closeSettingsModal();
  } catch (err) {
    el.settingsFeedback.textContent = `Error: ${err.message}`;
  } finally {
    el.saveSettingsBtn.disabled = false;
    el.saveSettingsBtn.textContent = "Save Settings";
  }
}

/* ---------- JOB PROGRESS & PRODUCTION ---------- */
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
  setRightPane("terminal");
  el.terminalLog.innerHTML = "";
  el.outputPanel.hidden = true;
  el.finalVideo.hidden = true;
  el.downloadLink.hidden = true;
  el.qaThumbs.innerHTML = "";
  el.finalVideo.dataset.src = "";
  el.progressFill.style.width = "5%";
  el.liveDot.hidden = false;

  let uploadId = null;
  if (state.voiceMode === "file") {
    uploadId = state.fileUpload?.upload_id || null;
  } else if (scriptUploadMatchesCurrent()) {
    uploadId = state.scriptUpload.upload_id;
  }

  const payload = {
    template_id: state.selectedTemplate,
    ratio: state.ratio,
    agent: state.agent,
    voice_mode: state.voiceMode,
    tts_provider: state.ttsProvider,
    tts_voice_id: getSelectedTtsVoice(),
    upload_id: uploadId,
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
        el.liveDot.hidden = true;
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
    el.liveDot.hidden = true;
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
  state.settings = data.settings || {};
  state.aistudioVoices = data.aistudio_voices || [];
  state.elevenlabsVoices = data.elevenlabs_voices || [];
  state.ttsProvider = state.settings.default_tts_provider || "elevenlabs";
  state.ttsVoicesSelected.elevenlabs = state.settings.elevenlabs_voice_id || "";
  state.ttsVoicesSelected.aistudio = state.settings.gemini_tts_voice || "Kore";

  const analyzed = state.variety.history_analyzed || 0;
  const avoidTpls = state.variety.avoid_from_recent?.templates || [];
  el.historyNote.textContent =
    analyzed > 0
      ? `Analyzed ${analyzed} prior render${analyzed === 1 ? "" : "s"} — avoiding ${avoidTpls.join(", ") || "recent motifs"}.`
      : "No cached renders yet — fresh canvas ready.";

  renderTemplates();
  renderAgents();
  renderOutputDirs();
  setTtsProvider(state.ttsProvider);
  setVoiceMode("file");
  setRightPane("chat");
  renderChat();
  validateAll();

  if (state.settings.elevenlabs_configured) {
    refreshElevenLabsVoices(true);
  }

  /* Left form events */
  el.templateSelect.addEventListener("change", () => {
    state.selectedTemplate = el.templateSelect.value;
    updateTemplateDetails();
    validateAll();
  });

  el.voiceModeSeg.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      setVoiceMode(btn.dataset.voiceMode);
      if (btn.dataset.voiceMode === "script") el.scriptInput.focus();
    });
  });

  el.ttsProviderSeg.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setTtsProvider(btn.dataset.provider));
  });
  el.chatTtsSeg.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setTtsProvider(btn.dataset.provider));
  });

  el.ttsVoiceSelect.addEventListener("change", () => {
    state.ttsVoicesSelected[state.ttsProvider] = el.ttsVoiceSelect.value;
    validateAll();
  });

  el.refreshVoicesBtn.addEventListener("click", async () => {
    el.refreshVoicesBtn.disabled = true;
    await refreshElevenLabsVoices(false);
    el.refreshVoicesBtn.disabled = false;
  });

  el.ttsKeyStatus.addEventListener("click", () => {
    if (!isProviderConfigured(state.ttsProvider)) openSettingsModal();
  });

  el.generateTtsBtn.addEventListener("click", async () => {
    try {
      await generateVoiceoverFromText(el.scriptInput.value, { syncScript: false, switchToScriptMode: true });
    } catch (err) {
      el.ttsKeyStatus.className = "tts-status warn";
      el.ttsKeyStatus.textContent = err.message;
      addTerminalLine(0, "stderr", err.message);
    }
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
    state.fileUpload = null;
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

  /* Right workspace tabs & chat */
  el.rightTabSeg.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setRightPane(btn.dataset.pane));
  });

  el.chatSendBtn.addEventListener("click", sendChatMessage);
  el.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendChatMessage();
    }
  });
  el.clearChatBtn.addEventListener("click", () => {
    state.chatMessages = [];
    renderChat();
  });

  el.chatGenVoiceBtn.addEventListener("click", async () => {
    const latestExtracted = [...state.chatMessages].reverse().find((m) => m.extracted_script)?.extracted_script;
    const text = el.scriptInput.value.trim() || latestExtracted || "";
    if (!text) {
      state.chatMessages.push({
        role: "error",
        content: "Paste a narration script on the left (or ask Studio Chat to write one) before generating voiceover.",
      });
      renderChat();
      return;
    }
    try {
      const audio = await generateVoiceoverFromText(text, { syncScript: true, switchToScriptMode: true });
      state.chatMessages.push({
        role: "assistant",
        content: `Voiceover generated from script (${text.split(/\s+/).length} words). Synced to your production brief.`,
        backend: state.ttsProvider === "elevenlabs" ? "ElevenLabs" : "Google AI Studio",
        model: audio.model_id,
        audio,
      });
      renderChat();
    } catch (err) {
      state.chatMessages.push({ role: "error", content: `Voiceover error: ${err.message}` });
      renderChat();
    }
  });

  /* Settings Modal */
  el.openSettingsBtn.addEventListener("click", openSettingsModal);
  el.closeSettingsBtn.addEventListener("click", closeSettingsModal);
  el.cancelSettingsBtn.addEventListener("click", closeSettingsModal);
  el.settingsModal.addEventListener("click", (e) => {
    if (e.target === el.settingsModal) closeSettingsModal();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (!el.settingsModal.hidden) closeSettingsModal();
      if (!el.lightbox.hidden) el.lightbox.hidden = true;
    }
  });
  document.querySelectorAll(".toggle-vis-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const inp = document.getElementById(btn.dataset.target);
      if (!inp) return;
      const show = inp.type === "password";
      inp.type = show ? "text" : "password";
      btn.textContent = show ? "Hide" : "Show";
    });
  });
  el.clearElevenBtn.addEventListener("click", () => {
    state.settingsClearEleven = true;
    el.setElevenKey.value = "";
    el.setElevenKey.placeholder = "Key cleared (click Save Settings to apply)";
    el.elevenStatusPill.textContent = "Will clear";
    el.elevenStatusPill.className = "status-pill";
  });
  el.clearGeminiBtn.addEventListener("click", () => {
    state.settingsClearGemini = true;
    el.setGeminiKey.value = "";
    el.setGeminiKey.placeholder = "Key cleared (click Save Settings to apply)";
    el.geminiStatusPill.textContent = "Will clear";
    el.geminiStatusPill.className = "status-pill";
  });
  el.setDefaultProviderSeg.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.settingsDefaultProvider = btn.dataset.provider;
      el.setDefaultProviderSeg.querySelectorAll(".seg-btn").forEach((b) => {
        b.classList.toggle("active", b.dataset.provider === state.settingsDefaultProvider);
      });
    });
  });
  el.saveSettingsBtn.addEventListener("click", saveSettings);

  /* Terminal & Lightbox */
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
