/**
 * Content Script Minimalista do FiltroSoberano.
 * - Varredura inteligente apenas dos posts e imagens visíveis na tela (IntersectionObserver)
 * - Suporte a X/Twitter, Bluesky, Reddit, WhatsApp Web, Telegram, YouTube, portais BR e página de teste
 * - Marca textos com fundo vermelho clarinho e imagens manipulativas com contorno suave, exibindo detalhes no hover
 * - Ocultação configurável acima de um limiar de certeza da IA (aviso compacto ou ocultação completa)
 * - OCR local sob demanda (clique direito na imagem) ou automático de baixa prioridade (nunca atrasa textos)
 * - Análise sob demanda (Alt+S / Clique Direito) e sinalização manual de falsos negativos
 */

(() => {
  if (window.__filtroSoberanoInjected) return;
  window.__filtroSoberanoInjected = true;

  let settings = {
    enabled: true,
    autoScan: true,
    ocrEnabled: true,
    hideHighConfidence: false,
    hideThreshold: 90,
    hideMode: "compact", // "compact" | "complete"
  };

  const CATALOGO_LOCAL = {
    panico_moral: {
      titulo: "Pânico Moral / Urgência Fabricada",
      curto: "Pânico Moral",
      explicacao:
        "Esta postagem recorre a alarme emocional, ameaça exagerada ou pressão de urgência para induzir compartilhamento por impulso antes da verificação factual.",
    },
    ataque_pessoal: {
      titulo: "Ataque Pessoal (Ad Hominem)",
      curto: "Ataque Pessoal",
      explicacao:
        "Esta postagem ataca ou desqualifica pessoalmente o interlocutor ou grupo em vez de apresentar argumentos verificáveis sobre o tema debatido.",
    },
    falso_dilema: {
      titulo: "Falso Dilema (Bifurcação Forçada)",
      curto: "Falso Dilema",
      explicacao:
        "Esta postagem reduz um problema complexo a apenas dois extremos opostos, ocultando nuances e alternativas intermediárias legítimas.",
    },
  };

  // Seletores de blocos de postagem nas principais redes sociais, mensageiros e portais BR
  const POST_SELECTORS = [
    '[data-testid="tweetText"]',                    // X / Twitter
    '[data-testid="postText"]',                     // Bluesky
    '[data-filtrosoberano-post]',                   // Página de teste / integração direta
    'shreddit-post [slot="text-body"] p',           // Reddit novo (por parágrafo)
    'shreddit-post [slot="text-body"]',             // Reddit posts curtos sem <p>
    'shreddit-comment [slot="comment"] p',          // Comentários Reddit (por parágrafo)
    '[data-click-id="text"] p',                     // Reddit layout alternativo
    'div.copyable-text span.selectable-text',       // WhatsApp Web clássico
    'span._ao3e.selectable-text',                   // WhatsApp Web atual
    '[data-pre-plain-text] span.selectable-text',   // WhatsApp Web encaminhadas/citações
    '.message .text-content',                       // Telegram Web A
    '.bubble-content .message',                     // Telegram Web K
    '#content-text.ytd-comment-renderer',           // YouTube comentários
    'ytd-comment-view-model #content-text',         // YouTube novo
    '[data-ad-preview="message"]',                  // Facebook feed principal
    'div[role="article"] div[dir="auto"]',          // Facebook / Instagram / Threads comentários e posts
    '._a9zs',                                       // Instagram legendas/comentários
    '.update-components-text',                      // LinkedIn feed
    '.content-text__container',                     // G1 / Globo
    'article p',                                    // Portais de notícias / blogs
    'main p',                                       // Portais sem tag <article> (UOL, Terra, etc.)
    'blockquote',                                   // Citações destacadas
  ].join(", ");

  // Seletores de imagens de conteúdo (exclui avatares e ícones por filtro de dimensão)
  const IMAGE_SELECTORS = [
    'img[data-filtrosoberano-img]',                 // Página de teste / integração direta
    '[data-testid="tweetPhoto"] img',               // X / Twitter fotos e memes
    'article img',                                  // Feeds modernos (X, Instagram, Facebook, Bluesky, portais)
    'div[role="article"] img',                      // Facebook / Instagram / Threads
    'shreddit-post img',                            // Reddit posts com imagem/meme
    '.message img',                                 // Telegram Web
    'main img',                                     // Portais e blogs
  ].join(", ");

  // Containers de card completo para o modo "Ocultar tudo (sem placeholder)"
  const POST_CONTAINER_SELECTORS = [
    ".post-card",
    'article[data-testid="tweet"]',
    'div[data-testid="feedItem"]',
    "shreddit-comment",
    "ytd-comment-thread-renderer",
    "ytd-comment-renderer",
    ".feed-shared-update-v2",
  ].join(", ");

  const elementResultMap = new WeakMap();
  const flaggedElements = new Set();
  const processedElements = new WeakSet();
  const processedImages = new WeakSet();
  const userRevealed = new WeakSet();

  const pendingVisibleQueue = [];
  const pendingVisibleImageQueue = [];
  let isProcessingQueue = false;
  let isProcessingImageQueue = false;
  let activeHoverTarget = null;
  let hideTooltipTimer = null;

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  // Criar tooltip único reutilizável
  const tooltip = document.createElement("div");
  tooltip.id = "fs-hover-tooltip";
  tooltip.innerHTML = `
    <div class="fs-tt-header">
      <span class="fs-tt-title"></span>
      <span class="fs-tt-meta"></span>
    </div>
    <div class="fs-tt-desc"></div>
    <div class="fs-tt-ocr-excerpt"></div>
    <div class="fs-tt-personal"></div>
    <div class="fs-tt-actions">
      <button type="button" class="fs-btn-rehide">Ocultar novamente</button>
      <button type="button" class="fs-btn-dismiss">Não é manipulação (remover marcação)</button>
    </div>
  `;
  document.documentElement.appendChild(tooltip);

  const toast = document.createElement("div");
  toast.id = "fs-selection-toast";
  document.documentElement.appendChild(toast);
  let toastTimer = null;
  let toastHovered = false;

  toast.addEventListener("mouseenter", () => {
    toastHovered = true;
    if (toastTimer) clearTimeout(toastTimer);
  });

  toast.addEventListener("mouseleave", () => {
    toastHovered = false;
    scheduleHideToast(3500);
  });

  tooltip.addEventListener("mouseenter", () => {
    if (hideTooltipTimer) clearTimeout(hideTooltipTimer);
  });

  tooltip.addEventListener("mouseleave", () => {
    scheduleHideTooltip();
  });

  function lerp(a, b, t) {
    return a + (b - a) * Math.max(0, Math.min(1, t));
  }

  /**
   * Escala contínua de cor por certeza da IA:
   * - Até 90% (< 90%): tons de amarelo
   * - 90% a 95% (90% <= pct < 95%): tons de laranja
   * - 95% a 100% (>= 95%): tons de vermelho
   */
  function getConfidencePalette(prob) {
    const rawPct = Math.max(0, Math.min(100, (Number(prob) || 0) * 100));
    const pct = Math.round(rawPct);

    let tier, r, g, b, bgAlpha, ttTitle;
    if (pct < 90) {
      tier = "yellow";
      const t = (rawPct - 69) / (90 - 69);
      r = Math.round(lerp(250, 245, t));
      g = Math.round(lerp(204, 158, t));
      b = Math.round(lerp(21, 11, t));
      bgAlpha = lerp(0.18, 0.28, t);
      ttTitle = "#fde047";
    } else if (pct < 95) {
      tier = "orange";
      const t = (rawPct - 90) / (95 - 90);
      r = Math.round(lerp(251, 234, t));
      g = Math.round(lerp(146, 88, t));
      b = Math.round(lerp(60, 12, t));
      bgAlpha = lerp(0.18, 0.27, t);
      ttTitle = "#fdba74";
    } else {
      tier = "red";
      const t = (rawPct - 95) / (100 - 95);
      r = Math.round(lerp(248, 220, t));
      g = Math.round(lerp(113, 38, t));
      b = Math.round(lerp(113, 38, t));
      bgAlpha = lerp(0.18, 0.28, t);
      ttTitle = "#fca5a5";
    }

    const hoverAlpha = Math.min(0.4, bgAlpha + 0.09);
    return {
      tier,
      bg: `rgba(${r}, ${g}, ${b}, ${bgAlpha.toFixed(3)})`,
      bgHover: `rgba(${r}, ${g}, ${b}, ${hoverAlpha.toFixed(3)})`,
      outline: `rgba(${r}, ${g}, ${b}, 0.78)`,
      outlineHover: `rgba(${r}, ${g}, ${b}, 0.96)`,
      accent: `rgb(${r}, ${g}, ${b})`,
      ttBorder: `rgba(${r}, ${g}, ${b}, 0.55)`,
      ttTitle,
      placeholderBg: `rgba(${r}, ${g}, ${b}, 0.08)`,
      placeholderBorder: `rgba(${r}, ${g}, ${b}, 0.30)`,
    };
  }

  function applyPaletteToElement(el, palette) {
    el.style.setProperty("--fs-bg", palette.bg);
    el.style.setProperty("--fs-bg-hover", palette.bgHover);
    el.style.setProperty("--fs-outline", palette.outline);
    el.style.setProperty("--fs-outline-hover", palette.outlineHover);
  }

  function clearPaletteFromElement(el) {
    el.style.removeProperty("--fs-bg");
    el.style.removeProperty("--fs-bg-hover");
    el.style.removeProperty("--fs-outline");
    el.style.removeProperty("--fs-outline-hover");
  }

  function scheduleHideToast(delayMs = 5500) {
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      if (!toastHovered) {
        toast.style.display = "none";
      }
    }, delayMs);
  }

  function showToast(html, variant = "flag", durationMs = 5500, accentColor = null) {
    if (toastTimer) clearTimeout(toastTimer);
    if (variant === "ok") {
      toast.className = "fs-toast-ok";
      toast.style.removeProperty("--fs-toast-accent");
    } else if (variant === "info") {
      toast.className = "fs-toast-info";
      toast.style.removeProperty("--fs-toast-accent");
    } else {
      toast.className = "";
      if (accentColor) {
        toast.style.setProperty("--fs-toast-accent", accentColor);
      } else {
        toast.style.removeProperty("--fs-toast-accent");
      }
    }
    toast.innerHTML = html;
    toast.style.display = "block";
    scheduleHideToast(durationMs);
  }

  function maybeNotifyDonationMilestone(resp) {
    if (!resp?.shouldSuggestDonation) return;
    showToast(
      `<strong>${resp.feedbackCount} contribuições salvas localmente</strong>` +
        `<span class="fs-toast-sub">Abra o painel do FiltroSoberano se quiser revisar e exportar esse lote para ajudar a melhorar o modelo (100% opcional).</span>`,
      "info",
      7500
    );
  }

  function findCompleteHideTarget(el) {
    const container = el.closest(POST_CONTAINER_SELECTORS);
    if (container && container !== document.body && container !== document.documentElement) {
      const innerPosts = container.querySelectorAll(POST_SELECTORS);
      if (innerPosts.length <= 2) {
        return container;
      }
    }
    return el;
  }

  function shouldHideElement(el, info) {
    if (!settings.enabled || !settings.hideHighConfidence) return false;
    if (!info || !info.result?.exibir_nudge || info.userMarked) return false;
    if (info.isImage && !settings.ocrEnabled) return false;
    if (userRevealed.has(el)) return false;
    const pct = Math.round((info.result.probabilidade_manipulacao || 0) * 100);
    return pct >= Number(settings.hideThreshold || 90);
  }

  function clearElementVisualState(el, info) {
    el.classList.remove("fs-marked-manipulative");
    el.classList.remove("fs-marked-image");
    el.classList.remove("fs-hidden-el");
    clearPaletteFromElement(el);
    if (info?.hiddenTarget) {
      info.hiddenTarget.classList.remove("fs-hidden-el");
      info.hiddenTarget = null;
    }
    if (info?.placeholder) {
      info.placeholder.remove();
      info.placeholder = null;
    }
  }

  function bindHoverOnce(el) {
    if (el.dataset.fsHoverBound) return;
    el.dataset.fsHoverBound = "1";
    el.addEventListener("mouseenter", () => showTooltipForElement(el));
    el.addEventListener("mouseleave", () => scheduleHideTooltip());
  }

  function renderElementState(el) {
    const info = elementResultMap.get(el);
    if (!info || !el.isConnected) {
      if (info?.placeholder) info.placeholder.remove();
      flaggedElements.delete(el);
      return;
    }

    clearElementVisualState(el, info);

    if (!settings.enabled) return;
    if (info.isImage && !settings.ocrEnabled && !info.manualTrigger) return;

    const palette = getConfidencePalette(info.result.probabilidade_manipulacao);

    if (shouldHideElement(el, info)) {
      if (settings.hideMode === "complete") {
        const target = findCompleteHideTarget(el);
        target.classList.add("fs-hidden-el");
        info.hiddenTarget = target;
      } else {
        el.classList.add("fs-hidden-el");
        info.hiddenTarget = el;

        const pct = Math.round((info.result.probabilidade_manipulacao || 0) * 100);
        const labelCurto =
          CATALOGO_LOCAL[info.result.tatica]?.curto ||
          info.result.nudge?.titulo ||
          info.result.tatica;

        const placeholder = document.createElement("div");
        placeholder.className = "fs-compact-placeholder";
        placeholder.dataset.fsPlaceholder = "1";
        placeholder.style.setProperty("--fs-accent", palette.accent);
        placeholder.style.setProperty("--fs-placeholder-bg", palette.placeholderBg);
        placeholder.style.setProperty("--fs-placeholder-border", palette.placeholderBorder);

        const textSpan = document.createElement("span");
        textSpan.className = "fs-cp-text";
        const kindLabel = info.isImage ? "Imagem ocultada" : "Trecho ocultado";
        textSpan.textContent = `${kindLabel} pelo FiltroSoberano (${pct}% · ${labelCurto})`;

        const btnShow = document.createElement("button");
        btnShow.type = "button";
        btnShow.className = "fs-cp-btn";
        btnShow.textContent = "Mostrar";
        btnShow.addEventListener("click", (e) => {
          e.stopPropagation();
          userRevealed.add(el);
          renderElementState(el);
        });

        placeholder.appendChild(textSpan);
        placeholder.appendChild(btnShow);
        if (el.parentNode) {
          el.parentNode.insertBefore(placeholder, el);
          info.placeholder = placeholder;
        }
      }
      return;
    }

    applyPaletteToElement(el, palette);
    el.classList.add(info.isImage ? "fs-marked-image" : "fs-marked-manipulative");
    bindHoverOnce(el);
  }

  function reapplyAllElements() {
    tooltip.classList.remove("fs-visible");
    tooltip.style.display = "none";
    for (const el of Array.from(flaggedElements)) {
      renderElementState(el);
    }
  }

  tooltip.querySelector(".fs-btn-rehide").addEventListener("click", () => {
    if (!activeHoverTarget) return;
    const el = activeHoverTarget;
    userRevealed.delete(el);
    tooltip.classList.remove("fs-visible");
    tooltip.style.display = "none";
    activeHoverTarget = null;
    renderElementState(el);
  });

  tooltip.querySelector(".fs-btn-dismiss").addEventListener("click", async () => {
    if (!activeHoverTarget) return;
    const el = activeHoverTarget;
    const info = elementResultMap.get(el);
    clearElementVisualState(el, info);
    elementResultMap.delete(el);
    flaggedElements.delete(el);
    userRevealed.delete(el);
    tooltip.classList.remove("fs-visible");
    tooltip.style.display = "none";
    activeHoverTarget = null;

    if (!info) return;

    if (info.userMarked) {
      if (info.feedbackId) {
        chrome.runtime.sendMessage({
          type: "REMOVE_FEEDBACK_ITEM",
          id: info.feedbackId,
        }).catch(() => {});
      }
      return;
    }

    try {
      const resp = await chrome.runtime.sendMessage({
        type: "RECORD_FALSE_POSITIVE",
        tatica: info.result.tatica,
        text: info.text,
        probabilidade_ia: info.result.probabilidade_manipulacao,
        origem: info.isImage ? "dismiss_ocr_image" : "dismiss_auto_scan",
      });
      maybeNotifyDonationMilestone(resp);
    } catch {
      // Ignora erro se worker estiver reiniciando
    }
  });

  function showTooltipForElement(el) {
    const info = elementResultMap.get(el);
    if (!info || !info.result?.exibir_nudge) return;
    if (hideTooltipTimer) clearTimeout(hideTooltipTimer);

    activeHoverTarget = el;
    const { result, userMarked, isImage } = info;
    const pct = Math.round((result.probabilidade_manipulacao || 0) * 100);
    const palette = getConfidencePalette(result.probabilidade_manipulacao);
    tooltip.style.setProperty("--fs-tt-border", palette.ttBorder);
    tooltip.style.setProperty("--fs-tt-title", palette.ttTitle);
    tooltip.querySelector(".fs-tt-title").textContent = result.nudge?.titulo || result.tatica;

    if (userMarked) {
      tooltip.querySelector(".fs-tt-meta").textContent = "Sinalizado por você";
    } else if (isImage && typeof result.ocr_ms === "number") {
      tooltip.querySelector(".fs-tt-meta").textContent =
        `${pct}% · OCR ${Math.round(result.ocr_ms)}ms + IA ${Math.round(result.latencia_ms || 0)}ms`;
    } else {
      tooltip.querySelector(".fs-tt-meta").textContent = `${pct}% · ${Math.round(result.latencia_ms || 0)} ms`;
    }

    tooltip.querySelector(".fs-tt-desc").textContent = result.nudge?.explicacao || "";

    const ocrExcerptEl = tooltip.querySelector(".fs-tt-ocr-excerpt");
    if (isImage && info.text) {
      const snippet = info.text.length > 140 ? info.text.slice(0, 140) + "…" : info.text;
      ocrExcerptEl.textContent = `Texto lido na imagem: "${snippet}"`;
      ocrExcerptEl.classList.add("fs-show");
    } else {
      ocrExcerptEl.textContent = "";
      ocrExcerptEl.classList.remove("fs-show");
    }

    const personalEl = tooltip.querySelector(".fs-tt-personal");
    if (!userMarked && result.personal_adaptation?.applied && result.personal_adaptation?.reason) {
      personalEl.textContent = `✦ ${result.personal_adaptation.reason}`;
      personalEl.classList.add("fs-show");
    } else {
      personalEl.textContent = "";
      personalEl.classList.remove("fs-show");
    }

    const btnDismiss = tooltip.querySelector(".fs-btn-dismiss");
    btnDismiss.textContent = userMarked
      ? "Remover marcação manual"
      : "Não é manipulação (remover marcação)";

    const btnRehide = tooltip.querySelector(".fs-btn-rehide");
    const canRehide =
      settings.hideHighConfidence &&
      !userMarked &&
      userRevealed.has(el) &&
      pct >= Number(settings.hideThreshold || 90);
    btnRehide.classList.toggle("fs-show", canRehide);

    tooltip.style.display = "block";
    const rect = el.getBoundingClientRect();
    const ttRect = tooltip.getBoundingClientRect();

    let top = rect.top - ttRect.height - 8;
    if (top < 8) {
      top = Math.min(window.innerHeight - ttRect.height - 8, rect.bottom + 8);
    }
    let left = Math.max(8, Math.min(rect.left, window.innerWidth - ttRect.width - 12));

    tooltip.style.top = `${top}px`;
    tooltip.style.left = `${left}px`;
    requestAnimationFrame(() => tooltip.classList.add("fs-visible"));
  }

  function scheduleHideTooltip() {
    if (hideTooltipTimer) clearTimeout(hideTooltipTimer);
    hideTooltipTimer = setTimeout(() => {
      tooltip.classList.remove("fs-visible");
      setTimeout(() => {
        if (!tooltip.classList.contains("fs-visible")) {
          tooltip.style.display = "none";
        }
      }, 150);
    }, 220);
  }

  function extractCleanText(el) {
    return (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
  }

  function applyAnalysisToElement(el, text, result, opts = {}) {
    if (!result || !result.exibir_nudge) return;
    const prev = elementResultMap.get(el);
    if (prev) clearElementVisualState(el, prev);

    elementResultMap.set(el, {
      text,
      result,
      userMarked: Boolean(opts.userMarked),
      isImage: Boolean(opts.isImage),
      manualTrigger: Boolean(opts.manualTrigger),
      feedbackId: opts.feedbackId || null,
      placeholder: null,
      hiddenTarget: null,
    });
    flaggedElements.add(el);
    renderElementState(el);
  }

  function resolveSelectionElement() {
    const sel = window.getSelection();
    const node = sel?.anchorNode || sel?.focusNode;
    if (!node) return null;
    const baseEl = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
    if (!baseEl || baseEl === document.body || baseEl === document.documentElement) return null;

    const matchedPost = baseEl.closest(POST_SELECTORS);
    if (matchedPost && matchedPost !== document.body && matchedPost !== document.documentElement) {
      return matchedPost;
    }

    const len = (baseEl.textContent || "").trim().length;
    if (len > 0 && len <= 2000) {
      return baseEl;
    }
    return null;
  }

  async function flagTextAsManipulation(rawText, tatica, anchorEl, origem, prevProb = null, isImage = false) {
    const text = String(rawText || "").trim();
    const cat = CATALOGO_LOCAL[tatica] || CATALOGO_LOCAL.panico_moral;
    if (!text) return;

    let resp = null;
    try {
      resp = await chrome.runtime.sendMessage({
        type: "RECORD_FALSE_NEGATIVE",
        tatica,
        text,
        origem,
        probabilidade_ia: prevProb,
      });
    } catch {
      // Ignora erro se worker estiver reiniciando
    }

    const syntheticResult = {
      exibir_nudge: true,
      tatica,
      probabilidade_manipulacao: 1.0,
      confianca_tatica: 1.0,
      nudge: {
        titulo: cat.titulo,
        explicacao: cat.explicacao,
      },
      latencia_ms: 0,
    };

    if (anchorEl && anchorEl.isConnected && anchorEl !== document.body && anchorEl !== document.documentElement) {
      applyAnalysisToElement(anchorEl, text, syntheticResult, {
        userMarked: true,
        isImage,
        manualTrigger: true,
        feedbackId: resp?.id || null,
      });
    }

    if (resp?.shouldSuggestDonation) {
      maybeNotifyDonationMilestone(resp);
    } else {
      showToast(
        `<strong>Sinalizado como ${escapeHtml(cat.curto)}</strong>` +
          `<span class="fs-toast-sub">Salvo localmente (${resp?.feedbackCount || 1} contribuição${(resp?.feedbackCount || 1) === 1 ? "" : "ões"}). Nada é enviado sem sua autorização.</span>`,
        "flag",
        5000
      );
    }
  }

  // ==================== Fila de Varredura de Textos (Prioridade Alta) ====================

  async function processQueue() {
    if (isProcessingQueue) return;
    isProcessingQueue = true;

    while (pendingVisibleQueue.length > 0) {
      if (!settings.enabled || !settings.autoScan) {
        pendingVisibleQueue.length = 0;
        break;
      }

      // Prioridade LIFO: analisa primeiro o post para o qual o usuário está olhando agora
      const el = pendingVisibleQueue.pop();
      if (!el || !el.isConnected) continue;

      const rect = el.getBoundingClientRect();
      const stillNearViewport = rect.bottom >= -120 && rect.top <= window.innerHeight + 220;
      if (!stillNearViewport) {
        processedElements.delete(el);
        continue;
      }

      const text = extractCleanText(el);
      if (text.length < 20 || text.length > 1500) continue;

      try {
        const resp = await chrome.runtime.sendMessage({ type: "ANALYZE_POST", text });
        if (resp?.ok && resp.result) {
          applyAnalysisToElement(el, text, resp.result);
        }
      } catch {
        // Aba recarregada ou worker reiniciando
      }
    }

    isProcessingQueue = false;
  }

  const viewportObserver = new IntersectionObserver(
    (entries) => {
      if (!settings.enabled || !settings.autoScan) return;
      for (const entry of entries) {
        if (entry.isIntersecting && !processedElements.has(entry.target)) {
          processedElements.add(entry.target);
          if (pendingVisibleQueue.length > 25) {
            pendingVisibleQueue.shift();
          }
          pendingVisibleQueue.push(entry.target);
        }
      }
      processQueue();
    },
    { rootMargin: "80px 0px 120px 0px", threshold: 0.15 }
  );

  // ==================== Fila de Varredura OCR de Imagens (Prioridade Baixa) ====================

  function isCandidateImage(img) {
    if (!img || img.tagName !== "IMG") return false;
    const src = img.currentSrc || img.src || "";
    if (!src) return false;
    if (src.startsWith("data:image/svg") || /\.svg(\?|$)/i.test(src)) return false;
    if (img.closest('[data-testid="Tweet-User-Avatar"], [data-testid="UserAvatar-Container"]')) return false;

    const rect = img.getBoundingClientRect();
    const w = Math.max(img.naturalWidth || 0, Math.round(rect.width || 0));
    const h = Math.max(img.naturalHeight || 0, Math.round(rect.height || 0));
    if (w < 180 || h < 120) return false;
    if (rect.width > 0 && rect.height > 0 && (rect.width < 130 || rect.height < 90)) return false;
    return true;
  }

  async function processImageQueue() {
    if (isProcessingImageQueue) return;
    isProcessingImageQueue = true;

    while (pendingVisibleImageQueue.length > 0) {
      if (!settings.enabled || !settings.autoScan || !settings.ocrEnabled) {
        pendingVisibleImageQueue.length = 0;
        break;
      }

      const img = pendingVisibleImageQueue.pop();
      if (!img || !img.isConnected) continue;

      const rect = img.getBoundingClientRect();
      const stillNearViewport = rect.bottom >= -150 && rect.top <= window.innerHeight + 250;
      if (!stillNearViewport) {
        processedImages.delete(img);
        continue;
      }

      if (!img.complete) {
        await new Promise((r) => {
          img.addEventListener("load", r, { once: true });
          img.addEventListener("error", r, { once: true });
          setTimeout(r, 1500);
        });
      }

      if (!isCandidateImage(img)) continue;
      const imageUrl = img.currentSrc || img.src;
      if (!imageUrl) continue;

      try {
        const resp = await chrome.runtime.sendMessage({
          type: "ANALYZE_IMAGE",
          imageUrl,
          priority: "low",
        });
        if (resp?.ok && resp.result && !resp.result.dropped && resp.result.exibir_nudge) {
          applyAnalysisToElement(img, resp.result.ocr_text || "", resp.result, { isImage: true });
        }
      } catch {
        // Ignora falhas transitórias
      }
    }

    isProcessingImageQueue = false;
  }

  const imageViewportObserver = new IntersectionObserver(
    (entries) => {
      if (!settings.enabled || !settings.autoScan || !settings.ocrEnabled) return;
      for (const entry of entries) {
        if (entry.isIntersecting && !processedImages.has(entry.target)) {
          processedImages.add(entry.target);
          if (pendingVisibleImageQueue.length >= 10) {
            pendingVisibleImageQueue.shift();
          }
          pendingVisibleImageQueue.push(entry.target);
        }
      }
      processImageQueue();
    },
    { rootMargin: "40px 0px 80px 0px", threshold: 0.2 }
  );

  function scanCandidateNodes(root = document) {
    if (!settings.enabled || !settings.autoScan) return;
    if (!root.querySelectorAll) return;

    const nodes = root.querySelectorAll(POST_SELECTORS);
    for (const node of nodes) {
      if (!node.dataset.fsObserved && !node.dataset.fsPlaceholder) {
        if (node.querySelector(POST_SELECTORS)) continue;
        const len = (node.textContent || "").trim().length;
        if (len >= 20 && len <= 1500) {
          node.dataset.fsObserved = "1";
          viewportObserver.observe(node);
        }
      }
    }

    if (settings.ocrEnabled) {
      const imgs = root.querySelectorAll(IMAGE_SELECTORS);
      for (const img of imgs) {
        if (!img.dataset.fsImgObserved) {
          img.dataset.fsImgObserved = "1";
          imageViewportObserver.observe(img);
        }
      }
    }
  }

  let mutationTimer = null;
  const domObserver = new MutationObserver(() => {
    if (!settings.enabled || !settings.autoScan) return;
    if (mutationTimer) return;
    mutationTimer = setTimeout(() => {
      mutationTimer = null;
      scanCandidateNodes(document);
    }, 350);
  });

  function renderLegitimateToastWithFlagOption(text, latencyLabel, probManip, anchorEl, origem, isImage = false, extraSub = "") {
    showToast(
      `<strong>Nenhum marcador manipulativo</strong> (Legítimo · ${escapeHtml(latencyLabel)})` +
        `<span class="fs-toast-sub">${extraSub}O modelo estimou ${Math.round((probManip || 0) * 100)}% de manipulação.</span>` +
        `<button type="button" class="fs-toast-link" id="fs-toast-open-flag">Discorda? Sinalizar manipulação</button>` +
        `<div class="fs-toast-tactics" id="fs-toast-tactics">` +
        `  <button type="button" class="fs-toast-tactic-btn" data-tatica="panico_moral">Pânico Moral</button>` +
        `  <button type="button" class="fs-toast-tactic-btn" data-tatica="ataque_pessoal">Ataque Pessoal</button>` +
        `  <button type="button" class="fs-toast-tactic-btn" data-tatica="falso_dilema">Falso Dilema</button>` +
        `</div>`,
      "ok",
      8500
    );

    const openBtn = toast.querySelector("#fs-toast-open-flag");
    const tacticsBox = toast.querySelector("#fs-toast-tactics");
    if (openBtn && tacticsBox) {
      openBtn.addEventListener("click", () => {
        tacticsBox.classList.toggle("fs-open");
        scheduleHideToast(12000);
      });
      tacticsBox.querySelectorAll(".fs-toast-tactic-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          flagTextAsManipulation(text, btn.dataset.tatica, anchorEl, origem, probManip, isImage);
        });
      });
    }
  }

  async function analyzeManualSelection(rawText) {
    const text = String(rawText || "").trim();
    if (!text) return;

    const anchorEl = resolveSelectionElement();

    showToast("Analisando trecho localmente...", "ok", 10000);
    try {
      const resp = await chrome.runtime.sendMessage({ type: "ANALYZE_POST", text });
      if (!resp?.ok || !resp.result) {
        showToast("Erro ao analisar trecho: " + escapeHtml(resp?.error || "motor indisponível"), "flag");
        return;
      }

      const r = resp.result;
      if (r.exibir_nudge) {
        if (anchorEl) {
          userRevealed.add(anchorEl);
          applyAnalysisToElement(anchorEl, text, r);
        }
        const palette = getConfidencePalette(r.probabilidade_manipulacao);
        showToast(
          `<strong>${escapeHtml(r.nudge?.titulo || r.tatica)}</strong> (${Math.round(r.probabilidade_manipulacao * 100)}% · ${Math.round(r.latencia_ms)} ms)` +
            `<span class="fs-toast-sub">${escapeHtml(r.nudge?.explicacao || "")}</span>`,
          "flag",
          6500,
          palette.accent
        );
      } else {
        renderLegitimateToastWithFlagOption(
          text,
          `${Math.round(r.latencia_ms)} ms`,
          r.probabilidade_manipulacao,
          anchorEl,
          "manual_toast",
          false
        );
      }
    } catch {
      showToast("Falha na comunicação com o motor local.", "flag");
    }
  }

  async function analyzeManualImage(imageUrl) {
    if (!imageUrl) return;
    const matchedImg = Array.from(document.querySelectorAll("img")).find(
      (img) => img.currentSrc === imageUrl || img.src === imageUrl
    ) || null;

    showToast("Lendo texto da imagem via OCR local...", "info", 15000);
    try {
      const resp = await chrome.runtime.sendMessage({
        type: "ANALYZE_IMAGE",
        imageUrl,
        priority: "high",
      });

      if (!resp?.ok || !resp.result) {
        showToast("Erro no OCR local: " + escapeHtml(resp?.error || "falha ao ler imagem"), "flag");
        return;
      }

      const r = resp.result;
      if (r.ocr_fast_rejected || !r.ocr_text || r.ocr_text.length < 15) {
        showToast(
          `<strong>Nenhum texto relevante na imagem</strong> (Fast-Reject · ${Math.round(r.ocr_ms || 0)} ms)` +
            `<span class="fs-toast-sub">O detector local não identificou texto suficiente para análise retórica.</span>`,
          "ok",
          5000
        );
        return;
      }

      const excerpt = r.ocr_text.length > 120 ? r.ocr_text.slice(0, 120) + "…" : r.ocr_text;
      if (r.exibir_nudge) {
        if (matchedImg) {
          userRevealed.add(matchedImg);
          applyAnalysisToElement(matchedImg, r.ocr_text, r, { isImage: true, manualTrigger: true });
        }
        const palette = getConfidencePalette(r.probabilidade_manipulacao);
        showToast(
          `<strong>${escapeHtml(r.nudge?.titulo || r.tatica)}</strong> (${Math.round(r.probabilidade_manipulacao * 100)}% · OCR ${Math.round(r.ocr_ms || 0)}ms + IA ${Math.round(r.latencia_ms || 0)}ms)` +
            `<span class="fs-toast-sub">"${escapeHtml(excerpt)}"</span>` +
            `<span class="fs-toast-sub">${escapeHtml(r.nudge?.explicacao || "")}</span>`,
          "flag",
          8000,
          palette.accent
        );
      } else {
        renderLegitimateToastWithFlagOption(
          r.ocr_text,
          `OCR ${Math.round(r.ocr_ms || 0)}ms + IA ${Math.round(r.latencia_ms || 0)}ms`,
          r.probabilidade_manipulacao,
          matchedImg,
          "manual_ocr_toast",
          true,
          `"${escapeHtml(excerpt)}" — `
        );
      }
    } catch {
      showToast("Falha ao comunicar com o motor OCR local.", "flag");
    }
  }

  // Sincronizar configurações iniciais e mudanças em tempo real do popup
  chrome.storage.local.get("settings").then(({ settings: stored }) => {
    if (stored) settings = { ...settings, ...stored };
    if (settings.enabled && settings.autoScan) {
      scanCandidateNodes(document);
      domObserver.observe(document.body || document.documentElement, {
        childList: true,
        subtree: true,
      });
    }
  });

  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && changes.settings?.newValue) {
      settings = { ...settings, ...changes.settings.newValue };
      if (!settings.enabled) {
        pendingVisibleQueue.length = 0;
        pendingVisibleImageQueue.length = 0;
        reapplyAllElements();
      } else {
        if (!settings.ocrEnabled) {
          pendingVisibleImageQueue.length = 0;
        }
        reapplyAllElements();
        if (settings.autoScan) {
          scanCandidateNodes(document);
          domObserver.observe(document.body || document.documentElement, {
            childList: true,
            subtree: true,
          });
        }
      }
    }
  });

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg?.type === "ANALYZE_SELECTED_TEXT" && msg.text) {
      analyzeManualSelection(msg.text);
    } else if (msg?.type === "ANALYZE_IMAGE_URL" && msg.imageUrl) {
      analyzeManualImage(msg.imageUrl);
    } else if (msg?.type === "FLAG_SELECTED_TEXT" && msg.text && msg.tatica) {
      const anchorEl = resolveSelectionElement();
      flagTextAsManipulation(msg.text, msg.tatica, anchorEl, "manual_context_menu", null, false);
    } else if (msg?.type === "TRIGGER_SELECTION_SHORTCUT") {
      const selText = window.getSelection()?.toString()?.trim();
      if (selText) analyzeManualSelection(selText);
    }
  });
})();
