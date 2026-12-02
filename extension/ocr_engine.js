/**
 * Motor OCR 100% local no navegador para o FiltroSoberano.
 * Arquitetura Híbrida validada em benchmark PT-BR (Opção B):
 *   - Detector:     PP-OCRv6_det_tiny  (1,74 MB) — Fast Reject em ~50 ms para fotos sem texto
 *   - Reconhecedor: PP-OCRv6_rec_small (20,25 MB) — ~100% acentos PT-BR, 0 perda de Macro-F1
 *
 * Executa exclusivamente via onnxruntime-web (WASM SIMD multi-thread) + OffscreenCanvas,
 * sem dependências externas (sem OpenCV.js) e sem envio de imagens para servidores.
 */

const DET_LIMIT_SIDE = 640;
const DET_THRESH = 0.3;
const DET_BOX_THRESH = 0.5;
const DET_UNCLIP_RATIO = 1.6;
const MAX_BOXES_PER_IMAGE = 40;

const REC_IMG_H = 48;
const REC_MIN_W = 320;
const REC_MAX_W = 960;
const REC_BATCH_SIZE = 6;
const REC_MIN_SCORE = 0.5;

export class LocalOCREngine {
  constructor(ort) {
    this.ort = ort;
    this.detSession = null;
    this.recSession = null;
    this.vocab = null;
    this.initPromise = null;
    this.status = "idle"; // idle | loading | ready | error
    this.error = null;
  }

  async init() {
    if (this.detSession && this.recSession && this.vocab) return;
    if (this.initPromise) return this.initPromise;

    this.status = "loading";
    this.initPromise = (async () => {
      try {
        const dictResp = await fetch(chrome.runtime.getURL("model/ocr_dict.json"));
        this.vocab = await dictResp.json();

        const detUrl = chrome.runtime.getURL("model/ocr_det_tiny.onnx");
        const recUrl = chrome.runtime.getURL("model/ocr_rec_small.onnx");

        // WASM SIMD multi-thread evita recompilação de shaders WebGPU a cada dimensão dinâmica de imagem
        // e não disputa VRAM com o ModernBERT FP16 (617 MB).
        const sessionOpts = {
          executionProviders: ["wasm"],
          graphOptimizationLevel: "all",
        };

        const [detSess, recSess] = await Promise.all([
          this.ort.InferenceSession.create(detUrl, sessionOpts),
          this.ort.InferenceSession.create(recUrl, sessionOpts),
        ]);

        this.detSession = detSess;
        this.recSession = recSess;
        this.status = "ready";
        this.error = null;
        console.log(
          `[FiltroSoberano OCR] Motor híbrido pronto (PP-OCRv6 det_tiny + rec_small, vocab=${this.vocab.length})`
        );
      } catch (err) {
        this.status = "error";
        this.error = String(err?.message || err);
        this.initPromise = null;
        throw err;
      }
    })();

    return this.initPromise;
  }

  async loadBitmap(imageUrl) {
    // Tenta primeiro o cache local do navegador (zero tráfego extra para imagens já carregadas na aba)
    let resp;
    try {
      resp = await fetch(imageUrl, { cache: "force-cache" });
      if (!resp.ok) throw new Error("cache_miss");
    } catch {
      resp = await fetch(imageUrl);
    }
    if (!resp.ok) {
      throw new Error(`Falha ao ler imagem local (${resp.status})`);
    }
    const blob = await resp.blob();
    return createImageBitmap(blob);
  }

  preprocessDet(bitmap) {
    const origW = bitmap.width;
    const origH = bitmap.height;
    const maxSide = Math.max(origW, origH);
    const ratio = maxSide > DET_LIMIT_SIDE ? DET_LIMIT_SIDE / maxSide : 1.0;

    const mapW = Math.max(32, Math.round((origW * ratio) / 32) * 32);
    const mapH = Math.max(32, Math.round((origH * ratio) / 32) * 32);

    const canvas = new OffscreenCanvas(mapW, mapH);
    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    ctx.drawImage(bitmap, 0, 0, mapW, mapH);
    const rgba = ctx.getImageData(0, 0, mapW, mapH).data;

    const plane = mapW * mapH;
    const data = new Float32Array(3 * plane);
    const inv127 = 1.0 / 127.5;

    // Ordem BGR normalizada para [-1, 1] -> (px / 255 - 0.5) / 0.5 == px / 127.5 - 1.0
    for (let i = 0; i < plane; i++) {
      const p = i * 4;
      data[i] = rgba[p + 2] * inv127 - 1.0;             // B
      data[plane + i] = rgba[p + 1] * inv127 - 1.0;     // G
      data[2 * plane + i] = rgba[p] * inv127 - 1.0;     // R
    }

    return {
      tensor: new this.ort.Tensor("float32", data, [1, 3, mapH, mapW]),
      mapW,
      mapH,
      origW,
      origH,
    };
  }

  extractBoxes(probMap, mapW, mapH, origW, origH) {
    const total = mapW * mapH;
    const bin = new Uint8Array(total);
    let activePixels = 0;

    for (let i = 0; i < total; i++) {
      if (probMap[i] > DET_THRESH) {
        bin[i] = 1;
        activePixels++;
      }
    }

    // Rejeição instantânea se não houver nenhum pixel acima do limiar
    if (activePixels < 12) return [];

    // Dilatação leve 3x3 (equivale a use_dilation=true do DBNet para unir caracteres da mesma linha)
    const dilated = new Uint8Array(total);
    for (let y = 0; y < mapH; y++) {
      const rowOff = y * mapW;
      const y0 = Math.max(0, y - 1);
      const y1 = Math.min(mapH - 1, y + 1);
      for (let x = 0; x < mapW; x++) {
        if (bin[rowOff + x]) {
          const x0 = Math.max(0, x - 1);
          const x1 = Math.min(mapW - 1, x + 1);
          for (let ny = y0; ny <= y1; ny++) {
            const nRow = ny * mapW;
            for (let nx = x0; nx <= x1; nx++) {
              dilated[nRow + nx] = 1;
            }
          }
        }
      }
    }

    const visited = new Uint8Array(total);
    const queue = new Int32Array(total);
    const boxes = [];
    const scaleX = origW / mapW;
    const scaleY = origH / mapH;

    for (let start = 0; start < total; start++) {
      if (!dilated[start] || visited[start]) continue;

      let head = 0;
      let tail = 0;
      queue[tail++] = start;
      visited[start] = 1;

      let minX = start % mapW;
      let maxX = minX;
      let minY = (start / mapW) | 0;
      let maxY = minY;
      let count = 0;

      while (head < tail) {
        const cur = queue[head++];
        const cx = cur % mapW;
        const cy = (cur / mapW) | 0;
        count++;

        if (cx < minX) minX = cx;
        if (cx > maxX) maxX = cx;
        if (cy < minY) minY = cy;
        if (cy > maxY) maxY = cy;

        // 4-conectividade (já dilatado 3x3)
        if (cx > 0) {
          const n = cur - 1;
          if (dilated[n] && !visited[n]) { visited[n] = 1; queue[tail++] = n; }
        }
        if (cx + 1 < mapW) {
          const n = cur + 1;
          if (dilated[n] && !visited[n]) { visited[n] = 1; queue[tail++] = n; }
        }
        if (cy > 0) {
          const n = cur - mapW;
          if (dilated[n] && !visited[n]) { visited[n] = 1; queue[tail++] = n; }
        }
        if (cy + 1 < mapH) {
          const n = cur + mapW;
          if (dilated[n] && !visited[n]) { visited[n] = 1; queue[tail++] = n; }
        }
      }

      const compW = maxX - minX + 1;
      const compH = maxY - minY + 1;
      if (compW < 4 || compH < 3 || count < 10) continue;

      // Score médio no retângulo da caixa (modo rápido do DBNet)
      let probSum = 0;
      let probCnt = 0;
      for (let y = minY; y <= maxY; y++) {
        const rowOff = y * mapW;
        for (let x = minX; x <= maxX; x++) {
          probSum += probMap[rowOff + x];
          probCnt++;
        }
      }
      const meanScore = probCnt > 0 ? probSum / probCnt : 0;
      if (meanScore < DET_BOX_THRESH) continue;

      // Expansão unclip (fórmula DBNet: d = area * unclip_ratio / perimeter)
      const area = compW * compH;
      const perimeter = 2 * (compW + compH);
      const d = (area * DET_UNCLIP_RATIO) / perimeter;

      const ux0 = Math.max(0, minX - d * 1.15);
      const uy0 = Math.max(0, minY - d);
      const ux1 = Math.min(mapW, maxX + 1 + d * 1.15);
      const uy1 = Math.min(mapH, maxY + 1 + d);

      const ox0 = Math.max(0, Math.floor(ux0 * scaleX));
      const oy0 = Math.max(0, Math.floor(uy0 * scaleY));
      const ox1 = Math.min(origW, Math.ceil(ux1 * scaleX));
      const oy1 = Math.min(origH, Math.ceil(uy1 * scaleY));

      if (ox1 - ox0 < 6 || oy1 - oy0 < 6) continue;

      boxes.push({
        x: ox0,
        y: oy0,
        w: ox1 - ox0,
        h: oy1 - oy0,
        cy: (oy0 + oy1) * 0.5,
        score: meanScore,
      });
    }

    // Ordenação em ordem natural de leitura (linhas de cima p/ baixo, esquerda p/ direita)
    boxes.sort((a, b) => a.y - b.y || a.x - b.x);
    for (let i = 0; i < boxes.length - 1; i++) {
      for (let j = i; j >= 0; j--) {
        const cur = boxes[j + 1];
        const prev = boxes[j];
        const lineTol = Math.min(cur.h, prev.h) * 0.55;
        if (Math.abs(cur.cy - prev.cy) < lineTol && cur.x < prev.x) {
          boxes[j + 1] = prev;
          boxes[j] = cur;
        } else {
          break;
        }
      }
    }

    return boxes.slice(0, MAX_BOXES_PER_IMAGE);
  }

  async recognizeBoxes(bitmap, boxes) {
    if (!boxes.length) return [];

    // Ordenar por aspect ratio melhora eficiência do padding em lote (como no RapidOCR)
    const indexed = boxes.map((box, idx) => ({
      idx,
      box,
      resizedW: Math.min(REC_MAX_W, Math.max(16, Math.ceil((REC_IMG_H * box.w) / Math.max(1, box.h)))),
    }));
    const sorted = [...indexed].sort((a, b) => a.resizedW - b.resizedW);
    const decodedLines = new Array(boxes.length).fill("");
    const inv127 = 1.0 / 127.5;
    const vocab = this.vocab;
    const vocabSize = vocab.length;

    const cropCanvas = new OffscreenCanvas(REC_MAX_W, REC_IMG_H);
    const cropCtx = cropCanvas.getContext("2d", { willReadFrequently: true });

    for (let start = 0; start < sorted.length; start += REC_BATCH_SIZE) {
      const batch = sorted.slice(start, start + REC_BATCH_SIZE);
      const batchSize = batch.length;
      const batchW = Math.max(REC_MIN_W, batch[batchSize - 1].resizedW);
      const plane = REC_IMG_H * batchW;
      const batchData = new Float32Array(batchSize * 3 * plane); // preenchido com 0.0 (padding cinza neutro)

      for (let b = 0; b < batchSize; b++) {
        const { box, resizedW } = batch[b];
        cropCtx.clearRect(0, 0, resizedW, REC_IMG_H);
        cropCtx.drawImage(bitmap, box.x, box.y, box.w, box.h, 0, 0, resizedW, REC_IMG_H);
        const rgba = cropCtx.getImageData(0, 0, resizedW, REC_IMG_H).data;

        const baseOffset = b * 3 * plane;
        for (let y = 0; y < REC_IMG_H; y++) {
          const dstRow = y * batchW;
          const srcRow = y * resizedW;
          for (let x = 0; x < resizedW; x++) {
            const p = (srcRow + x) * 4;
            const dIdx = dstRow + x;
            batchData[baseOffset + dIdx] = rgba[p + 2] * inv127 - 1.0;                 // B
            batchData[baseOffset + plane + dIdx] = rgba[p + 1] * inv127 - 1.0;         // G
            batchData[baseOffset + 2 * plane + dIdx] = rgba[p] * inv127 - 1.0;         // R
          }
        }
      }

      const recTensor = new this.ort.Tensor("float32", batchData, [batchSize, 3, REC_IMG_H, batchW]);
      const recOut = await this.recSession.run({ x: recTensor });
      const outTensor = recOut[this.recSession.outputNames[0]];
      const outData = outTensor.data;
      const timeSteps = outTensor.dims[1];
      const numClasses = outTensor.dims[2];

      for (let b = 0; b < batchSize; b++) {
        let prevIdx = -1;
        let chars = [];
        let scoreSum = 0;
        let scoreCnt = 0;
        const batchOff = b * timeSteps * numClasses;

        for (let t = 0; t < timeSteps; t++) {
          const stepOff = batchOff + t * numClasses;
          let bestIdx = 0;
          let bestVal = outData[stepOff];
          for (let c = 1; c < numClasses; c++) {
            const v = outData[stepOff + c];
            if (v > bestVal) {
              bestVal = v;
              bestIdx = c;
            }
          }

          if (bestIdx !== 0 && bestIdx !== prevIdx) {
            if (bestIdx < vocabSize) {
              chars.push(vocab[bestIdx]);
              scoreSum += bestVal;
              scoreCnt++;
            }
          }
          prevIdx = bestIdx;
        }

        const text = chars.join("").trim();
        const meanScore = scoreCnt > 0 ? scoreSum / scoreCnt : 0;
        if (text && meanScore >= REC_MIN_SCORE) {
          decodedLines[batch[b].idx] = text;
        }
      }
    }

    return decodedLines.filter(Boolean);
  }

  cleanText(lines) {
    let text = lines.join(" ").replace(/\s+/g, " ").trim();
    if (!text) return "";
    // Se houver texto latino PT-BR, remove eventuais ideogramas CJK alucinados em cima de emojis
    if (/[A-Za-zÀ-ÿ]/.test(text)) {
      text = text.replace(/[\u3400-\u9fff\uf900-\ufaff]+/g, " ").replace(/\s+/g, " ").trim();
    }
    return text;
  }

  async recognizeImageUrl(imageUrl) {
    await this.init();
    const tTotal = performance.now();
    const bitmap = await this.loadBitmap(imageUrl);

    try {
      const tDet = performance.now();
      const { tensor, mapW, mapH, origW, origH } = this.preprocessDet(bitmap);
      const detOut = await this.detSession.run({ x: tensor });
      const probMap = detOut[this.detSession.outputNames[0]].data;
      const boxes = this.extractBoxes(probMap, mapW, mapH, origW, origH);
      const detMs = Number((performance.now() - tDet).toFixed(1));

      if (boxes.length === 0) {
        return {
          text: "",
          boxesCount: 0,
          detMs,
          recMs: 0,
          ocrMs: Number((performance.now() - tTotal).toFixed(1)),
          fastRejected: true,
        };
      }

      const tRec = performance.now();
      const lines = await this.recognizeBoxes(bitmap, boxes);
      const recMs = Number((performance.now() - tRec).toFixed(1));
      const text = this.cleanText(lines);

      return {
        text,
        boxesCount: boxes.length,
        detMs,
        recMs,
        ocrMs: Number((performance.now() - tTotal).toFixed(1)),
        fastRejected: false,
      };
    } finally {
      if (typeof bitmap.close === "function") bitmap.close();
    }
  }
}
