/**
 * Adaptador de Personalização Local em Tempo de Teste (Test-Time Personalization) do FiltroSoberano.
 *
 * Opera 100% no navegador do usuário sobre `stats.feedbackLog` (chrome.storage.local),
 * com custo < 2 ms e 0 MB extras de modelo, sem backpropagation nem risco de esquecimento catastrófico:
 *   1. Camada de Viés Pessoal Limitado (Δbias_usuario): deslocamento suave regularizado via tanh
 *      (limitado a ±0.55 por tática e ±0.45 para legítimo).
 *   2. Memória Local por Similaridade (k-NN lexical em palavras + bigrams + 4-gramas de caracteres):
 *      - Match quase exato (sim >= 0.85): respeita diretamente a decisão prévia do usuário.
 *      - Vizinhança similar (0.40 <= sim < 0.85, top-3): interpolação limitada nos logits (±1.25).
 */

const CLASSES = ["panico_moral", "ataque_pessoal", "falso_dilema", "legitimo"];
const MAX_TACTIC_BIAS = 0.55;
const MAX_LEGIT_BIAS = 0.45;
const MAX_KNN_DELTA = 1.25;
const EXACT_MATCH_SIM = 0.85;
const NEIGHBOR_MIN_SIM = 0.40;
const TOP_K = 3;

function clamp(val, min, max) {
  return Math.max(min, Math.min(max, val));
}

function normalizeForSimilarity(raw) {
  return String(raw || "")
    .toLowerCase()
    .replace(/https?:\/\/\S+/g, " ")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function vectorizeText(raw) {
  const normText = normalizeForSimilarity(raw);
  const weights = new Map();
  if (!normText) return { weights, norm: 0, normText: "" };

  const words = normText.split(" ").filter((w) => w.length >= 2);
  const addFeature = (key, w) => {
    weights.set(key, (weights.get(key) || 0) + w);
  };

  // Unigramas e bigramas de palavras
  for (let i = 0; i < words.length; i++) {
    addFeature(`w:${words[i]}`, 1.6);
    if (i + 1 < words.length) {
      addFeature(`b:${words[i]}_${words[i + 1]}`, 2.0);
    }
  }

  // 4-gramas de caracteres (resiliente a pequenas variações de escrita ou ruído de OCR)
  const compact = normText.slice(0, 320);
  if (compact.length >= 4) {
    const step = compact.length > 180 ? 2 : 1;
    for (let i = 0; i <= compact.length - 4; i += step) {
      const g = compact.slice(i, i + 4);
      if (g.trim().length >= 3) {
        addFeature(`c:${g}`, 0.75);
      }
    }
  }

  let sqSum = 0;
  for (const v of weights.values()) {
    sqSum += v * v;
  }

  return {
    weights,
    norm: Math.sqrt(sqSum),
    normText,
  };
}

function cosineSimilarity(vecA, vecB) {
  if (!vecA.norm || !vecB.norm) return 0;
  if (vecA.normText && vecA.normText === vecB.normText) return 1.0;

  const [smaller, larger] =
    vecA.weights.size <= vecB.weights.size ? [vecA.weights, vecB.weights] : [vecB.weights, vecA.weights];

  let dot = 0;
  for (const [k, v] of smaller.entries()) {
    const lv = larger.get(k);
    if (lv !== undefined) {
      dot += v * lv;
    }
  }
  return dot / (vecA.norm * vecB.norm);
}

function softmax(logits) {
  const maxL = Math.max(...logits);
  const exps = logits.map((x) => Math.exp(x - maxL));
  const sum = exps.reduce((a, b) => a + b, 0);
  return exps.map((e) => e / sum);
}

function decideFromProbs(probs, cfg) {
  const pLegit = probs[3];
  const pManip = 1.0 - pLegit;
  const bestManipIdx = [0, 1, 2].reduce((best, idx) => (probs[idx] > probs[best] ? idx : best), 0);
  const bestManipProb = probs[bestManipIdx];
  const ativar = pManip >= cfg.thresh_manip && bestManipProb >= cfg.thresh_top;
  return {
    ativar,
    taticaIdx: ativar ? bestManipIdx : 3,
    tatica: ativar ? cfg.classes[bestManipIdx] : "legitimo",
    pManip,
    pLegit,
    bestManipIdx,
    bestManipProb,
  };
}

export class PersonalAdapter {
  constructor() {
    this.enabled = true;
    this.entries = [];
    this.userBias = [0, 0, 0, 0];
    this.fpCount = 0;
    this.fnCount = 0;
  }

  setEnabled(flag) {
    this.enabled = Boolean(flag);
  }

  updateFeedbackLog(feedbackLog) {
    const log = Array.isArray(feedbackLog) ? feedbackLog : [];
    const entries = [];
    const fpByClass = [0, 0, 0];
    const fnByClass = [0, 0, 0];
    let totalFP = 0;
    let totalFN = 0;

    for (const item of log) {
      const trecho = String(item?.trecho || "").trim();
      if (trecho.length < 6) continue;

      const tipo = item?.tipo === "FALSE_NEGATIVE" ? "FALSE_NEGATIVE" : "FALSE_POSITIVE";
      const tatica = item?.tatica || item?.tatica_contestada || "";
      const taticaIdx = CLASSES.indexOf(tatica);
      const vec = vectorizeText(trecho);
      if (!vec.norm) continue;

      entries.push({
        id: item?.id || null,
        tipo,
        tatica,
        taticaIdx,
        vec,
      });

      if (tipo === "FALSE_POSITIVE") {
        totalFP++;
        if (taticaIdx >= 0 && taticaIdx < 3) fpByClass[taticaIdx]++;
      } else {
        totalFN++;
        if (taticaIdx >= 0 && taticaIdx < 3) fnByClass[taticaIdx]++;
      }
    }

    const userBias = [0, 0, 0, 0];
    for (let i = 0; i < 3; i++) {
      const net = fnByClass[i] - fpByClass[i];
      userBias[i] = Number((Math.tanh(net / 6.0) * MAX_TACTIC_BIAS).toFixed(4));
    }
    const netLegit = totalFP - totalFN;
    userBias[3] = Number((Math.tanh(netLegit / 8.0) * MAX_LEGIT_BIAS).toFixed(4));

    this.entries = entries;
    this.userBias = userBias;
    this.fpCount = totalFP;
    this.fnCount = totalFN;
  }

  getSummary() {
    return {
      enabled: this.enabled,
      memoryCount: this.entries.length,
      fpCount: this.fpCount,
      fnCount: this.fnCount,
      userBias: [...this.userBias],
    };
  }

  /**
   * Recebe os logits brutos do ModernBERT e retorna probabilidades calibradas + decisão final
   * já incorporando o perfil pessoal local (quando ativo e com histórico).
   */
  apply(cleanText, rawLogits, cfg) {
    const baseScaled = rawLogits.map(
      (z, i) => z / cfg.temperature_choice_4 + (cfg.class_bias[i] || 0.0)
    );
    const baseProbs = softmax(baseScaled);
    const baseDecision = decideFromProbs(baseProbs, cfg);

    if (!this.enabled || this.entries.length === 0) {
      return {
        probs: baseProbs,
        decision: baseDecision,
        adaptation: {
          active: false,
          applied: false,
          mode: "none",
          reason: null,
          matchedSimilarity: 0,
          memoryCount: this.entries.length,
        },
      };
    }

    const t0 = performance.now();
    const queryVec = vectorizeText(cleanText);
    const matches = [];

    if (queryVec.norm > 0) {
      for (const entry of this.entries) {
        const sim = cosineSimilarity(queryVec, entry.vec);
        if (sim >= NEIGHBOR_MIN_SIM) {
          matches.push({ entry, sim });
        }
      }
      matches.sort((a, b) => b.sim - a.sim);
    }

    const topMatch = matches[0] || null;
    const knnDelta = [0, 0, 0, 0];
    let exactOverride = null;

    if (topMatch && topMatch.sim >= EXACT_MATCH_SIM) {
      const e = topMatch.entry;
      if (e.tipo === "FALSE_POSITIVE") {
        knnDelta[3] += 4.0;
        if (e.taticaIdx >= 0 && e.taticaIdx < 3) knnDelta[e.taticaIdx] -= 3.0;
        exactOverride = { tipo: "FALSE_POSITIVE", taticaIdx: 3, sim: topMatch.sim };
      } else if (e.tipo === "FALSE_NEGATIVE" && e.taticaIdx >= 0 && e.taticaIdx < 3) {
        knnDelta[e.taticaIdx] += 4.5;
        knnDelta[3] -= 3.5;
        exactOverride = { tipo: "FALSE_NEGATIVE", taticaIdx: e.taticaIdx, sim: topMatch.sim };
      }
    } else if (matches.length > 0) {
      const topNeighbors = matches.slice(0, TOP_K);
      for (const { entry, sim } of topNeighbors) {
        const w = (sim - 0.35) / 0.5;
        if (entry.tipo === "FALSE_POSITIVE") {
          knnDelta[3] += 0.95 * w;
          if (entry.taticaIdx >= 0 && entry.taticaIdx < 3) {
            knnDelta[entry.taticaIdx] -= 0.95 * w;
          }
        } else if (entry.tipo === "FALSE_NEGATIVE" && entry.taticaIdx >= 0 && entry.taticaIdx < 3) {
          knnDelta[entry.taticaIdx] += 1.1 * w;
          knnDelta[3] -= 0.85 * w;
        }
      }
      for (let i = 0; i < 4; i++) {
        knnDelta[i] = clamp(knnDelta[i], -MAX_KNN_DELTA, MAX_KNN_DELTA);
      }
    }

    const adaptedScaled = baseScaled.map((val, i) => val + this.userBias[i] + knnDelta[i]);
    const adaptedProbs = softmax(adaptedScaled);
    let finalDecision = decideFromProbs(adaptedProbs, cfg);

    if (exactOverride) {
      if (exactOverride.tipo === "FALSE_POSITIVE") {
        finalDecision = {
          ...finalDecision,
          ativar: false,
          taticaIdx: 3,
          tatica: "legitimo",
        };
      } else {
        finalDecision = {
          ...finalDecision,
          ativar: true,
          taticaIdx: exactOverride.taticaIdx,
          tatica: cfg.classes[exactOverride.taticaIdx],
        };
      }
    }

    const decisionChanged =
      finalDecision.ativar !== baseDecision.ativar || finalDecision.tatica !== baseDecision.tatica;
    const probShift = Math.abs(finalDecision.pManip - baseDecision.pManip);

    let mode = "none";
    let reason = null;
    let applied = false;

    if (exactOverride) {
      mode = "exact_memory";
      applied = true;
      reason =
        exactOverride.tipo === "FALSE_POSITIVE"
          ? "Suprimido por correspondência no seu histórico local"
          : "Sinalizado por correspondência no seu histórico local";
    } else if (matches.length > 0 && (decisionChanged || probShift >= 0.03)) {
      mode = "knn_similarity";
      applied = true;
      reason = decisionChanged
        ? "Decisão ajustada por trechos semelhantes do seu histórico local"
        : "Confiança ajustada pelo seu histórico local";
    } else if (decisionChanged || probShift >= 0.04) {
      mode = "user_bias";
      applied = true;
      reason = "Sensibilidade ajustada pelas suas correções locais";
    }

    return {
      probs: adaptedProbs,
      decision: finalDecision,
      adaptation: {
        active: true,
        applied,
        mode,
        reason,
        decisionChanged,
        matchedSimilarity: topMatch ? Number(topMatch.sim.toFixed(3)) : 0,
        memoryCount: this.entries.length,
        adaptMs: Number((performance.now() - t0).toFixed(2)),
      },
    };
  }
}
