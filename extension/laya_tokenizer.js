/**
 * Tokenizador BPE exato (Gemma / mmBERT Metaspace + Byte Fallback) para o FiltroSoberano Web.
 * Zero dependências externas; paridade bit-a-bit com HuggingFace PreTrainedTokenizerFast.
 */
export class LayaBPETokenizer {
  constructor(bpeData) {
    this.vocab = bpeData.vocab;
    this.unkId = bpeData.unk_id ?? 3;
    this.mergeRanks = new Map();
    const merges = bpeData.merges;
    for (let i = 0; i < merges.length; i++) {
      this.mergeRanks.set(merges[i], i);
    }
    this.utf8Encoder = new TextEncoder();
    this.wordCache = new Map();
  }

  _bpeWord(word) {
    const cached = this.wordCache.get(word);
    if (cached !== undefined) return cached;

    let symbols = Array.from(word);
    while (symbols.length > 1) {
      let bestRank = Infinity;
      let bestIdx = -1;
      for (let i = 0; i < symbols.length - 1; i++) {
        const key = symbols[i] + " " + symbols[i + 1];
        const rank = this.mergeRanks.get(key);
        if (rank !== undefined && rank < bestRank) {
          bestRank = rank;
          bestIdx = i;
        }
      }
      if (bestIdx === -1) break;
      const merged = symbols[bestIdx] + symbols[bestIdx + 1];
      symbols.splice(bestIdx, 2, merged);
    }

    const ids = [];
    for (let i = 0; i < symbols.length; i++) {
      const sym = symbols[i];
      const id = this.vocab[sym];
      if (id !== undefined) {
        ids.push(id);
      } else {
        const bytes = this.utf8Encoder.encode(sym);
        for (let b = 0; b < bytes.length; b++) {
          const hex = "<0x" + bytes[b].toString(16).toUpperCase().padStart(2, "0") + ">";
          const bid = this.vocab[hex];
          ids.push(bid !== undefined ? bid : this.unkId);
        }
      }
    }

    if (this.wordCache.size > 8000) this.wordCache.clear();
    this.wordCache.set(word, ids);
    return ids;
  }

  /**
   * Equivalente exato de `tok(text, add_special_tokens=False)["input_ids"]` no Laya.
   */
  encodeState(text, maskToken = "<mask>") {
    if (!text) return [];
    const sanitized = String(text).split(maskToken).join(" ");
    // Normalizer: Replace " " -> "▁" + Pre-tokenizer Metaspace(prepend_scheme="always", split=true)
    const replaced = "▁" + sanitized.replace(/ /g, "▁");
    // Split mantendo cada "▁" no início da fatia (idêntico ao Metaspace split=True do Rust tokenizers)
    const parts = replaced.match(/▁[^▁]*|[^▁]+/g) || [];
    const out = [];
    for (let i = 0; i < parts.length; i++) {
      const wIds = this._bpeWord(parts[i]);
      for (let j = 0; j < wIds.length; j++) {
        out.push(wIds[j]);
      }
    }
    return out;
  }

  /**
   * Monta os tensores exatos do `DecisionModel` para uma postagem.
   */
  buildSequence(text, cfg) {
    const headIds = cfg.head_ids;
    const room = Math.max(0, cfg.max_len - headIds.length - 1);
    const stateIds = this.encodeState(text, cfg.mask_token).slice(0, room);
    const inputIds = [...headIds, ...stateIds, cfg.sep_token_id].slice(0, cfg.max_len);
    const markers = cfg.markers.filter((m) => m < cfg.max_len);
    return { inputIds, markers };
  }
}
