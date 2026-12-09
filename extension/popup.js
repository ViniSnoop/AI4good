const badge = document.getElementById("engine-badge");
const toggleEnabled = document.getElementById("toggle-enabled");
const toggleAutoscan = document.getElementById("toggle-autoscan");
const toggleOcr = document.getElementById("toggle-ocr");
const togglePersonal = document.getElementById("toggle-personal");
const personalSub = document.getElementById("personal-sub");
const toggleHide = document.getElementById("toggle-hide");
const hideConfig = document.getElementById("hide-config");
const rangeHideThreshold = document.getElementById("range-hide-threshold");
const hideThresholdLabel = document.getElementById("hide-threshold-label");
const hideModeRadios = Array.from(document.querySelectorAll('input[name="hide-mode"]'));

const statAnalyzed = document.getElementById("stat-analyzed");
const statFlagged = document.getElementById("stat-flagged");
const statLatency = document.getElementById("stat-latency");

const feedbackCard = document.getElementById("feedback-card");
const fbTitle = document.getElementById("fb-title");
const fbCountPill = document.getElementById("fb-count-pill");
const fbDesc = document.getElementById("fb-desc");
const btnFbExport = document.getElementById("btn-fb-export");
const btnFbCopy = document.getElementById("btn-fb-copy");
const btnFbToggleList = document.getElementById("btn-fb-toggle-list");
const btnFbPostpone = document.getElementById("btn-fb-postpone");
const btnFbClear = document.getElementById("btn-fb-clear");
const fbList = document.getElementById("fb-list");

const quickInput = document.getElementById("quick-input");
const btnTest = document.getElementById("btn-test");
const quickResult = document.getElementById("quick-result");
const btnOpenFeed = document.getElementById("btn-open-feed");
const btnExport = document.getElementById("btn-export");

const FEEDBACK_MILESTONE = 5;
const TACTIC_LABELS = {
  panico_moral: "Pânico Moral",
  ataque_pessoal: "Ataque Pessoal",
  falso_dilema: "Falso Dilema",
  legitimo: "Legítimo",
};

let latestStats = null;
let latestEngine = null;
let settingsInitialized = false;
let sliderSaveTimer = null;

function lerp(a, b, t) {
  return a + (b - a) * Math.max(0, Math.min(1, t));
}

function getConfidenceStyle(prob) {
  const rawPct = Math.max(0, Math.min(100, (Number(prob) || 0) * 100));
  const pct = Math.round(rawPct);

  let r, g, b, bgAlpha, dot, textColor;
  if (pct < 90) {
    const t = (rawPct - 69) / (90 - 69);
    r = Math.round(lerp(250, 245, t));
    g = Math.round(lerp(204, 158, t));
    b = Math.round(lerp(21, 11, t));
    bgAlpha = lerp(0.18, 0.28, t);
    dot = "🟡";
    textColor = "#ca8a04";
  } else if (pct < 95) {
    const t = (rawPct - 90) / (95 - 90);
    r = Math.round(lerp(251, 234, t));
    g = Math.round(lerp(146, 88, t));
    b = Math.round(lerp(60, 12, t));
    bgAlpha = lerp(0.18, 0.27, t);
    dot = "🟠";
    textColor = "#ea580c";
  } else {
    const t = (rawPct - 95) / (100 - 95);
    r = Math.round(lerp(248, 220, t));
    g = Math.round(lerp(113, 38, t));
    b = Math.round(lerp(113, 38, t));
    bgAlpha = lerp(0.18, 0.28, t);
    dot = "🔴";
    textColor = "#dc2626";
  }

  return {
    bg: `rgba(${r}, ${g}, ${b}, ${bgAlpha.toFixed(3)})`,
    border: `rgb(${r}, ${g}, ${b})`,
    textColor,
    dot,
  };
}

function getSelectedHideMode() {
  const checked = hideModeRadios.find((r) => r.checked);
  return checked ? checked.value : "compact";
}

function syncHideControlsVisibility() {
  hideConfig.classList.toggle("open", toggleHide.checked);
  const val = Number(rangeHideThreshold.value) || 90;
  hideThresholdLabel.textContent = `${val}%`;
  hideThresholdLabel.style.color = getConfidenceStyle(val / 100).textColor;
}

function buildFeedbackExportPayload() {
  const log = latestStats?.feedbackLog || [];
  return {
    schema: "filtrosoberano-feedback-v1",
    exportedAt: new Date().toISOString(),
    totalItems: log.length,
    summary: {
      falsePositives: log.filter((item) => item.tipo === "FALSE_POSITIVE").length,
      falseNegatives: log.filter((item) => item.tipo === "FALSE_NEGATIVE").length,
    },
    items: log,
  };
}

function renderFeedbackCard(stats) {
  const log = stats?.feedbackLog || [];
  const count = log.length;

  if (count === 0) {
    feedbackCard.classList.remove("visible", "invite");
    fbList.classList.remove("open");
    return;
  }

  feedbackCard.classList.add("visible");

  const fpCount = log.filter((i) => i.tipo === "FALSE_POSITIVE" || !i.tipo).length;
  const fnCount = log.filter((i) => i.tipo === "FALSE_NEGATIVE").length;
  const dismissedAt = stats?.feedbackPromptDismissedAt || 0;
  const isInvite = count >= FEEDBACK_MILESTONE && count >= dismissedAt + FEEDBACK_MILESTONE;

  feedbackCard.classList.toggle("invite", isInvite);
  fbCountPill.textContent = `${count} ${count === 1 ? "item" : "itens"}`;
  btnFbPostpone.style.display = isInvite ? "inline-block" : "none";

  if (isInvite) {
    fbTitle.textContent = "Ajudar a melhorar o modelo? (Opcional)";
    fbDesc.textContent =
      `Você salvou ${count} contribuições locais (${fpCount} desmarcados · ${fnCount} sinalizados manualmente). ` +
      `Nada é enviado automaticamente — se quiser colaborar, revise e exporte o JSON para nos enviar.`;
  } else {
    fbTitle.textContent = "Contribuições locais salvas";
    fbDesc.textContent =
      `${fpCount} falso${fpCount === 1 ? "" : "s"} positivo${fpCount === 1 ? "" : "s"} · ` +
      `${fnCount} marcaç${fnCount === 1 ? "ão manual" : "ões manuais"}. Armazenado apenas neste navegador.`;
  }

  btnFbToggleList.textContent = fbList.classList.contains("open") ? "Ocultar lista" : `Revisar (${count})`;

  if (fbList.classList.contains("open")) {
    renderFeedbackListItems(log);
  }
}

function renderFeedbackListItems(log) {
  fbList.innerHTML = "";
  const reversed = [...log].reverse();
  for (const item of reversed) {
    const row = document.createElement("div");
    row.className = "fb-item";

    const content = document.createElement("div");
    const meta = document.createElement("div");
    meta.className = "fb-item-meta";
    const isFN = item.tipo === "FALSE_NEGATIVE";
    const taticaKey = item.tatica || item.tatica_contestada || "desconhecida";
    const taticaLabel = TACTIC_LABELS[taticaKey] || taticaKey;
    meta.textContent = `${isFN ? "Sinalizado (FN)" : "Contestado (FP)"} · ${taticaLabel}`;

    const textDiv = document.createElement("div");
    textDiv.className = "fb-item-text";
    const snippet = String(item.trecho || "");
    textDiv.textContent = snippet.length > 110 ? snippet.slice(0, 110) + "…" : snippet;

    content.appendChild(meta);
    content.appendChild(textDiv);
    row.appendChild(content);

    if (item.id) {
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "fb-item-del";
      delBtn.title = "Remover este item";
      delBtn.textContent = "×";
      delBtn.addEventListener("click", async () => {
        await chrome.runtime.sendMessage({ type: "REMOVE_FEEDBACK_ITEM", id: item.id });
        await refreshStatus();
      });
      row.appendChild(delBtn);
    }

    fbList.appendChild(row);
  }
}

async function refreshStatus() {
  try {
    const resp = await chrome.runtime.sendMessage({ type: "GET_ENGINE_STATUS" });
    if (!resp?.ok) return;

    latestEngine = resp.engine;
    latestStats = resp.stats;

    if (!settingsInitialized) {
      settingsInitialized = true;
      toggleEnabled.checked = Boolean(resp.settings?.enabled ?? true);
      toggleAutoscan.checked = Boolean(resp.settings?.autoScan ?? true);
      toggleOcr.checked = Boolean(resp.settings?.ocrEnabled ?? true);
      togglePersonal.checked = Boolean(resp.settings?.personalLearning ?? true);
      toggleHide.checked = Boolean(resp.settings?.hideHighConfidence ?? false);
      rangeHideThreshold.value = String(resp.settings?.hideThreshold ?? 90);
      const mode = resp.settings?.hideMode || "compact";
      hideModeRadios.forEach((r) => {
        r.checked = r.value === mode;
      });
      syncHideControlsVisibility();
    }

    const fbCount = (resp.stats?.feedbackLog || []).length;
    if (togglePersonal.checked) {
      personalSub.textContent =
        fbCount > 0
          ? `Perfil pessoal ativo (${fbCount} correç${fbCount === 1 ? "ão" : "ões"} · <2 ms)`
          : "Ajusta sensibilidade localmente ao marcar/desmarcar";
    } else {
      personalSub.textContent = "Desativado (usando apenas o modelo global)";
    }

    statAnalyzed.textContent = String(resp.stats?.totalAnalyzed || 0);
    statFlagged.textContent = String(resp.stats?.totalFlagged || 0);
    statLatency.textContent = resp.stats?.avgLatencyMs ? `${resp.stats.avgLatencyMs} ms` : "-- ms";

    renderFeedbackCard(resp.stats);

    if (resp.engine?.status === "ready") {
      badge.className = "status-pill ready";
      badge.textContent = resp.engine.backend || "Ativo";
    } else if (resp.engine?.status === "error") {
      badge.className = "status-pill error";
      badge.textContent = "Erro";
      badge.title = resp.engine.error || "";
    } else {
      badge.className = "status-pill";
      badge.textContent = "Carregando ONNX...";
    }
  } catch {
    badge.textContent = "Iniciando...";
  }
}

async function saveSettings() {
  syncHideControlsVisibility();
  await chrome.storage.local.set({
    settings: {
      enabled: toggleEnabled.checked,
      autoScan: toggleAutoscan.checked,
      ocrEnabled: toggleOcr.checked,
      personalLearning: togglePersonal.checked,
      hideHighConfidence: toggleHide.checked,
      hideThreshold: Number(rangeHideThreshold.value) || 90,
      hideMode: getSelectedHideMode(),
    },
  });
}

toggleEnabled.addEventListener("change", saveSettings);
toggleAutoscan.addEventListener("change", saveSettings);
toggleOcr.addEventListener("change", saveSettings);
togglePersonal.addEventListener("change", saveSettings);
toggleHide.addEventListener("change", saveSettings);
hideModeRadios.forEach((r) => r.addEventListener("change", saveSettings));

rangeHideThreshold.addEventListener("input", () => {
  const val = Number(rangeHideThreshold.value) || 90;
  hideThresholdLabel.textContent = `${val}%`;
  hideThresholdLabel.style.color = getConfidenceStyle(val / 100).textColor;
  if (sliderSaveTimer) clearTimeout(sliderSaveTimer);
  sliderSaveTimer = setTimeout(saveSettings, 120);
});
rangeHideThreshold.addEventListener("change", () => {
  if (sliderSaveTimer) clearTimeout(sliderSaveTimer);
  saveSettings();
});

btnFbExport.addEventListener("click", async () => {
  await refreshStatus();
  const payload = buildFeedbackExportPayload();
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `filtrosoberano_contribuicoes_${Date.now()}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

btnFbCopy.addEventListener("click", async () => {
  await refreshStatus();
  const text = JSON.stringify(buildFeedbackExportPayload(), null, 2);
  try {
    await navigator.clipboard.writeText(text);
    btnFbCopy.textContent = "Copiado!";
    setTimeout(() => {
      btnFbCopy.textContent = "Copiar";
    }, 1800);
  } catch {
    btnFbCopy.textContent = "Erro ao copiar";
    setTimeout(() => {
      btnFbCopy.textContent = "Copiar";
    }, 1800);
  }
});

btnFbToggleList.addEventListener("click", () => {
  fbList.classList.toggle("open");
  renderFeedbackCard(latestStats);
});

btnFbPostpone.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "POSTPONE_FEEDBACK_PROMPT" });
  await refreshStatus();
});

btnFbClear.addEventListener("click", async () => {
  await chrome.runtime.sendMessage({ type: "CLEAR_FEEDBACK_LOG" });
  fbList.classList.remove("open");
  await refreshStatus();
});

async function runQuickTest() {
  const text = quickInput.value.trim();
  if (!text) {
    quickResult.className = "loading";
    quickResult.textContent = "Digite ou cole uma frase na caixa acima antes de clicar em testar.";
    return;
  }

  btnTest.disabled = true;
  btnTest.textContent = "Analisando localmente...";
  quickResult.className = "loading";
  quickResult.textContent = "Executando modelo ONNX local...";

  try {
    const resp = await chrome.runtime.sendMessage({ type: "ANALYZE_POST", text });
    if (resp?.ok && resp.result) {
      const r = resp.result;
      const p = r.probabilidades_calibradas || {};
      const breakdownHtml = `
        <div class="prob-bars">
          <span>Pânico Moral: <b>${Math.round((p.panico_moral || 0) * 100)}%</b></span>
          <span>Ataque Pessoal: <b>${Math.round((p.ataque_pessoal || 0) * 100)}%</b></span>
          <span>Falso Dilema: <b>${Math.round((p.falso_dilema || 0) * 100)}%</b></span>
          <span>Legítimo: <b>${Math.round((p.legitimo || 0) * 100)}%</b></span>
        </div>
      `;

      const personalHtml =
        r.personal_adaptation?.applied && r.personal_adaptation?.reason
          ? `<div class="qr-personal">✦ ${r.personal_adaptation.reason}</div>`
          : "";

      if (r.exibir_nudge) {
        const st = getConfidenceStyle(r.probabilidade_manipulacao);
        quickResult.style.setProperty("--qr-bg", st.bg);
        quickResult.style.setProperty("--qr-border", st.border);
        quickResult.className = "flagged";
        quickResult.innerHTML =
          `<strong>${st.dot} ${r.nudge?.titulo || r.tatica}</strong> (${Math.round(r.probabilidade_manipulacao * 100)}% · ${r.latencia_ms} ms)<br/>` +
          `<span>${r.nudge?.explicacao || ""}</span>` +
          personalHtml +
          breakdownHtml;
      } else {
        quickResult.style.removeProperty("--qr-bg");
        quickResult.style.removeProperty("--qr-border");
        quickResult.className = "clean";
        quickResult.innerHTML =
          `<strong>🟢 Legítimo (Não marcado)</strong> · ${r.latencia_ms} ms<br/>` +
          `<span>Abaixo do limiar calibrado de intervenção (${Math.round((r.probabilidade_manipulacao || 0) * 100)}% manip.).</span>` +
          personalHtml +
          breakdownHtml;
      }
      await refreshStatus();
    } else {
      quickResult.style.removeProperty("--qr-bg");
      quickResult.style.removeProperty("--qr-border");
      quickResult.className = "flagged";
      quickResult.textContent = "Erro: " + (resp?.error || "aguarde o carregamento inicial do modelo ONNX.");
    }
  } catch (err) {
    quickResult.style.removeProperty("--qr-bg");
    quickResult.style.removeProperty("--qr-border");
    quickResult.className = "flagged";
    quickResult.textContent = "Falha ao comunicar com o motor local: " + String(err?.message || err);
  } finally {
    btnTest.disabled = false;
    btnTest.textContent = "Testar Frase Localmente";
  }
}

btnTest.addEventListener("click", runQuickTest);
quickInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    runQuickTest();
  }
});

btnOpenFeed.addEventListener("click", () => {
  chrome.tabs.create({ url: chrome.runtime.getURL("pagina_teste_feed.html") });
});

btnExport.addEventListener("click", async () => {
  await refreshStatus();
  const payload = {
    exportedAt: new Date().toISOString(),
    userAgent: navigator.userAgent,
    hardwareConcurrency: navigator.hardwareConcurrency || null,
    deviceMemoryGB: navigator.deviceMemory || null,
    engine: latestEngine,
    stats: latestStats,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `filtrosoberano_benchmark_${Date.now()}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

refreshStatus();
setInterval(refreshStatus, 2000);
