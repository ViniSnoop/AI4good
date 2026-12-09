# FiltroSoberano · Fluxograma e Arquitetura Local (MV3)

Arquitetura completa da extensão **FiltroSoberano** (Manifest V3), 100% local e soberana (zero servidor externo, zero chamadas de rede/nuvem), cobrindo análise de textos em tempo real, leitura de imagens via OCR híbrido local e adaptação pessoal em tempo de teste.

Formas: **pessoa** `([ ])` · **IA** `{{ }}` · **regra / armazenamento** `[ ]` / `[()]`.

```mermaid
flowchart TD
    subgraph NAV["Navegador do usuário (Chrome / Brave / Edge · Manifest V3) · 100% local"]
        subgraph MODELOS["Artefatos locais empacotados em extension/model/ (zero CDN)"]
            M_TXT[("ModernBERT/LAYA FP16\n(model_web_fp16.onnx · 617 MB)\n+ bpe_vocab.json + laya_web_config.json")]
            M_OCR[("OCR Híbrido PP-OCRv6\n(ocr_det_tiny 1,74 MB + ocr_rec_small 20,25 MB)\n+ ocr_dict.json")]
            STORAGE[("chrome.storage.local\nsettings + stats + feedbackLog (até 500 itens)")]
        end

        subgraph PAGE["Content Script (content.js / content.css)"]
            A(["1 · Usuário rola o feed ou aciona Alt+S / Clique Direito"])
            B_TXT["2a · IntersectionObserver captura posts visíveis\n(fila de ALTA prioridade)"]
            B_IMG["2b · IntersectionObserver captura imagens ≥ 180×120 px\n(fila de BAIXA prioridade ou sob demanda)"]
            UI["7 · Interface minimalista na página:\n• Escala contínua de cor (<90% amarelo · 90–95% laranja · 95–100% vermelho)\n• Hover tooltip pedagógico + selo de ajuste pessoal\n• Ocultação opcional por limiar (Aviso compacto ou Ocultar tudo)"]
            FB(["8 · Ação humana (opcional):\n• Desmarcar falso positivo (FP)\n• Sinalizar falso negativo (FN)\n• Exportar lote JSON voluntariamente no popup"])
        end

        subgraph WORKER["Offscreen Document (offscreen.js · COOP/COEP + SharedArrayBuffer)"]
            OCR_DET{{"3a · Detector PP-OCRv6 det_tiny (≤ 640 px, WASM SIMD)\nFast Reject ~50 ms se imagem não tiver texto"}}
            OCR_REC{{"3b · Reconhecedor PP-OCRv6 rec_small (WASM SIMD)\nextrai texto PT-BR e remove ruído CJK"}}
            RULE["4 · Pré-filtro determinístico (texto ≥ 4/15 chars) + Cache LRU"]
            LAYA{{"5 · ModernBERT/LAYA FP16 (WebGPU -> fallback WASM SIMD 4 threads)\ninfere logits das 4 classes + calibração pós-hoc (T* = 1.2759)"}}
            PERS["6 · Adaptação Pessoal Local (personal_adapter.js · < 2 ms):\n• Viés pessoal limitado por tática (±0.55)\n• Memória local k-NN por similaridade sobre feedbackLog"]
        end
    end

    A --> B_TXT
    A --> B_IMG
    B_TXT --> RULE
    B_IMG --> OCR_DET
    OCR_DET -- "Sem texto (Fast Reject)" --> UI
    OCR_DET -- "Caixas de texto detectadas" --> OCR_REC
    OCR_REC --> RULE
    RULE --> LAYA
    M_TXT -. "Sessão ONNX em RAM" .-> LAYA
    M_OCR -. "Carga lazy sob demanda" .-> OCR_DET
    M_OCR -. "Carga lazy sob demanda" .-> OCR_REC
    LAYA --> PERS
    STORAGE -. "Sync MV3 via background.js" .-> PERS
    PERS --> UI
    UI --> FB
    FB -- "Atualiza histórico local\n(1 clique para limpar)" --> STORAGE
```

## Escala visual e controles do usuário

- **Escala contínua de certeza:** `< 90%` em tons de **amarelo**, `90%–95%` em tons de **laranja** e `95%–100%` em tons de **vermelho**, sem deslocar layout da página.
- **Ocultação opcional por limiar:** desligada por padrão; quando ativada pelo usuário (`70%`–`99%`), permite escolher entre **Aviso compacto** (1 linha com botão *Mostrar*) ou **Ocultar tudo** (sem placeholder).
- **Aprendizado pessoal local (*Test-Time Personalization*):** usa apenas o `feedbackLog` do próprio navegador (sem *backpropagation* e com limites seguros), podendo ser ligado/desligado no popup (**"Aprender com minhas correções"**) ou zerado com 1 clique.

## Os dados e privacidade

| Dado / conteúdo | De quem é | Onde fica | Quem vê | Por quanto tempo | Quando é apagado |
|:---|:---|:---|:---|:---|:---|
| Texto do post analisado | Autor do post no feed | RAM temporária (e cache LRU em memória da sessão) | Apenas a extensão no navegador local | Enquanto o documento offscreen da sessão estiver ativo | Ao encerrar a sessão/navegador (nunca vai para disco) |
| Pixels de imagem lidos pelo OCR | Postagem visual na aba | `ImageBitmap` / `OffscreenCanvas` temporário em RAM | Apenas `offscreen.js` local | Milissegundos durante o OCR (`bitmap.close()` imediato) | Imediatamente após extrair o texto |
| Marcações visuais e tooltips | Pessoa usuária | DOM temporário da aba aberta | Apenas a pessoa usuária na sua tela | Enquanto a aba estiver aberta | Ao fechar/recarregar a aba ou desativar a extensão |
| Correções pessoais (`feedbackLog`: FP/FN) | Pessoa usuária | `chrome.storage.local` (máx. 500 itens) | Apenas a pessoa usuária (e só sai se ela exportar manualmente o JSON) | Até o usuário limpar | Com 1 clique em **Limpar** no popup ou ao desinstalar |
| Identidade, cookies ou perfil do autor | Autor do post | Não é extraído nem acessado | Ninguém | Nunca | Não entra no pipeline da extensão |
| Pesos ONNX (`model_web_fp16.onnx`, OCR) e runtime | Empacotados localmente na extensão | Pasta local da extensão no disco do usuário | Runtime ONNX local do navegador | Permanente até desinstalação | Ao desinstalar a extensão |

**O que sai do aparelho de quem usa:** absolutamente nada. Não existe servidor backend, telemetria silenciosa, API externa ou envio automático de dados. Até mesmo a contribuição de exemplos para o refino global do modelo só acontece se o usuário revisar e exportar explicitamente o arquivo JSON no popup.
