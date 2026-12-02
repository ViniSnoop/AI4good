/**
 * Motor ONNX 100% no navegador (Offscreen Worker) do FiltroSoberano.
 * Tenta aceleração WebGPU primeiro e faz fallback transparente para WASM SIMD multi-thread.
 */
import * as ort from "./vendor/ort.all.min.mjs";
import { LayaBPETokenizer } from "./laya_tokenizer.js";

let engineState = {
  status: "idle", // idle | loading | ready | error
  backend: "nenhum",
  loadTimeMs: 0,
  error: null,
};

let session = null;
let tokenizer = null;
let cfg = null;
let initPromise = null;

// Cache em memória das postagens já analisadas na sessão (evita reprocessar ao rolar a página)
const resultCache = new Map();

// Fila sequencial para não disputar memória/threads em máquinas mais fracas
let inferenceQueue = Promise.resolve();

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
    engineState = { status: "loading", backend: "inicializando...", loadTimeMs: 0, error: null };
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
        status: "ready",
        backend: chosenBackend,
        loadTimeMs: Math.round(performance.now() - t0),
        error: null,
      };
      console.log(`[FiltroSoberano] Motor pronto (${chosenBackend}) em ${engineState.loadTimeMs} ms`);
    } catch (err) {
      engineState = {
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

  const scaled = rawLogits.map((z, i) => z / cfg.temperature_choice_4 + (cfg.class_bias[i] || 0.0));
  const maxLogit = Math.max(...scaled);
  const exps = scaled.map((s) => Math.exp(s - maxLogit));
  const sumExp = exps.reduce((a, b) => a + b, 0);
  const probs = exps.map((e) => e / sumExp);

  const pLegit = probs[3];
  const pManip = 1.0 - pLegit;
  const bestManipIdx = [0, 1, 2].reduce((best, idx) => (probs[idx] > probs[best] ? idx : best), 0);
  const bestManipProb = probs[bestManipIdx];

  const ativar = pManip >= cfg.thresh_manip && bestManipProb >= cfg.thresh_top;
  const taticaFinal = ativar ? cfg.classes[bestManipIdx] : "legitimo";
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
  };

  if (resultCache.size >= 1500) {
    const firstKey = resultCache.keys().next().value;
    resultCache.delete(firstKey);
  }
  resultCache.set(clean, payload);
  return payload;
}

function enqueueInference(text) {
  const next = inferenceQueue.then(async () => {
    await initEngine();
    return runSingleInference(text);
  });
  // Impede que um erro trave a fila subsequente
  inferenceQueue = next.catch(() => {});
  return next;
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.target !== "offscreen") return false;

  if (msg.type === "OFFSCREEN_STATUS") {
    sendResponse({ ok: true, state: engineState });
    return false;
  }

  if (msg.type === "OFFSCREEN_WARMUP") {
    initEngine()
      .then(() => sendResponse({ ok: true, state: engineState }))
      .catch((err) => sendResponse({ ok: false, error: String(err?.message || err), state: engineState }));
    return true;
  }

  if (msg.type === "OFFSCREEN_ANALYZE") {
    enqueueInference(msg.text)
      .then((result) => sendResponse({ ok: true, result, state: engineState }))
      .catch((err) => sendResponse({ ok: false, error: String(err?.message || err), state: engineState }));
    return true;
  }

  return false;
});

// Pré-carrega automaticamente assim que o documento offscreen nasce
initEngine().catch((e) => console.error("[FiltroSoberano] Falha ao iniciar motor:", e));
