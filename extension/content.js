/**
 * Content Script Minimalista do FiltroSoberano.
 * - Varredura inteligente apenas dos posts visíveis na tela (IntersectionObserver)
 * - Suporte a X/Twitter, Bluesky, Reddit, WhatsApp Web, Telegram, YouTube, portais BR e página de teste
 * - Marca com fundo vermelho clarinho e exibe detalhes sutis ao passar o mouse
 * - Ocultação configurável acima de um limiar de certeza da IA (aviso compacto ou ocultação completa)
 * - Análise sob demanda (Alt+S / Clique Direito) e sinalização manual de falsos negativos
 */

(() => {
  if (window.__filtroSoberanoInjected) return;
  window.__filtroSoberanoInjected = true;

  let settings = {
    enabled: true,
    autoScan: true,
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
  const userRevealed = new WeakSet();
  const pendingVisibleQueue = [];
  let isProcessingQueue = false;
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

  function scheduleHideToast(delayMs = 5500) {
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      if (!toastHovered) {
        toast.style.display = "none";
      }
    }, delayMs);
  }

  function showToast(html, variant = "flag", durationMs = 5500) {
    if (toastTimer) clearTimeout(toastTimer);
    if (variant === "ok") {
      toast.className = "fs-toast-ok";
    } else if (variant === "info") {
      toast.className = "fs-toast-info";
    } else {
      toast.className = "";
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
    if (userRevealed.has(el)) return false;
    const pct = Math.round((info.result.probabilidade_manipulacao || 0) * 100);
    return pct >= Number(settings.hideThreshold || 90);
  }

  function clearElementVisualState(el, info) {
    el.classList.remove("fs-marked-manipulative");
    el.classList.remove("fs-hidden-el");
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

        const textSpan = document.createElement("span");
        textSpan.className = "fs-cp-text";
        textSpan.textContent = `Trecho ocultado pelo FiltroSoberano (${pct}% · ${labelCurto})`;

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

    el.classList.add("fs-marked-manipulative");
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
        origem: "dismiss_auto_scan",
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
    const { result, userMarked } = info;
    const pct = Math.round((result.probabilidade_manipulacao || 0) * 100);
    tooltip.querySelector(".fs-tt-title").textContent = result.nudge?.titulo || result.tatica;
    tooltip.querySelector(".fs-tt-meta").textContent = userMarked
      ? "Sinalizado por você"
      : `${pct}% · ${Math.round(result.latencia_ms || 0)} ms`;
    tooltip.querySelector(".fs-tt-desc").textContent = result.nudge?.explicacao || "";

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

  async function flagTextAsManipulation(rawText, tatica, anchorEl, origem, prevProb = null) {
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
          // Na análise sob demanda, mantém o texto visível destacado para o usuário ler
          userRevealed.add(anchorEl);
          applyAnalysisToElement(anchorEl, text, r);
        }
        showToast(
          `<strong>${escapeHtml(r.nudge?.titulo || r.tatica)}</strong> (${Math.round(r.probabilidade_manipulacao * 100)}% · ${Math.round(r.latencia_ms)} ms)` +
            `<span class="fs-toast-sub">${escapeHtml(r.nudge?.explicacao || "")}</span>`,
          "flag",
          6500
        );
      } else {
        showToast(
          `<strong>Nenhum marcador manipulativo</strong> (Legítimo · ${Math.round(r.latencia_ms)} ms)` +
            `<span class="fs-toast-sub">O modelo estimou ${Math.round((r.probabilidade_manipulacao || 0) * 100)}% de manipulação.</span>` +
            `<button type="button" class="fs-toast-link" id="fs-toast-open-flag">Discorda? Sinalizar manipulação</button>` +
            `<div class="fs-toast-tactics" id="fs-toast-tactics">` +
            `  <button type="button" class="fs-toast-tactic-btn" data-tatica="panico_moral">Pânico Moral</button>` +
            `  <button type="button" class="fs-toast-tactic-btn" data-tatica="ataque_pessoal">Ataque Pessoal</button>` +
            `  <button type="button" class="fs-toast-tactic-btn" data-tatica="falso_dilema">Falso Dilema</button>` +
            `</div>`,
          "ok",
          8000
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
              const chosenTatica = btn.dataset.tatica;
              flagTextAsManipulation(
                text,
                chosenTatica,
                anchorEl,
                "manual_toast",
                r.probabilidade_manipulacao
              );
            });
          });
        }
      }
    } catch {
      showToast("Falha na comunicação com o motor local.", "flag");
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
        reapplyAllElements();
      } else {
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
    } else if (msg?.type === "FLAG_SELECTED_TEXT" && msg.text && msg.tatica) {
      const anchorEl = resolveSelectionElement();
      flagTextAsManipulation(msg.text, msg.tatica, anchorEl, "manual_context_menu", null);
    } else if (msg?.type === "TRIGGER_SELECTION_SHORTCUT") {
      const selText = window.getSelection()?.toString()?.trim();
      if (selText) analyzeManualSelection(selText);
    }
  });
})();
