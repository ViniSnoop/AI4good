/**
 * Motor ONNX 100% no navegador (Offscreen Worker) do FiltroSoberano.
 * - Classificador ModernBERT FP16: tenta WebGPU primeiro e faz fallback para WASM SIMD multi-thread.
 * - OCR Híbrido local (PP-OCRv6 det_tiny + rec_small): carregamento sob demanda (lazy) em WASM SIMD.
 * - Fila de 2 prioridades: textos sempre passam na frente do OCR automático de imagens.
 */
import * as ort from "./vendor/ort.all.min.mjs";
import { LayaBPETokenizer } from "./laya_tokenizer.js";
import { LocalOCREngine } from "./ocr_engine.js";
import { PersonalAdapter } from "./personal_adapter.js";

let engineState = {
  status: "idle", // idle | loading | ready | error
  backend: "nenhum",
  loadTimeMs: 0,
  error: null,
  ocrStatus: "idle", // idle | loading | ready | error
};

let session = null;
let tokenizer = null;
let cfg = null;
let initPromise = null;

const ocrEngine = new LocalOCREngine(ort);
const personalAdapter = new PersonalAdapter();

// Cache em memória das postagens e imagens já analisadas na sessão
const resultCache = new Map();
const imageResultCache = new Map();

function syncPersonalProfile(enabled, feedbackLog) {
  personalAdapter.setEnabled(enabled !== false);
  personalAdapter.updateFeedbackLog(feedbackLog || []);
  resultCache.clear();
  imageResultCache.clear();
}

function getPublicEngineState() {
  return {
    ...engineState,
    ocrStatus: ocrEngine.status,
    personal: personalAdapter.getSummary(),
  };
}

// Fila de 2 prioridades: textos (alta) sempre têm prioridade sobre OCR automático de imagens (baixa)
const highPriorityQueue = [];
const lowPriorityQueue = [];
let queueRunning = false;

function scheduleQueueDrain() {
  if (queueRunning) return;
  queueRunning = true;

  (async () => {
    while (highPriorityQueue.length > 0 || lowPriorityQueue.length > 0) {
      const job = highPriorityQueue.length > 0 ? highPriorityQueue.shift() : lowPriorityQueue.shift();
      try {
        const res = await job.run();
        job.resolve(res);
      } catch (err) {
        job.reject(err);
      }
    }
    queueRunning = false;
  })();
}

function enqueueJob(priority, runFn) {
  return new Promise((resolve, reject) => {
    const item = { run: runFn, resolve, reject };
    if (priority === "high") {
      highPriorityQueue.push(item);
    } else {
      // Limita fila de OCR automático pendente para não acumular imagens antigas ao rolar rápido
      if (lowPriorityQueue.length >= 12) {
        const dropped = lowPriorityQueue.shift();
        dropped.resolve({ dropped: true, exibir_nudge: false, tatica: "legitimo" });
      }
      lowPriorityQueue.push(item);
    }
    scheduleQueueDrain();
  });
}

async function detectWebGPU() {
  if (typeof navigator === "undefined" || !navigator.gpu) return false;
  try {
    const adapter = await navigator.gpu.requestAdapter();
    return Boolean(adapter);
  } catch {
    return false;
  }
}

async function initEngine() {
  if (session && tokenizer && cfg) return;
  if (initPromise) return initPromise;

  initPromise = (async () => {
    const t0 = performance.now();
    engineState = { ...engineState, status: "loading", backend: "inicializando...", loadTimeMs: 0, error: null };
    const keepAliveTimer = setInterval(() => {
      chrome.runtime.sendMessage({ type: "KEEPALIVE_PING" }).catch(() => {});
    }, 12000);

    try {
      ort.env.wasm.wasmPaths = chrome.runtime.getURL("vendor/");
      const maxThreads = Math.min(4, Math.max(1, navigator.hardwareConcurrency || 2));
      ort.env.wasm.numThreads = self.crossOriginIsolated ? maxThreads : 1;
      ort.env.wasm.simd = true;

      const [cfgResp, bpeResp] = await Promise.all([
        fetch(chrome.runtime.getURL("model/laya_web_config.json")),
        fetch(chrome.runtime.getURL("model/bpe_vocab.json")),
      ]);

      cfg = await cfgResp.json();
      const bpeData = await bpeResp.json();
      tokenizer = new LayaBPETokenizer(bpeData);

      const modelUrl = chrome.runtime.getURL("model/model_web_fp16.onnx");

      const hasWebGPU = await detectWebGPU();
      let chosenBackend = "wasm";

      if (hasWebGPU) {
        try {
          session = await ort.InferenceSession.create(modelUrl, {
            executionProviders: ["webgpu", "wasm"],
            graphOptimizationLevel: "all",
          });
          chosenBackend = "WebGPU";
          // Testar compilação real dos shaders WebGPU já no aquecimento; se falhar em GPU antiga, cai para WASM!
          await runSingleInference("Pré-aquecimento local do motor FiltroSoberano.");
        } catch (gpuErr) {
          console.warn("[FiltroSoberano] Fallback automático de WebGPU para WASM SIMD:", gpuErr);
          session = null;
        }
      }

      if (!session) {
        session = await ort.InferenceSession.create(modelUrl, {
          executionProviders: ["wasm"],
          graphOptimizationLevel: "all",
        });
        chosenBackend = `WASM SIMD (${ort.env.wasm.numThreads} thread${ort.env.wasm.numThreads > 1 ? "s" : ""})`;
        await runSingleInference("Pré-aquecimento local do motor FiltroSoberano.");
      }

      resultCache.clear();

      engineState = {
        ...engineState,
        status: "ready",
        backend: chosenBackend,
        loadTimeMs: Math.round(performance.now() - t0),
        error: null,
      };
      console.log(`[FiltroSoberano] Motor pronto (${chosenBackend}) em ${engineState.loadTimeMs} ms`);
    } catch (err) {
      engineState = {
        ...engineState,
        status: "error",
        backend: "erro",
        loadTimeMs: 0,
        error: String(err?.message || err),
      };
      initPromise = null;
      throw err;
    } finally {
      clearInterval(keepAliveTimer);
    }
  })();

  return initPromise;
}

async function runSingleInference(rawText) {
  const t0 = performance.now();
  const clean = String(rawText || "")
    .replace(/https?:\/\/\S+/g, "")
    .replace(/\s+/g, " ")
    .trim();

  if (clean.length < 4) {
    return {
      exibir_nudge: false,
      tatica: "legitimo",
      motivo_curto: "texto_curto_ignorado (<4c)",
      probabilidade_manipulacao: 0.0,
      confianca_tatica: 1.0,
      probabilidades_calibradas: {
        panico_moral: 0.0,
        ataque_pessoal: 0.0,
        falso_dilema: 0.0,
        legitimo: 1.0,
      },
      nudge: null,
      latencia_ms: Number((performance.now() - t0).toFixed(1)),
      backend: engineState.backend,
    };
  }

  const cached = resultCache.get(clean);
  if (cached) {
    return { ...cached, from_cache: true, latencia_ms: 0.1 };
  }

  const { inputIds, markers } = tokenizer.buildSequence(clean, cfg);
  const seqLen = inputIds.length;

  const feeds = {
    input_ids: new ort.Tensor("int64", BigInt64Array.from(inputIds.map(BigInt)), [1, seqLen]),
    attention_mask: new ort.Tensor("int64", new BigInt64Array(seqLen).fill(1n), [1, seqLen]),
    marker_pos: new ort.Tensor("int64", BigInt64Array.from(markers.map(BigInt)), [1, markers.length]),
    marker_mask: new ort.Tensor("bool", Uint8Array.from(markers.map(() => 1)), [1, markers.length]),
    qtype: new ort.Tensor("int64", BigInt64Array.from([BigInt(cfg.qtype_choice || 0)]), [1]),
  };

  const out = await session.run(feeds);
  const rawLogits = Array.from(out.logits.data).slice(0, cfg.classes.length);

  const { probs, decision, adaptation } = personalAdapter.apply(clean, rawLogits, cfg);
  const { ativar, tatica: taticaFinal, pManip, pLegit, bestManipProb } = decision;
  const latMs = Number((performance.now() - t0).toFixed(1));

  const probsMap = {};
  cfg.classes.forEach((c, idx) => {
    probsMap[c] = Number(probs[idx].toFixed(4));
  });

  const payload = {
    exibir_nudge: ativar,
    tatica: taticaFinal,
    probabilidade_manipulacao: Number(pManip.toFixed(4)),
    confianca_tatica: Number((ativar ? bestManipProb : pLegit).toFixed(4)),
    probabilidades_calibradas: probsMap,
    nudge: ativar ? cfg.catalogo_pedagogico[taticaFinal] : null,
    latencia_ms: latMs,
    backend: engineState.backend,
    from_cache: false,
    personal_adaptation: adaptation,
  };

  if (resultCache.size >= 1500) {
    const firstKey = resultCache.keys().next().value;
    resultCache.delete(firstKey);
  }
  resultCache.set(clean, payload);
  return payload;
}

async function runImageOcrAndInference(imageUrl) {
  const key = String(imageUrl || "").trim();
  if (!key) {
    return { exibir_nudge: false, tatica: "legitimo", from_ocr: true, ocr_text: "", ocr_fast_rejected: true };
  }

  const cached = imageResultCache.get(key);
  if (cached) {
    return { ...cached, from_cache: true };
  }

  await initEngine();

  engineState.ocrStatus = ocrEngine.status === "ready" ? "ready" : "loading";
  let ocr;
  try {
    ocr = await ocrEngine.recognizeImageUrl(key);
    engineState.ocrStatus = ocrEngine.status;
  } catch (err) {
    engineState.ocrStatus = ocrEngine.status;
    throw err;
  }

  if (ocr.fastRejected || !ocr.text || ocr.text.length < 15) {
    const emptyPayload = {
      exibir_nudge: false,
      tatica: "legitimo",
      probabilidade_manipulacao: 0.0,
      confianca_tatica: 1.0,
      nudge: null,
      latencia_ms: 0,
      backend: engineState.backend,
      from_cache: false,
      from_ocr: true,
      ocr_text: ocr.text || "",
      ocr_ms: ocr.ocrMs,
      det_ms: ocr.detMs,
      rec_ms: ocr.recMs,
      ocr_boxes: ocr.boxesCount,
      ocr_fast_rejected: Boolean(ocr.fastRejected || !ocr.text || ocr.text.length < 15),
    };
    if (imageResultCache.size >= 500) {
      imageResultCache.delete(imageResultCache.keys().next().value);
    }
    imageResultCache.set(key, emptyPayload);
    return emptyPayload;
  }

  const cls = await runSingleInference(ocr.text);
  const fullPayload = {
    ...cls,
    from_ocr: true,
    ocr_text: ocr.text,
    ocr_ms: ocr.ocrMs,
    det_ms: ocr.detMs,
    rec_ms: ocr.recMs,
    ocr_boxes: ocr.boxesCount,
    ocr_fast_rejected: false,
  };

  if (imageResultCache.size >= 500) {
    imageResultCache.delete(imageResultCache.keys().next().value);
  }
  imageResultCache.set(key, fullPayload);
  return fullPayload;
}

function enqueueInference(text) {
  return enqueueJob("high", async () => {
    await initEngine();
    return runSingleInference(text);
  });
}

function enqueueImageInference(imageUrl, priority = "low") {
  return enqueueJob(priority === "high" ? "high" : "low", async () => {
    return runImageOcrAndInference(imageUrl);
  });
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target !== "offscreen") return false;

  if (msg.type === "OFFSCREEN_SYNC_PERSONAL") {
    syncPersonalProfile(msg.enabled, msg.feedbackLog);
    sendResponse({ ok: true, personal: personalAdapter.getSummary() });
    return false;
  }

  if (msg.type === "OFFSCREEN_STATUS") {
    sendResponse({ ok: true, state: getPublicEngineState() });
    return false;
  }

  if (msg.type === "OFFSCREEN_WARMUP") {
    initEngine()
      .then(() => sendResponse({ ok: true, state: getPublicEngineState() }))
      .catch((err) =>
        sendResponse({ ok: false, error: String(err?.message || err), state: getPublicEngineState() })
      );
    return true;
  }

  if (msg.type === "OFFSCREEN_ANALYZE") {
    enqueueInference(msg.text)
      .then((result) => sendResponse({ ok: true, result, state: getPublicEngineState() }))
      .catch((err) =>
        sendResponse({ ok: false, error: String(err?.message || err), state: getPublicEngineState() })
      );
    return true;
  }

  if (msg.type === "OFFSCREEN_ANALYZE_IMAGE") {
    enqueueImageInference(msg.imageUrl, msg.priority || "low")
      .then((result) => sendResponse({ ok: true, result, state: getPublicEngineState() }))
      .catch((err) =>
        sendResponse({ ok: false, error: String(err?.message || err), state: getPublicEngineState() })
      );
    return true;
  }

  return false;
});

// Solicita sincronização inicial do perfil pessoal ao service worker (MV3-safe)
chrome.runtime.sendMessage({ type: "REQUEST_PERSONAL_SYNC" }).catch(() => {});

// Pré-carrega automaticamente apenas o classificador de texto (OCR é carregado sob demanda)
initEngine().catch((e) => console.error("[FiltroSoberano] Falha ao iniciar motor:", e));
