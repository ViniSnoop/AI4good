# AI4good Workspace

Workspace da disciplina de **Tópicos Avançados em Inteligência Artificial** (UFRPE) — integrando desenvolvimento de código, experimentação prática e escrita de artigos científicos com fluxos agênticos.

## 📁 Estrutura do Repositório

```
AI4good/
├── extension/          # Extensão de navegador MV3 (FiltroSoberano 100% local)
├── tec/                # Treino PT-BR, calibração, inferência CLI e exportação ONNX/OCR
├── exp/                # Datasets, benchmark cego (200 posts) e benchmark OCR (100 imagens)
├── arquitetura.md      # Fluxograma Mermaid e tabela de privacidade do FiltroSoberano
├── code/               # Projetos e atividades práticas da disciplina
│   ├── mlp-heart-disease/  # MLP do zero + visualizador Streamlit
│   ├── scaffold.sh         # Script para iniciar novas atividades
│   └── _templates/         # Modelos de documentação e governança
├── papers/             # Artigos em LaTeX e manuscritos científicos
│   ├── main.tex            # Manuscrito principal do FiltroSoberano
│   ├── llncs.cls           # Classe Springer LNCS
│   └── splncs04.bst        # Estilo bibliográfico Springer
├── core/               # Biblioteca de agentes (skills, hooks, ferramentas)
├── docs/               # Guias de configuração e documentação de apoio
├── AGENTS.md           # Ponto de entrada canônico e normas do workspace
├── setup.sh            # Script de automação do ambiente
└── opencode.json       # Configuração dos harnesses (opencode + antigravity)
```

## 🛡️ FiltroSoberano (Extensão Local MV3)

Extensão de navegador 100% local e soberana (zero servidor externo) para detecção de manipulação retórica em português brasileiro (`panico_moral`, `ataque_pessoal`, `falso_dilema`, `legitimo`):

- **Classificador local:** ModernBERT/LAYA FP16 (`model_web_fp16.onnx`, `617 MB`) com calibração pós-hoc (`Macro-F1 = 0.808`, `FP = 5.0%`), rodando via `onnxruntime-web` (WebGPU com fallback automático para WASM SIMD multi-thread).
- **OCR híbrido local em imagens:** `PP-OCRv6_det_tiny` (`1,74 MB`, *Fast Reject* em ~`50 ms` para imagens sem texto) + `PP-OCRv6_rec_small` (`20,25 MB`, `0.000` perda de Macro-F1 em benchmark de 100 imagens), em fila de baixa prioridade para nunca atrasar textos.
- **Adaptação pessoal local (*Test-Time Personalization*):** ajuste dinâmico de viés por tática (`±0.55`) + memória local *k-NN* por similaridade sobre as correções do usuário (`chrome.storage.local`, `< 2 ms`, ligável/desligável e zerável com 1 clique).
- **Interface minimalista e soberana:** escala contínua de cores (`<90%` amarelo · `90–95%` laranja · `95–100%` vermelho), ocultação opcional por limiar (*Aviso compacto* ou *Ocultar tudo*), sinalização manual de falsos negativos e exportação voluntária de lote JSON.

### Preparar artefatos binários locais da extensão (não versionados no Git)
```bash
.venv/bin/python tec/baixar_ort_web.py          # Baixa runtime onnxruntime-web para extension/vendor/
.venv/bin/python tec/preparar_extensao_web.py   # Gera model_web_fp16.onnx + bpe_vocab.json em extension/model/
.venv/bin/python tec/preparar_ocr_web.py        # Empacota ocr_det_tiny.onnx + ocr_rec_small.onnx + ocr_dict.json
```
Depois, basta carregar a pasta `extension/` em modo desenvolvedor em `chrome://extensions`.

## 🚀 Outras Atividades do Workspace

### 1. Criar uma Nova Atividade de Código
Para iniciar uma nova atividade ou projeto dentro do repositório com toda a governança padronizada:
```bash
cd code
./scaffold.sh <nome-da-atividade>
```

### 2. Executar Projetos Existentes
Exemplo para o projeto da MLP de Risco Cardíaco:
```bash
cd code/mlp-heart-disease
streamlit run mlp_heart_disease.py
```

### 3. Compilar Artigos em LaTeX
```bash
cd papers
latexmk -xelatex -halt-on-error -interaction=nonstopmode main.tex
```

## 🌿 Git Flow

O repositório segue o padrão Git Flow:
- `main`: Versões estáveis e entregas validadas.
- `develop`: Branch de integração contínua para as atividades em andamento.
- `feature/<nome>`: Desenvolvimento de novas atividades e experimentos antes do merge em `develop`.

---
Autor: **Vinícius Fernandes de Souza**  
Universidade Federal Rural de Pernambuco (UFRPE)
