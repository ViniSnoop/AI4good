/**
 * Service Worker (Manifest V3) do FiltroSoberano.
 * Gerencia o Offscreen Document, menu de contexto, atalho Alt+S e telemetria local de performance.
 */

const DEFAULT_SETTINGS = {
  enabled: true,
  autoScan: true,
  ocrEnabled: true,
  personalLearning: true,
  hideHighConfidence: false,
  hideThreshold: 90,
  hideMode: "compact", // "compact" (aviso compacto) | "complete" (sem placeholder)
};

const DEFAULT_STATS = {
  totalAnalyzed: 0,
  totalFlagged: 0,
  totalDismissed: 0,
  totalManualFlagged: 0,
  totalImagesAnalyzed: 0,
  totalImagesFlagged: 0,
  latencySamples: [],
  avgLatencyMs: 0,
  ocrLatencySamples: [],
  avgOcrLatencyMs: 0,
  lastBackend: "aguardando",
  feedbackLog: [],
  feedbackPromptDismissedAt: 0,
};

const FEEDBACK_MILESTONE = 5;

let creatingOffscreen = null;

async function ensureOffscreenDocument() {
  const offscreenUrl = chrome.runtime.getURL("offscreen.html");
  if ("getContexts" in chrome.runtime) {
    const contexts = await chrome.runtime.getContexts({
      contextTypes: ["OFFSCREEN_DOCUMENT"],
      documentUrls: [offscreenUrl],
    });
    if (contexts.length > 0) return;
  }

  if (creatingOffscreen) {
    await creatingOffscreen;
    return;
  }

  creatingOffscreen = chrome.offscreen
    .createDocument({
      url: "offscreen.html",
      reasons: ["WORKERS"],
      justification: "Execução local do classificador ONNX WebGPU/WASM compartilhado entre abas.",
    })
    .catch((err) => {
      if (!String(err?.message || "").includes("Only a single offscreen")) {
        throw err;
      }
    })
    .finally(() => {
      creatingOffscreen = null;
    });

  await creatingOffscreen;
}

async function initDefaults() {
  const data = await chrome.storage.local.get(["settings", "stats"]);
  await chrome.storage.local.set({
    settings: { ...DEFAULT_SETTINGS, ...(data.settings || {}) },
    stats: { ...DEFAULT_STATS, ...(data.stats || {}) },
  });
}

function setupContextMenu() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: "filtrosoberano-analyze-selection",
      title: "Analisar trecho selecionado (FiltroSoberano)",
      contexts: ["selection"],
    });
    chrome.contextMenus.create({
      id: "filtrosoberano-analyze-image",
      title: "Analisar texto da imagem com OCR (FiltroSoberano)",
      contexts: ["image"],
    });
    chrome.contextMenus.create({
      id: "filtrosoberano-flag-parent",
      title: "Sinalizar como manipulação (FiltroSoberano)",
      contexts: ["selection"],
    });
    chrome.contextMenus.create({
      id: "filtrosoberano-flag-panico_moral",
      parentId: "filtrosoberano-flag-parent",
      title: "Pânico Moral / Urgência Fabricada",
      contexts: ["selection"],
    });
    chrome.contextMenus.create({
      id: "filtrosoberano-flag-ataque_pessoal",
      parentId: "filtrosoberano-flag-parent",
      title: "Ataque Pessoal (Ad Hominem)",
      contexts: ["selection"],
    });
    chrome.contextMenus.create({
      id: "filtrosoberano-flag-falso_dilema",
      parentId: "filtrosoberano-flag-parent",
      title: "Falso Dilema (Bifurcação Forçada)",
      contexts: ["selection"],
    });
  });
}

chrome.runtime.onInstalled.addListener(async () => {
  await initDefaults();
  setupContextMenu();
  ensureOffscreenDocument().catch(() => {});
});

chrome.runtime.onStartup.addListener(async () => {
  await initDefaults();
  setupContextMenu();
  ensureOffscreenDocument().catch(() => {});
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (!tab?.id) return;
  if (info.menuItemId === "filtrosoberano-analyze-image" && info.srcUrl) {
    chrome.tabs.sendMessage(tab.id, {
      type: "ANALYZE_IMAGE_URL",
      imageUrl: info.srcUrl,
    }).catch(() => {});
    return;
  }
  if (!info.selectionText) return;
  if (info.menuItemId === "filtrosoberano-analyze-selection") {
    chrome.tabs.sendMessage(tab.id, {
      type: "ANALYZE_SELECTED_TEXT",
      text: info.selectionText,
    }).catch(() => {});
  } else if (typeof info.menuItemId === "string" && info.menuItemId.startsWith("filtrosoberano-flag-")) {
    const tatica = info.menuItemId.replace("filtrosoberano-flag-", "");
    chrome.tabs.sendMessage(tab.id, {
      type: "FLAG_SELECTED_TEXT",
      tatica,
      text: info.selectionText,
    }).catch(() => {});
  }
});

chrome.commands.onCommand.addListener(async (command) => {
  if (command === "analyze-selection") {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id) {
      chrome.tabs.sendMessage(tab.id, { type: "TRIGGER_SELECTION_SHORTCUT" }).catch(() => {});
    }
  }
});

async function recordStats(result) {
  if (!result || result.from_cache || result.motivo_curto) return;
  const { stats = DEFAULT_STATS } = await chrome.storage.local.get("stats");
  const samples = [...(stats.latencySamples || []), result.latencia_ms].slice(-100);
  const avg = samples.reduce((a, b) => a + b, 0) / samples.length;

  await chrome.storage.local.set({
    stats: {
      ...stats,
      totalAnalyzed: (stats.totalAnalyzed || 0) + 1,
      totalFlagged: (stats.totalFlagged || 0) + (result.exibir_nudge ? 1 : 0),
      latencySamples: samples,
      avgLatencyMs: Number(avg.toFixed(1)),
      lastBackend: result.backend || stats.lastBackend,
    },
  });
}

async function recordImageStats(result) {
  if (!result || result.from_cache || result.dropped) return;
  const { stats = DEFAULT_STATS } = await chrome.storage.local.get("stats");
  const ocrSamples =
    typeof result.ocr_ms === "number"
      ? [...(stats.ocrLatencySamples || []), result.ocr_ms].slice(-100)
      : stats.ocrLatencySamples || [];
  const avgOcr = ocrSamples.length
    ? ocrSamples.reduce((a, b) => a + b, 0) / ocrSamples.length
    : stats.avgOcrLatencyMs || 0;

  await chrome.storage.local.set({
    stats: {
      ...stats,
      totalAnalyzed: (stats.totalAnalyzed || 0) + (result.ocr_fast_rejected ? 0 : 1),
      totalFlagged: (stats.totalFlagged || 0) + (result.exibir_nudge ? 1 : 0),
      totalImagesAnalyzed: (stats.totalImagesAnalyzed || 0) + 1,
      totalImagesFlagged: (stats.totalImagesFlagged || 0) + (result.exibir_nudge ? 1 : 0),
      ocrLatencySamples: ocrSamples,
      avgOcrLatencyMs: Number(avgOcr.toFixed(1)),
      lastBackend: result.backend || stats.lastBackend,
    },
  });
}

async function sendToOffscreen(payload) {
  await ensureOffscreenDocument();
  let lastErr = null;
  for (let attempt = 0; attempt < 8; attempt++) {
    try {
      const resp = await chrome.runtime.sendMessage({ target: "offscreen", ...payload });
      if (resp !== undefined) return resp;
    } catch (err) {
      lastErr = err;
    }
    await new Promise((r) => setTimeout(r, 150));
  }
  throw lastErr || new Error("Documento offscreen ainda inicializando.");
}

async function pushPersonalSyncToOffscreen() {
  try {
    const data = await chrome.storage.local.get(["settings", "stats"]);
    const settings = { ...DEFAULT_SETTINGS, ...(data.settings || {}) };
    const stats = { ...DEFAULT_STATS, ...(data.stats || {}) };
    await chrome.runtime.sendMessage({
      target: "offscreen",
      type: "OFFSCREEN_SYNC_PERSONAL",
      enabled: settings.personalLearning !== false,
      feedbackLog: stats.feedbackLog || [],
    });
  } catch {
    // Documento offscreen pode ainda não existir; ele solicitará sync ao nascer.
  }
}

chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local") return;
  const settingsChanged =
    changes.settings &&
    changes.settings.oldValue?.personalLearning !== changes.settings.newValue?.personalLearning;
  const feedbackChanged =
    changes.stats &&
    JSON.stringify(changes.stats.oldValue?.feedbackLog || []) !==
      JSON.stringify(changes.stats.newValue?.feedbackLog || []);
  if (settingsChanged || feedbackChanged) {
    pushPersonalSyncToOffscreen();
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target === "offscreen") return false;

  if (msg.type === "KEEPALIVE_PING") {
    sendResponse({ ok: true });
    return false;
  }

  if (msg.type === "REQUEST_PERSONAL_SYNC") {
    pushPersonalSyncToOffscreen().then(() => sendResponse({ ok: true }));
    return true;
  }

  if (msg.type === "ANALYZE_POST") {
    (async () => {
      try {
        const resp = await sendToOffscreen({
          type: "OFFSCREEN_ANALYZE",
          text: msg.text,
        });
        if (resp?.ok && resp.result) {
          recordStats(resp.result).catch(() => {});
        }
        sendResponse(resp);
      } catch (err) {
        sendResponse({ ok: false, error: String(err?.message || err) });
      }
    })();
    return true;
  }

  if (msg.type === "ANALYZE_IMAGE") {
    (async () => {
      try {
        const resp = await sendToOffscreen({
          type: "OFFSCREEN_ANALYZE_IMAGE",
          imageUrl: msg.imageUrl,
          priority: msg.priority || "low",
        });
        if (resp?.ok && resp.result) {
          recordImageStats(resp.result).catch(() => {});
        }
        sendResponse(resp);
      } catch (err) {
        sendResponse({ ok: false, error: String(err?.message || err) });
      }
    })();
    return true;
  }

  if (msg.type === "GET_ENGINE_STATUS") {
    (async () => {
      try {
        const resp = await sendToOffscreen({
          type: "OFFSCREEN_STATUS",
        });
        const stored = await chrome.storage.local.get(["settings", "stats"]);
        sendResponse({
          ok: true,
          engine: resp?.state || { status: "loading" },
          settings: { ...DEFAULT_SETTINGS, ...(stored.settings || {}) },
          stats: { ...DEFAULT_STATS, ...(stored.stats || {}) },
        });
      } catch (err) {
        sendResponse({ ok: false, error: String(err?.message || err) });
      }
    })();
    return true;
  }

  if (msg.type === "RECORD_FALSE_POSITIVE" || msg.type === "RECORD_FALSE_NEGATIVE") {
    (async () => {
      const { stats: storedStats } = await chrome.storage.local.get("stats");
      const stats = { ...DEFAULT_STATS, ...(storedStats || {}) };
      const isFP = msg.type === "RECORD_FALSE_POSITIVE";
      const id = `fb_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
      const entry = {
        id,
        ts: new Date().toISOString(),
        tipo: isFP ? "FALSE_POSITIVE" : "FALSE_NEGATIVE",
        tatica: msg.tatica || "desconhecida",
        origem: msg.origem || (isFP ? "dismiss_auto_scan" : "manual_selection"),
        probabilidade_ia: typeof msg.probabilidade_ia === "number" ? Number(msg.probabilidade_ia.toFixed(4)) : null,
        trecho: String(msg.text || "").trim().slice(0, 600),
      };

      const log = [...(stats.feedbackLog || []), entry].slice(-500);
      const count = log.length;
      const dismissedAt = stats.feedbackPromptDismissedAt || 0;
      const shouldSuggestDonation =
        count >= FEEDBACK_MILESTONE &&
        count >= dismissedAt + FEEDBACK_MILESTONE &&
        count % FEEDBACK_MILESTONE === 0;

      await chrome.storage.local.set({
        stats: {
          ...stats,
          totalDismissed: (stats.totalDismissed || 0) + (isFP ? 1 : 0),
          totalManualFlagged: (stats.totalManualFlagged || 0) + (isFP ? 0 : 1),
          feedbackLog: log,
        },
      });
      sendResponse({ ok: true, id, feedbackCount: count, shouldSuggestDonation });
    })();
    return true;
  }

  if (msg.type === "REMOVE_FEEDBACK_ITEM") {
    (async () => {
      const { stats: storedStats } = await chrome.storage.local.get("stats");
      const stats = { ...DEFAULT_STATS, ...(storedStats || {}) };
      const log = (stats.feedbackLog || []).filter((item) => item.id !== msg.id);
      await chrome.storage.local.set({
        stats: {
          ...stats,
          feedbackLog: log,
        },
      });
      sendResponse({ ok: true, feedbackCount: log.length });
    })();
    return true;
  }

  if (msg.type === "CLEAR_FEEDBACK_LOG") {
    (async () => {
      const { stats: storedStats } = await chrome.storage.local.get("stats");
      const stats = { ...DEFAULT_STATS, ...(storedStats || {}) };
      await chrome.storage.local.set({
        stats: {
          ...stats,
          feedbackLog: [],
          feedbackPromptDismissedAt: 0,
        },
      });
      sendResponse({ ok: true });
    })();
    return true;
  }

  if (msg.type === "POSTPONE_FEEDBACK_PROMPT") {
    (async () => {
      const { stats: storedStats } = await chrome.storage.local.get("stats");
      const stats = { ...DEFAULT_STATS, ...(storedStats || {}) };
      await chrome.storage.local.set({
        stats: {
          ...stats,
          feedbackPromptDismissedAt: (stats.feedbackLog || []).length,
        },
      });
      sendResponse({ ok: true });
    })();
    return true;
  }

  if (msg.type === "RESET_STATS") {
    chrome.storage.local.set({ stats: DEFAULT_STATS }).then(() => sendResponse({ ok: true }));
    return true;
  }

  return false;
});
