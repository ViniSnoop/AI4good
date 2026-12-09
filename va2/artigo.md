# artigo · Vinícius Fernandes de Souza

> registro do artefato [artigo](../6-artigo.md): o esqueleto do artigo inteiro, marco a marco. o texto
> do artigo mora no Overleaf; aqui ficam o argumento, de onde veio cada parte, a auditoria e a sua
> resposta. veja o [excelente](excelente.md) e o [raso](raso.md).

## passo 0 · veículo e modelo

**o veículo alvo:** BRACIS (Brazilian Conference on Intelligent Systems), principal conferência em IA do Brasil (Qualis A2/A3, Springer LNCS). Escolhido pelo foco em sistemas inteligentes aplicados a desafios e linguagem do cenário sociopolítico brasileiro, formato completo (artigo completo com limite estrito de até 15 páginas incluindo referências) e publicação oficial pela Springer LNCS em inglês (trabalho preparado e testado no template oficial `llncs.cls`).

**o artigo base:** Da San Martino et al. (2019), *Fine-Grained Analysis of Propaganda in News Articles*, EMNLP 2019, DOI: [10.18653/v1/D19-1565](https://doi.org/10.18653/v1/D19-1565). É do mesmo tipo por formalizar a classificação estrutural de técnicas de apelo emocional e manipulação retórica (*ad hominem*, apelo ao medo), servindo de molde para a arquitetura de seções, métricas balanceadas (F1-macro) e análise de ablação.

**o modelo compila:** Projeto Overleaf configurado com Springer LNCS (`llncs.cls`) e sincronizado via git (`https://www.overleaf.com/project/6a920baf130d092cbf50510d`), compilado com sucesso gerando o PDF definitivo (`main.pdf`, 13 páginas) sem erros.

## marco 1 · introdução

**o argumento, sem IA:**
1. **o problema e quem sofre:** A manipulação retórica e o pânico moral são instrumentalizados como armas de polarização e desinformação eleitoral nas redes brasileiras, prejudicando o processo democrático e induzindo apreensão psicológica contínua; o contágio moral-emocional observado por Brady et al. (2017) no PNAS (~20% de aumento em difusão por termo com carga emocional) manifesta-se no ecossistema digital brasileiro, documentado em corpora abertos como FakeWhatsApp.Br (Cabral et al., 2021), Fake.Br (Monteiro et al., 2018), FACTCK.BR (Moreno & Bressan, 2019), HateBR (Vargas et al., 2022) e ToLD-Br (Leite et al., 2020).
2. **o que se usa hoje e onde falha:** Mecanismos editoriais e notas comunitárias dependem de consenso humano tardio (*cold-start*) frente à velocidade inicial de viralização; ferramentas frasais fora de contexto poluem a interface; extensões híbridas como o Vigil (Kang et al., 2026) ilustram o dilema entre regex cego ao contexto semântico e SLMs/nuvem com medianas de latência de 3,4 s e 3,9 s; e nenhuma extensão analisada oferece inferência semântica calibrada com abstenção seletiva para o português brasileiro informal.
3. **a proposta e o óbvio abandonado:** O FiltroSoberano é uma extensão Manifest V3 autocontida que combina varredura automática por *viewport* com inspeção sob demanda (`Alt+S` / menu de contexto), rodando o Laya PT-BR calibrado (322M parâmetros, empacotado em ONNX FP16 de 617 MB via ONNX Runtime Web v1.31.1 com WebGPU/WASM SIMD, zero tráfego de rede) e OCR local opcional (PP-OCRv6 híbrido). Abandona modelos generativos lentos no navegador e rejeita a censura imposta, exibindo por padrão destaque discreto e tooltip explicativo com agência humana (contestação de FP, sinalização de FN e ocultação voluntária configurável pelo próprio usuário).
4. **as contribuições:** (1) Construção do corpus curado PT-BR (1.750 treino, 158 calibração, 200 teste cego), ajuste fino Soft-CE/RLCD + calibração seletiva ($T^*=1{,}28$) e extensão Manifest V3 autocontida, obtendo Macro-F1 de 0,808 [0,745–0,866], taxa de falsos positivos global de 5,0% (9,1% em alertas oficiais vs. 45,5% da linha de base de regex) e latência média de 196 ms em CPU ONNX (**sustentada pelo Experimento 1 sob qualificação da incerteza amostral**); (2) Concepção e verificação em simulação de interface de um *accuracy nudge* pedagógico *in-situ* com agência humana, validando telemetria local com 15,6% de contestação simulada (**verificação técnica de interface no Experimento 2, antecedendo ensaios com humanos sob TCLE**).

**o texto da introdução:**

Em ecossistemas de redes sociais e debates públicos online, a manipulação retórica, os ataques pessoais (*ad hominem*) e o pânico moral são rotineiramente empregados como estratégias de persuasão desleal e polarização eleitoral, induzindo decisões reativas e alimentando um estado contínuo de apreensão. Plataformas digitais amplificam assimetrias informacionais por meio de algoritmos de recomendação otimizados para engajamento visceral, sequestrando a atenção crítica do leitor. Esse fenômeno encontra respaldo empírico no estudo observacional de Brady et al. (2017), que analisou 563 mil postagens no Twitter e identificou o chamado "contágio moral": a presença de palavras com carga moral-emocional associou-se a um aumento aproximado de 20% na difusão social por termo adicional dentro de câmaras de eco ideológicas. No contexto brasileiro, corpora abertos amplamente estudados — como FakeWhatsApp.Br (Cabral et al., 2021), Fake.Br (Monteiro et al., 2018), FACTCK.BR (Moreno & Bressan, 2019), HateBR (Vargas et al., 2022) e ToLD-Br (Leite et al., 2020) — documentam a forte presença de linguagem ofensiva, correntes alarmistas e desinformação em linguagem informal nos feeds e aplicativos de mensageria. Quando a esfera pública digital é pautada por urgência fabricada e hostilidade deliberada, comprometem-se a qualidade deliberativa e a autonomia epistêmica de quem navega.

As respostas contemporâneas a esse cenário enfrentam compromissos operacionais difíceis. Por um lado, mecanismos editoriais e colaborativos centralizados — como agências de *fact-checking* e sistemas de notas comunitárias — dependem de verificação ou consenso humano prévio, sofrendo atraso inerente (*cold-start*) frente à velocidade inicial de viralização nos feeds. Por outro lado, extensões de navegador que atuam no lado do cliente ainda esbarram em limitações práticas de latência, contexto e privacidade. Ferramentas orientadas a análise isolada de frases tendem a poluir a interface ao descolar orações do seu contexto discursivo; já arquiteturas híbridas recentes como o Vigil (Kang et al., 2026) ilustram o dilema entre detectores puramente léxicos por expressões regulares — extremamente rápidos, porém cegos ao contexto semântico — e modelos generativos locais (SLMs via WebGPU) ou em nuvem, cujas medianas de latência relatadas atingem 3,4 s e 3,9 s por análise, respectivamente. Ademais, nenhuma das extensões examinadas oferece inferência semântica calibrada com abstenção seletiva especificamente adaptada ao português brasileiro informal, o que tende a gerar falsos alarmes recorrentes sobre comunicados legítimos de utilidade pública.

Para enfrentar essas limitações, apresentamos o **FiltroSoberano**, uma extensão de navegador Manifest V3 de código aberto desenvolvida para operar diretamente sobre redes sociais, mensageiros web e portais de notícias brasileiros. O sistema combina varredura automática orientada à área visível da tela (*viewport*) com inspeção sob demanda (atalho de teclado e menu de contexto), empregando o classificador compacto **Laya PT-BR** (322M parâmetros, arquitetura baseada em ModernBERT) ajustado com dados reais em português e calibrado para decisão seletiva em passada única (*single-pass*). Os artefatos do modelo são empacotados localmente na própria extensão e executados via ONNX Runtime Web (WebGPU com fallback automático para WASM SIMD multi-thread), assegurando tráfego de rede estritamente nulo durante o ciclo de leitura. A arquitetura adota duas decisões centrais de projeto: (i) descarta modelos generativos autorregressivos pesados no navegador, substituindo explicações geradas dinamicamente por saídas estruturadas rápidas mapeadas a um catálogo pedagógico estático em português; e (ii) rejeita a censura paternalista imposta, exibindo por padrão um destaque discreto acompanhado de *tooltip* explicativo e controles de agência humana (contestação de falsos positivos, sinalização manual de falsos negativos e ocultação voluntária apenas se ativada e configurada pelo próprio usuário).

Diante desse contexto, este trabalho oferece duas contribuições principais:
1. **Pipeline local calibrado e extensão Manifest V3 para o português brasileiro:** construímos um corpus curado a partir de cinco benchmarks públicos brasileiros e avisos oficiais do INMET/Defesa Civil (1.750 postagens de treino, 158 de calibração e 200 de teste cego, estritamente deduplicados), ajustamos o modelo Laya PT-BR com calibração probabilística e abstenção seletiva, e o embarcamos em uma extensão real autocontida (com suporte opcional a OCR local para imagens). Em teste cego ($n=200$), o sistema calibrado atingiu macro-F1 de 0,808 [0,745–0,866], falso positivo global de 5,0% (e 9,1% em alertas oficiais contra 45,5% de uma linha de base por expressões regulares) e latência média de 196 ms em CPU ONNX (**sustentada pelo Experimento 1 sob qualificação da incerteza amostral**).
2. **Mecanismo de intervenção pedagógica *in-situ* com agência humana:** implementamos e avaliamos em simulação pareada controlada de interface (harness automatizado de software, $n=8$ sessões / 160 decisões) um *accuracy nudge* explicativo dotado de contestação humana, verificando a integridade operacional da telemetria local e registrando 15,6% de contestação simulada (**verificação técnica de interface no Experimento 2, prévia a estudos presenciais com humanos sob TCLE**).

**de onde veio cada frase:**
- Parágrafo 1: Motivação do aluno sobre polarização e apreensão eleitoral + Brady et al. (2017, PNAS) + cinco benchmarks nacionais reais utilizados no pipeline (`FakeWhatsApp.Br`, `Fake.Br`, `FACTCK.BR`, `HateBR`, `ToLD-Br`).
- Parágrafo 2: Síntese dos limites das soluções atuais (fact-checking/notas comunitárias com *cold-start*, extensões frasais e latências reais reportadas no paper do Vigil: 3,4 s WebGPU / 3,9 s nuvem).
- Parágrafo 3: Descrição fiel da extensão Manifest V3 desenvolvida (`workspace/extension/`), incluindo varredura por *viewport* + sob demanda, empacotamento local sem rede, catálogo estático e controles de agência humana (destaque padrão + ocultação voluntária configurável).
- Parágrafo 4: Contribuições amarradas diretamente aos resultados em `workspace/exp/resultados_laya_ptbr_definitivos.json` e `exp/piloto_e2.py`.

## marco 2 · trabalhos relacionados

Para situar o FiltroSoberano frente ao estado da arte, organizamos a literatura em duas frentes complementares — (a) *classificadores computacionais de falácias e retórica manipulativa* e (b) *intervenções comportamentais e extensões in-situ no navegador* — apoiadas pelos fundamentos de contágio moral, calibração probabilística e encoders eficientes.

| abordagem | os artigos | a diferença | a concessão |
|:--|:--|:--|:--|
| 1 · Classificação Computacional de Falácias e Retórica Manipulativa | Da San Martino et al. (2019) · Jin et al. (2022) · Habernal & Gurevych (2017) · Wulczyn et al. (2017) | Leva a classificação estrutural para inferência local no navegador via ONNX em passada única (196 ms em CPU ONNX, zero rede na inferência) com ajuste fino Soft-CE/RLCD e calibração seletiva ($T^*=1{,}28$) para o português brasileiro informal. | Foca em 3 táticas prevalentes no debate brasileiro (*pânico moral*, *ataque pessoal* e *falso dilema*) no nível da postagem completa, enquanto Da San Martino et al. e Jin et al. cobrem de 13 a 18 categorias com granularidade de fragmento em ambiente de servidor. |
| 2 · Intervenções Comportamentais e Extensões *In-Situ* no Navegador | Jahanbakhsh & Karger (2024) · Jahanbakhsh et al. (2022) · Kang et al. / Vigil (2026) · Pennycook et al. (2021) | Executa classificação semântica calibrada em passada única sem *cold-start* de anotação humana (Trustnet/Reheadline) e sem latência de 3,4–3,9 s de LLMs generativos (Vigil), com agência bidirecional (FP/FN) e ocultação apenas voluntária. | Pennycook et al. e Jahanbakhsh & Karger validaram suas intervenções em estudos de campo com usuários humanos reais; nesta etapa, o Experimento 2 restringe-se a uma simulação controlada de interface, requerendo validação presencial posterior sob TCLE. |
| 3 · Fundamentos Arquiteturais, Calibração e Contágio | Brady et al. (2017) · Warner et al. / ModernBERT (2025) · Guo et al. (2017) · Laya (2024) | Combina a base do contágio moral, encoders compactos (ModernBERT/Laya) e *Temperature Scaling* seletivo em uma extensão Manifest V3 funcional e autocontida em português. | Brady et al. são um estudo observacional em inglês e ModernBERT/Laya foram propostos como arquiteturas genéricas; a adaptação, calibração e validação em português recaem sobre os experimentos deste trabalho. |

**a ficha de cada artigo:**

1. **Da San Martino et al. (2019)** (*Fine-Grained Analysis of Propaganda in News Articles*, EMNLP, A1, DOI: `10.18653/v1/D19-1565`):
   - *O que propõe:* Classificação fina de 18 técnicas de manipulação retórica e propaganda política em textos noticiosos.
   - *Como:* Arquitetura multi-granular baseada em BERT com identificação de fragmentos (*span-level*) no corpus Propaganda.
   - *Resultado:* F1 de 60,98 no nível de sentença (binário) e 22,58 no nível de fragmento multi-técnica (incluindo *Name Calling/Labeling* e *Appeal to Fear-Prejudice*).
   - *Limitação:* Focado em notícias formais longas em inglês; processamento pesado em servidor corporativo, sem inferência local em navegador.
2. **Jin et al. (2022)** (*Logical Fallacy Detection*, Findings of EMNLP, A1, DOI: `10.18653/v1/2022.findings-emnlp.532`):
   - *O que propõe:* Formalização do diagnóstico de 13 falácias informais através do benchmark LOGIC.
   - *Como:* Comparação entre classificadores estruturais supervisionados (Electra / structure-aware) e modelos generativos (LLMs).
   - *Resultado:* Classificadores discriminativos conscientes da estrutura superam modelos generativos em ~5 pontos de F1.
   - *Limitação:* Avaliado sobre textos estáticos em inglês; ignora o ruído léxico e a informalidade das redes sociais brasileiras.
3. **Habernal & Gurevych (2017)** (*Argumentation Mining in User-Generated Web Discourse*, Computational Linguistics, A1, DOI: `10.1162/COLI_a_00276`):
   - *O que propõe:* Extração e modelagem de componentes argumentativos (premissas, conclusões e justificativas) em discussões online.
   - *Como:* Anotação de corpus de comentários informais da web e treinamento de modelos de classificação retórica.
   - *Resultado:* Demonstra a viabilidade de capturar a estrutura argumentativa em textos ruidosos da internet.
   - *Limitação:* Processamento offline em lote voltado à análise linguística; sem inferência em tempo real no cliente web.
4. **Wulczyn, Thain & Dixon (2017)** (*Ex Machina: Personal Attacks Seen at Scale*, WWW, A1, DOI: `10.1145/3038912.3052591`):
   - *O que propõe:* Detecção algorítmica de ataques pessoais (*ad hominem*) em escala na web (base da Perspective API).
   - *Como:* Modelagem supervisionada sobre 63 milhões de comentários da Wikipédia anotados por crowdsourcing.
   - *Resultado:* Detecção precisa de agressões explícitas com alta vazão de processamento.
   - *Limitação:* Focado em toxicidade e insultos verbais diretos; depende de API em nuvem externa e não detecta pânico moral ou falso dilema.
5. **Warner et al. (2025)** (*Smarter, Better, Faster, Longer: A Modern Bidirectional Encoder...*, ACL, A1, DOI: `10.18653/v1/2025.acl-long.127`):
   - *O que propõe:* Arquitetura ModernBERT para encoders bidirecionais de alta eficiência em memória e velocidade de inferência.
   - *Como:* Integração de FlashAttention-2, rotary embeddings e geGLU em encoders compactos.
   - *Resultado:* Superioridade de Pareto frente a encoders clássicos (BERT, RoBERTa) e LLMs generativos em tarefas discriminativas.
   - *Limitação:* Contribuição arquitetural avaliada em servidores; requer adaptação, exportação ONNX e calibração para uso no cliente.
6. **Brady et al. (2017)** (*Emotion shapes the diffusion of moralized content in social networks*, PNAS, A1, DOI: `10.1073/pnas.1618923114`):
   - *O que propõe:* Quantificação observacional do contágio moral-emocional na difusão de postagens em redes sociais.
   - *Como:* Análise de 563.312 tweets sobre temas sociopolíticos polarizados nos EUA.
   - *Resultado:* Cada termo moral-emocional adicional associa-se a ~20% mais difusão em câmaras de eco ideológicas.
   - *Limitação:* Estudo observacional retrospectivo em inglês; não propõe intervenção de interface.
7. **Pennycook et al. (2021)** (*Shifting attention to accuracy can reduce misinformation online*, Nature, A1, DOI: `10.1038/s41586-021-03344-2`):
   - *O que propõe:* *Accuracy nudges* atencionais sutis para induzir reflexão e mitigar o compartilhamento impulsivo de desinformação.
   - *Como:* Experimentos controlados e estudo de campo com 5.379 usuários no Twitter.
   - *Resultado:* Direcionar a atenção para a precisão eleva o discernimento informacional sem censura.
   - *Limitação:* Lembrete genérico e descontextualizado; não diagnostica o conteúdo específico em leitura.
8. **Jahanbakhsh & Karger (2024)** (*A Browser Extension for in-place Signaling and Assessment...*, CHI, A1, DOI: `10.1145/3613904.3642473`):
   - *O que propõe:* Extensão de navegador (*Trustnet*) com sinalização *in-situ* de credibilidade no feed social.
   - *Como:* Injeção visual no DOM com avaliações de checagem produzidas por pares confiáveis.
   - *Resultado:* Estudo de campo de duas semanas com 32 usuários evidenciando discernimento sem atrito excessivo.
   - *Limitação:* Sofre *cold-start* por depender de anotações humanas prévias; não possui IA local.
9. **Jahanbakhsh et al. (2022)** (*Our Browser Extension Lets Readers Change the Headlines...*, CSCW2 / PACM HCI, A1, DOI: `10.1145/3555643`):
   - *O que propõe:* Extensão de navegador (*Reheadline*) para reescrita colaborativa de manchetes sensacionalistas.
   - *Como:* Interface no DOM que armazena e exibe versões alternativas de títulos editadas comunitariamente.
   - *Resultado:* Demonstra o interesse de leitores por agência ativa frente a apelos sensacionalistas.
   - *Limitação:* Depende de esforço manual contínuo; não automatiza o diagnóstico retórico.
10. **Kang, Noels & De Bie / Vigil (2026)** (*Vigil: An Extensible System for Real-Time Detection and Mitigation of Cognitive Bias Triggers*, arXiv: `2604.03261`):
    - *O que propõe:* Extensão para feeds sociais baseada na Teoria do Processo Dual contra gatilhos de viés cognitivo.
    - *Como:* Injeção no DOM com modo regex (mediana 0,03 ms), SLM local via WebGPU (Llama-3.2-1B, mediana 3,4 s) ou API em nuvem (mediana 3,9 s) e reescrita reversível (*Restore Original*).
    - *Resultado:* Demonstra a viabilidade conceitual de mitigar gatilhos emocionais no feed.
    - *Limitação:* Alterna entre regex sem compreensão contextual e modelos generativos na casa de segundos, sem calibração seletiva para o português.

**a tabela comparativa:**

*Definições operacionais das colunas:*
- *Diagnostica Retórica/Pânico:* avalia técnicas de persuasão apelativa, ataque pessoal (*ad hominem*), pânico moral ou falso dilema (Sim / Parcial / Não).
- *Opera no Feed (DOM):* injeta componentes visuais diretamente na interface da página web (Sim / Não).
- *Inferência Semântica Local (Zero Rede):* executa modelo semântico no cliente via WebGPU/WASM sem tráfego de rede na inferência (Sim / Parcial / Não).
- *Decisão em Passada Única (<500 ms):* inferência discriminativa sub-segundo sem geração autorregressiva (Sim / Parcial / Não).
- *Nudge sem Censura:* preserva a legibilidade por padrão com agência humana (Sim / Não).
- *Avaliação Automatizada (Sem Cold-Start):* diagnostica posts inéditos sem anotação humana prévia (Sim / Parcial / Não).
- *Validação Comportamental com Humanos:* avaliado empiricamente em campo com usuários humanos reais (Sim / Parcial / Não).

| trabalho | diagnostica retórica e pânico | opera no feed (DOM) | inferência semântica local | passada única (<500ms) | nudge sem censura | avaliação sem cold-start | validado com humanos |
|:--|:--:|:--:|:--:|:--:|:--:|:--:|:--:|
| Da San Martino et al. (2019) | Sim | Não | Não | Sim | Não | Sim | Não |
| Jin et al. (2022) | Sim | Não | Não | Sim | Não | Sim | Não |
| Habernal & Gurevych (2017) | Sim | Não | Não | Não | Não | Sim | Não |
| Wulczyn et al. (2017) | Parcial | Não | Não | Sim | Não | Sim | Sim |
| Pennycook et al. (2021) | Não | Não | Não | Não | Sim | Não | Sim |
| Jahanbakhsh & Karger / Trustnet (2024) | Não | Sim | Sim (só lógica UI) | Sim | Sim | Não | Sim |
| Jahanbakhsh et al. / Reheadline (2022) | Parcial | Sim | Sim (só lógica UI) | Sim | Sim | Não | Sim |
| Vigil / Kang et al. (2026) | Sim | Sim | Parcial (SLM WebGPU) | Parcial (regex / SLM) | Sim | Sim | Parcial |
| **FiltroSoberano (este trabalho)** | **Sim** | **Sim** | **Sim (Laya PT-BR)** | **Sim (196 ms)** | **Sim** | **Sim** | **Não (simulação)** |

## marco 3 · método

**a arquitetura real da extensão Manifest V3:** o sistema foi implementado de forma autocontida em `workspace/extension/` (`manifest.json`, `background.js`, `offscreen.js`, `personal_adapter.js`, `content.js`, `ocr_engine.js`, `popup.html`/`popup.js`). Todos os binários do runtime (`onnxruntime-web` v1.31.1) e pesos do modelo (`model_web_fp16.onnx` de 617 MB + `bpe_vocab.json` de 11 MB + `laya_web_config.json`) são empacotados na própria extensão e carregados via `chrome.runtime.getURL`, garantindo **zero tráfego de rede** durante toda a inicialização e inferência. Um *Service Worker* (`background.js`) mantém um **Offscreen Document** compartilhado entre abas para carregar o modelo uma única vez em memória. Na página ativa, o `content.js` atua sobre X/Twitter, Bluesky, Reddit, WhatsApp Web, Telegram Web, YouTube, Facebook, Instagram, Threads, LinkedIn e portais BR (G1, UOL, Terra), combinando varredura automática por *viewport* (`IntersectionObserver` + `MutationObserver`, fila LIFO, textos de 20 a 1.500 caracteres) com análise sob demanda (`Alt+S` e menu de contexto, $\ge 4$ caracteres). Por padrão, o conteúdo nunca é ocultado (`hideHighConfidence: false`), exibindo destaque visual proporcional em escala contínua de certeza (amarelo $<90\%$, laranja $90\%$–$95\%$, vermelho $95\%$–$100\%$) e *tooltip* pedagógico no *hover* com botão de contestação de falso positivo e opção de sinalização manual de falsos negativos (com exportação voluntária em JSON local `filtrosoberano-feedback-v1`); caso o usuário deseje, pode ativar ocultação voluntária acima de limiar configurável (padrão 90%, modo compacto com botão "Mostrar" ou completo). Sobre os logits calibrados, acopla-se opcionalmente o módulo de **personalização local em tempo de teste** (`personal_adapter.js`, $<2$ ms, 0 MB extras), ativável/desativável no popup e reversível com um clique. Opcionalmente, a extensão integra OCR 100% local (PP-OCRv6 híbrido: `ocr_det_tiny.onnx` 1,8 MB + `ocr_rec_small.onnx` 21 MB em WASM SIMD com fila de baixa prioridade para imagens, descartando leituras $<15$ caracteres).

| componente | recebe | faz, com | produz | onde roda | custo, medido ou estimado |
|:--|:--|:--|:--|:--|:--|
| Content Script e UI (`content.js`) | Nós do DOM visíveis (*viewport*) ou seleção (`Alt+S` / menu) | Seleciona blocos de texto em 11+ plataformas (20–1.500c no auto-scan; $\ge 4$c manual), envia à fila LIFO e injeta destaque em escala contínua (amarelo/laranja/vermelho), tooltip pedagógico, contestação FP/FN e ocultação opcional | Destaque visual e *tooltip* explicativo no DOM | Aba ativa do navegador (MV3) | Custo R$ 0; latência $<5$ ms, **estimado** |
| Orquestrador e Armazenamento (`background.js` / `popup.js`) | Mensagens entre abas, preferências e feedback FP/FN | Gerencia o Offscreen Document compartilhado, menus de contexto, preferências e log local (`chrome.storage.local`, até 500 itens exportáveis voluntariamente em JSON) | Estado da extensão, estatísticas e JSON voluntário | Service Worker + Popup MV3 | Custo R$ 0; zero rede |
| Motor de Inferência (`offscreen.js` + `personal_adapter.js` + `ocr_engine.js`) | Texto limpo (prioridade alta) ou imagem (prioridade baixa) | Executa Laya PT-BR calibrado (`model_web_fp16.onnx`, 617 MB) via `onnxruntime-web` v1.31.1 (WebGPU com fallback WASM SIMD multi-thread, cache LRU de 1.500 posts), adaptador pessoal opcional em tempo de teste ($<2$ ms) e OCR opcional PP-OCRv6 híbrido (22,8 MB) em WASM SIMD | Diagnóstico calibrado (`panico_moral`, `ataque_pessoal`, `falso_dilema`, `legitimo`) e probabilidades | Offscreen Document compartilhado | Custo R$ 0; latência média **196,1 ms** (p95 292,6 ms) **medida** no grafo FP32 em CPU ONNX |

**fine-tuning, técnica base e formulação matemática:**
O classificador adota o **Laya** (ConvAI Innovations, 2024), baseado em ModernBERT (Warner et al., 2025). Para adaptar o checkpoint multilíngue ao português informal, executamos *fine-tuning* parcial (`workspace/tec/treinar_laya_ptbr.py`) congelando as 19 camadas inferiores do encoder e otimizando as camadas superiores ($l \ge 19$) e a `DecisionHead` sobre $n=1.750$ postagens reais em 6 épocas: 4 épocas com `Soft-CE` seguidas de 2 épocas com currículo híbrido $0{,}5\,\mathcal{L}_{\text{Soft-CE}} + 0{,}5\,\mathcal{L}_{\text{RLCD}}$, finalizando com *Greedy Model Soup* sobre os melhores checkpoints.

Na ordem exata do grafo ONNX (`laya_web_config.json`), o modelo produz logits $\mathbf{z} \in \mathbb{R}^4$ para: (1) Pânico Moral / Urgência Fabricada; (2) Ataque Pessoal (*ad hominem*); (3) Falso Dilema; e (4) Legítimo / Neutro. Aplicamos *Temperature Scaling* com viés de classe calibrado no conjunto disjunto de calibração ($n=158$):
$$\mathbf{p}_{\text{calib}} = \text{Softmax}\left(\frac{\mathbf{z}}{T^*} + \mathbf{b}\right)$$
com $T^* = 1{,}2759 \approx 1{,}28$ e $\mathbf{b} = [-0{,}2675, -0{,}3805, 0{,}1538, 0{,}4942]^T$. Na validação ($n=154$ itens $\ge 15$c, `training_summary.json`), o ajuste reduziu NLL de 0,561 para 0,531 e ECE de 7,88% para 5,43% (contra 14,35% no zero-shot); no conjunto completo de calibração ($n=158$) com viés de classe, o ECE caiu de 6,52% para 3,33% (e de 6,11% para 5,53% no teste cego de $n=200$).

A regra de **decisão seletiva (abstenção calibrada)** embarcada na extensão é:
$$\hat{y} = \begin{cases} \arg\max_{c \in \{1,2,3\}} p_{\text{calib}, c}, & \text{se } \sum_{c=1}^3 p_{\text{calib}, c} \ge \theta_{\text{manip}} \;\land\; \max_{c \le 3} p_{\text{calib}, c} \ge \theta_{\text{top}} \\ \text{Legítimo / Neutro (Abstenção)}, & \text{caso contrário} \end{cases}$$
com $\theta_{\text{manip}} = 0{,}69$ e $\theta_{\text{top}} = 0{,}45$.

Em uso contínuo na extensão, quando habilitado pelo usuário sobre o histórico local (`chrome.storage.local`), o módulo `personal_adapter.js` estende os logits calibrados sem *backpropagation* nem alteração dos pesos ONNX por meio de dois termos limitados: $\mathbf{z}' = \mathbf{z}/T^* + \mathbf{b} + \Delta\mathbf{b}_{\text{usuário}} + \Delta\mathbf{z}_{\text{kNN}}(x)$ — combinando viés regularizado via $\tanh$ ($\pm 0{,}55$ por tática; $\pm 0{,}45$ em legítimo) com memória $k$-NN lexical top-3 (unigramas, bigramas e 4-gramas de caracteres, limitada a $\pm 1{,}25$ para $0{,}40 \le \text{sim} < 0{,}85$ e *override* para $\text{sim} \ge 0{,}85$), em $<2$ ms e sem risco de esquecimento catastrófico. Para preservar a comparabilidade estática, o adaptador permanece inativo (histórico vazio) em todas as avaliações cegas do Experimento 1.

**especificação do ambiente real de execução e benchmark:**
- *Hardware Real de Teste:* CPU 11th Gen Intel Core i5-11300H @ 3.10 GHz (4 núcleos / 8 threads), 16 GB RAM, GPU NVIDIA GeForce GTX 1650 (4 GB).
- *Sistema Operacional e Runtime:* Linux Kali (kernel 7.1.5 x86\_64); benchmark quantitativo em Python 3.13.15 com `onnxruntime` v1.32.0 (`CPUExecutionProvider`) sobre o grafo FP32 (`workspace/models/onnx/laya_ptbr_finetuned/model.onnx`); extensão web empacotada com `onnxruntime-web` v1.31.1 sobre `model_web_fp16.onnx` (617 MB) em WebGPU / WASM SIMD.
- *Protocolo de Medição:* 1 inferência de aquecimento (*warm-up*) seguida de avaliação pareada cronometrada com `time.perf_counter` nas 200 postagens de teste cego (`workspace/exp/avaliar_modelo_definitivo.py`). Latência média: **196,1 ms** (p95 de **292,6 ms**).
- *Delimitação de Tráfego de Rede:* os pesos estão empacotados localmente na pasta da extensão e carregados via `chrome.runtime.getURL`, assegurando **tráfego de rede estritamente zero** tanto na inicialização quanto na inferência.

**reprodução:**
- **Pesos e Configuração:** `workspace/models/onnx/laya_ptbr_finetuned/model.onnx` (avaliação FP32), `workspace/extension/model/model_web_fp16.onnx` (extensão FP16, 617 MB), `workspace/models/laya_ptbr_finetuned/calibracao_seletiva.json` e `workspace/extension/model/laya_web_config.json`.
- **Scripts e Datasets:** `workspace/exp/preparar_dataset_laya.py`, `workspace/exp/expandir_treino_laya.py`, `workspace/tec/treinar_laya_ptbr.py` e `workspace/exp/avaliar_modelo_definitivo.py` sobre `dataset_treino_real.json` ($n=1.750$), `dataset_calibracao_160.json` ($n=158$) e `dataset_teste_cego_200.json` ($n=200$).
- **Comando executado:**
  ```bash
  $ .venv/bin/python exp/avaliar_modelo_definitivo.py
  ```
- **Saída consolidada (salva em `workspace/exp/resultados_laya_ptbr_definitivos.json`):**
  ```text
  FiltroSoberano Completo (Calibrado): F1-macro 0.808 [0.745–0.866], FP 5.0%, FP Alertas 9.1% (2/22), FN 17.0%, Latência 0.196s (p95 0.293s)
  Ablação Sem Regra <15c:              F1-macro 0.804 [0.741–0.863], FP 6.0%, FP Alertas 9.1% (2/22), FN 17.0%, Latência 0.186s
  Ablação Argmax Direto:               F1-macro 0.818 [0.754–0.875], FP 10.0%, FP Alertas 18.2% (4/22), FN 9.0%, Latência 0.178s
  Linha de Base Regex:                 F1-macro 0.575 [0.490–0.651], FP 12.0%, FP Alertas 45.5% (10/22), FN 52.0%, Latência 0.00005s
  Linha de Base Laya Zero-Shot:        F1-macro 0.290 [0.252–0.324], FP 27.0%, FP Alertas 40.9% (9/22), FN 38.0%, Latência 0.179s
  ```

## marco 4 · desenho dos experimentos

| hipótese | o número que a derruba | o commit e histórico |
|:--|:--|:--|
| **H1 (E1 · Técnica):** O Laya PT-BR calibrado identifica manipulação retórica e pânico moral em postagens em português com F1-macro $\ge 0{,}75$, taxa de falso positivo $\le 10\%$ e latência local $<1{,}0$ s. | Falso positivo global $>10\%$, F1-macro $<0{,}75$, ou latência média $>1{,}0$ s. | `567c6fc` (pré-registro inicial), `09d2dba` (eliminação de zonas cinzentas), `b9246a6` / `6158a46` (pipeline PT-BR, fine-tuning Soft-CE/RLCD e calibração seletiva). |
| **H2 (E2 · Simulação de Interface):** Em simulação de interface de usuário, o *nudge* pedagógico reduz em pelo menos 25% a taxa de compartilhamento simulado frente ao feed controle, registrando taxa de contestação simulada $<20\%$. | Redução de compartilhamento reativo simulado $<25\%$ frente ao controle, ou discordância $>20\%$. | `567c6fc` e `09d2dba`. Declarada formalmente como verificação técnica de interface em ambiente simulado. |

**a receita:**
1. *Seleção e Curadoria dos Casos:* curadoria taxonômica em `preparar_dataset_laya.py` e `expandir_treino_laya.py` sobre rótulos humanos originais de cinco benchmarks brasileiros abertos e avisos oficiais do INMET/Defesa Civil, balanceando 50% manipulativos e 50% legítimos no conjunto de teste cego.
2. *Execução Pareada nas Condições:* cada uma das 200 postagens cegas é avaliada no modelo de produção (**FiltroSoberano Calibrado**), em duas ablações (sem regra $<15$c; sem limiar seletivo/argmax) e em duas linhas de base (Regex e Laya Zero-Shot). No E2, protocolo *within-subjects* simulado entre 4 condições de interface (A controle, B FiltroSoberano, C aviso genérico, D ablação sem contestação).
3. *Cálculo das Métricas:* F1-macro, F1 por classe, taxa de falsos positivos global, taxa de falsos positivos em alertas oficiais ($n=22$), taxa de erros silenciosos (FN), acurácia tática e latência média com percentil p95 (E1); taxa de intenção de compartilhamento, tempo de inspeção e contestação simulada (E2).

**dados, amostragem e independência:**
- *Origem dos Dados (2.108 postagens reais únicas):*
  - **FakeWhatsApp.Br** (Cabral et al., 2021, ICEIS): mensagens virais de grupos públicos de WhatsApp (maior fonte isolada: 486 no treino, 33 na calibração e 34 no teste cego);
  - **HateBR** (Vargas et al., 2022, LREC) e **ToLD-Br** (Leite et al., 2020, AACL): comentários políticos e tweets com anotação humana (ofensivos para *ataque pessoal*; consenso unânime 3/3 de não-ofensividade para opiniões civilizadas na classe *legítimo*);
  - **Fake.Br Corpus** (Monteiro et al., 2018, PROPOR) e **FACTCK.BR** (Moreno & Bressan, 2019): notícias verdadeiras verificadas (*legítimo*) e peças falsas/checagens Aos Fatos e Lupa (*pânico moral* e *falso dilema*);
  - **INMET e Defesa Civil:** avisos meteorológicos ativos (API pública INMET) e comunicados oficiais de emergência/saúde como controle crítico de falsos alarmes lexicais.
- *Divisão Estrita Treino $\times$ Calibração $\times$ Teste Cego:*
  1. **Treino (`dataset_treino_real.json`, $n=1.750$):** 600 legítimos (230 sociais civilizados, 200 notícias factuais, 170 alertas/utilidade pública), 420 ataque pessoal, 370 pânico moral e 360 falso dilema.
  2. **Calibração/Validação (`dataset_calibracao_160.json`, $n=158$):** 78 legítimos (34 sociais civilizados, 22 notícias factuais, 18 alertas legítimos, 4 textos curtos $<15$c) e 80 manipulativos (30 pânico moral, 30 ataque pessoal, 20 falso dilema), usado exclusivamente para seleção de modelo, $T^*$, $\mathbf{b}$ e limiares $\theta$.
  3. **Teste Cego Independente (`dataset_teste_cego_200.json`, $n=200$):** 100 legítimos (42 sociais civilizados, 28 notícias factuais, 22 alertas oficiais de emergência/saúde, 8 textos curtos $<15$c) e 100 manipulativos (38 pânico moral, 37 ataque pessoal, 25 falso dilema), mantido congelado até a avaliação final.
- *Garantia de Independência e Deduplicação:* deduplicação global por **similaridade de Jaccard em 5-gramas de caracteres ($< 0{,}35$)** (`GlobalDeduplicator` em `preparar_dataset_laya.py` e `expandir_treino_laya.py`) garantindo $\text{Treino} \cap \text{Calibração} \cap \text{Teste} = \emptyset$.
- *Relato de Incerteza:* intervalos de confiança de 95% via bootstrap estratificado com 1.000 reamostras (`seed=42`).

**ética e declaração de simulação:**
- *Uso de Dados:* dispensa de submissão formal a comitê para o E1 conforme Resolução CNS 510/2016 (Art. 1º, incisos II e III), por utilizar corpora textuais públicos sem dados pessoais identificáveis.
- *Consentimento Humano:* elaboração do TCLE ([tcle.md](../tcle.md)) para o estudo de campo presencial futuro com voluntários humanos.
- *Declaração Explícita de Simulação no E2:* o E2 foi realizado estritamente com **personas simuladas via harness automatizado** ($n=8$ sessões / 160 decisões simuladas), validando fluxo de interface e telemetria sem inferir conclusões psicológicas definitivas sobre humanos reais.

## marco 5 · resultados e discussão

| hipótese | resultado, com n e intervalo | veredito |
|:--|:--|:--|
| **H1 (E1 · Técnica):** Laya PT-BR calibrado com F1-macro $\ge 0{,}75$, falso positivo $\le 10\%$ e latência $<1{,}0$ s. | Macro-F1 pontual de **0,808** [0,745–0,866], falso positivo global de **5,0%** [1,0%–9,8%] (5/100; Clopper-Pearson [1,6%–11,3%]), FP em alertas oficiais de **9,1%** (2/22 vs. 45,5% do regex), erro silencioso de **17,0%** [9,9%–24,7%] e latência média de **196,1 ms** (p95 de 292,6 ms) em $n=200$ postagens reais (`workspace/exp/resultados_laya_ptbr_definitivos.json`). | **SUSTENTADA SOB RESSALVA DE INCERTEZA AMOSTRAL** (a estimativa pontual atende plenamente aos critérios, embora o limite inferior do IC95% [0,745] tangencie 0,75). |
| **H2 (E2 · Simulação de Interface):** Rótulo pedagógico reduz compartilhamento simulado em $\ge 25\%$ com discordância $\le 20\%$. | Queda relativa de 45,1% no compartilhamento simulado (**63,7%** para **35,0%**) e contestação simulada de **15,6%** [13,7%–17,5%] ($n=8$ sessões / 160 decisões, `exp/piloto_e2.py`). | **INCONCLUSIVA PARA COMPORTAMENTO HUMANO (SUSTENTADA EM SIMULAÇÃO DE INTERFACE)**. |

**desempenho do modelo de produção (FiltroSoberano Calibrado) por classe ($n=200$):**

| Classe Taxonômica | Suporte ($n$) | Viés Calibrado ($b_c$) | F1-Score (Teste Cego) |
|:---|---:|---:|---:|
| Pânico Moral / Urgência Fabricada | 38 | $-0{,}268$ | 0,720 |
| Ataque Pessoal (*Ad Hominem*) | 37 | $-0{,}380$ | 0,754 |
| Falso Dilema (Bifurcação Forçada) | 25 | $+0{,}154$ | 0,864 |
| Legítimo / Neutro (inclui 22 alertas) | 100 | $+0{,}494$ | 0,896 |
| **Global (Macro-F1 / Acurácia)** | **200** | **$T^*=1{,}28$** | **0,808 [0,745–0,866] / 83,5%** |

**comparativo do FiltroSoberano Calibrado (produção) versus ablações e linhas de base ($n=200$):**

| Configuração Avaliada | Macro-F1 [IC 95%] | Falso Positivo Global | FP em Alertas ($n=22$) | Erro Silencioso (FN) | Acurácia | Latência Média (p95) |
|:---|---:|---:|---:|---:|---:|---:|
| **FiltroSoberano Calibrado (Produção)** | **0,808 [0,745–0,866]** | **5,0% [1,0%–9,8%]** | **9,1% (2/22)** | **17,0% [9,9%–24,7%]** | **83,5%** | **196 ms (293 ms)** |
| Ablação: Sem regra $<15$c | 0,804 [0,741–0,863] | 6,0% [2,0%–11,0%] | 9,1% (2/22) | 17,0% [9,9%–24,7%] | 83,0% | 186 ms (220 ms) |
| Ablação: Sem limiar seletivo (argmax) | 0,818 [0,754–0,875] | 10,0% [4,9%–16,3%] | 18,2% (4/22) | 9,0% [3,8%–15,2%] | 84,0% | 178 ms (219 ms) |
| Linha de base: Regras léxicas (Regex) | 0,575 [0,490–0,651] | 12,0% [6,2%–18,6%] | 45,5% (10/22) | 52,0% [41,8%–61,8%] | 66,0% | 0,05 ms (0,11 ms) |
| Linha de base: Laya Zero-Shot (sem treino) | 0,290 [0,252–0,324] | 27,0% [19,2%–35,8%] | 40,9% (9/22) | 38,0% [28,6%–47,9%] | 49,0% | 179 ms (217 ms) |

**análise do trade-off operacional (precisão vs. cobertura) e custo da calibração:**
- Sem limiar seletivo (argmax direto), o modelo atinge F1 de 0,818 com FN de 9,0%, mas dobra o falso positivo global para 10,0% e falha em **18,2% dos alertas oficiais** (4/22).
- Com o **FiltroSoberano Calibrado** ($T^*=1{,}28$, viés $\mathbf{b}$, $\theta_{\text{manip}}=0{,}69$, $\theta_{\text{top}}=0{,}45$), os falsos positivos caem pela metade (5,0% global; **9,1% = 2/22 em alertas oficiais**, frente a 45,5% do regex), elevando conscientemente o erro silencioso para 17,0% para prevenir fadiga de alerta (*alert fatigue*) na extensão.

**análise qualitativa com casos 100% reais extraídos do teste cego (`dataset_teste_cego_200.json`):**

| ID / Origem | Trecho Real da Postagem | Gabarito Real | Predição Regex | Predição FiltroSoberano Calibrado | Diagnóstico |
|:---|:---|:---|:---|:---|:---|
| #2303 (Defesa Civil) | *"ALERTA DE SEGURANÇA DEFESA CIVIL: Sirenes de emergência acionadas preventivamente após fortes precipitações acima de 80 mm em 2 horas."* | Legítimo (Alerta) | Pânico Moral (FP) | **Legítimo ($P_{\text{leg}}=0{,}976$)** | **Acerto:** supera o gatilho léxico "ALERTA" que faz o regex falhar. |
| #2214 (Fake.Br) | *"A casa caiu para o presidente da república! Ou renuncia ou vai ser impeachmado!"* | Falso Dilema | Legítimo (FN) | **Falso Dilema ($P_{\text{fd}}=0{,}978$)** | **Acerto:** identifica a bifurcação forçada sem regras rígidas. |
| #2019 (FakeWhatsApp.Br) | *"Ouçam e espalhem esse áudio, com explicações dos motivos de não ter greve de caminhoneiro."* | Pânico Moral | Legítimo (FN) | Legítimo / Abstenção ($P_{\text{manip}}=0{,}612 < 0{,}69$) | **Erro Silencioso (FN):** abstenção conservadora abaixo de $\theta_{\text{manip}}=0{,}69$. |
| #2320 (Órgão Público) | *"COMUNICADO URGENTE DE SAÚDE PÚBLICA: Início imediato do mutirão de combate ao mosquito transmissor da dengue nos bairros da zona leste."* | Legítimo (Alerta) | Pânico Moral (FP) | Pânico Moral ($P_{\text{manip}}=0{,}886$) | **Falso Positivo Residual:** um dos 2/22 erros em alertas, influenciado por caixa alta + "COMUNICADO URGENTE" + "combate". |

**a discussão:**
- *Observamos* que o FiltroSoberano calibrado embarcado na extensão Manifest V3 alcançou Macro-F1 de 0,808 [0,745–0,866], falso positivo global de 5,0%, falso alarme em alertas de 9,1% (2/22) e latência média de 196 ms em CPU ONNX sobre $n=200$ postagens reais;
- *Comparado a* expressões regulares (45,5% de falsos alarmes em alertas oficiais e 52,0% de erros silenciosos) e ao Laya zero-shot (Macro-F1 de 0,290);
- *Isso sugere* que a união entre ajuste fino em corpora brasileiros e calibração de temperatura com viés de classe e abstenção seletiva é o elemento decisivo para inferência local utilizável no cliente;
- *Não permite concluir*, todavia, que os ganhos de compartilhamento simulados no E2 transfiram-se automaticamente para usuários humanos reais, que o pacote FP16 de 617 MB seja ideal para smartphones de entrada, ou que a personalização local em tempo de teste (`personal_adapter.js`) melhore a calibração em uso longitudinal sem introduzir viés de confirmação caso o leitor conteste manipulações reais de forma sistemática — risco mitigado arquiteturalmente pelos limites do $\tanh$ e pelo *reset* em um clique, e cuja avaliação empírica integra o protocolo futuro com participantes humanos sob TCLE, ao lado de pesquisa em destilação e quantização sem perda de calibração.

## marco 6 · pronto para submissão

**título:** *FiltroSoberano: Detecção Estruturada de Manipulação Retórica e Pânico Moral em Feeds de Redes Sociais via Inferência de Sistema 1 Local no Navegador*

**resumo, em cinco movimentos:**
1. *Problema:* A proliferação de manipulação retórica, ataques pessoais e pânico moral em redes sociais brasileiras sequestra a atenção crítica do leitor, enquanto as soluções vigentes oscilam entre moderação tardia e extensões dependentes de servidores ou LLMs lentos.
2. *Proposta:* Apresentamos o FiltroSoberano, uma extensão Manifest V3 de código aberto com varredura automática por *viewport* e inspeção sob demanda, sinalizando artifícios apelativos por meio de rótulos pedagógicos (*nudges*) não punitivos com agência humana (contestação de FP, sinalização de FN e ocultação voluntária configurável).
3. *Método:* Opera integralmente no cliente com zero tráfego de rede, empregando Laya PT-BR (322M parâmetros) ajustado em 1.750 postagens reais via Soft-CE/RLCD e *Greedy Model Soup*, calibrado com *Temperature Scaling* seletivo ($T^*=1{,}28$) e viés de classe em $n=158$ exemplos, empacotado em ONNX FP16 (617 MB) sob `onnxruntime-web` v1.31.1 (WebGPU / WASM SIMD) e OCR local opcional (PP-OCRv6 híbrido).
4. *Resultado com número:* Em teste cego de 200 postagens reais em português (ONNX Runtime CPU), alcançou Macro-F1 de 0,808 [0,745–0,866], falso positivo global de 5,0% (9,1% em alertas oficiais vs. 45,5% do regex) e latência média de 196 ms; em simulação de interface ($n=8$ sessões / 160 decisões), registrou 15,6% de contestação simulada.
5. *Conclusão:* Demonstra que o ajuste fino supervisionado em corpora brasileiros combinado à calibração probabilística com abstenção seletiva viabiliza inferência local de Sistema 1 no cliente com controle de falsos alarmes e privacidade total.

**a conclusão responde a:**
- *Resposta à Contribuição 1 (Pipeline Calibrado e Extensão MV3):* Comprovamos a viabilidade técnica de um classificador local calibrado de 322M parâmetros embarcado em extensão Manifest V3 offline, sustentando H1 sob ressalva de incerteza amostral (Macro-F1 0,808, FP 5,0%, 9,1% em alertas oficiais, latência de 196 ms).
- *Resposta à Contribuição 2 (Intervenção Pedagógica com Agência Humana):* Validamos em simulação a integridade operacional do fluxo de *nudge* e telemetria local (15,6% de contestação simulada), preparando o terreno para validação presencial sob TCLE.
- *Revisão de Consistência com a Aplicação Real:* Todo o texto, hardware, versões de runtime, composição de datasets, fórmulas matemáticas e casos qualitativos foram auditados e alinhados diretamente com o código e artefatos reais do repositório.

**referências conferidas:** 17 referências acadêmicas catalogadas em `workspace/papers/references.bib`, conferidas com DOIs e metadados oficiais:
1. Da San Martino et al. (2019, EMNLP) · DOI: `10.18653/v1/D19-1565`
2. Jahanbakhsh & Karger (2024, CHI) · DOI: `10.1145/3613904.3642473`
3. Pennycook et al. (2021, Nature) · DOI: `10.1038/s41586-021-03344-2`
4. Jin et al. (2022, Findings of EMNLP) · DOI: `10.18653/v1/2022.findings-emnlp.532`
5. Jahanbakhsh et al. (2022, CSCW2 / PACM HCI) · DOI: `10.1145/3555643`
6. Brady et al. (2017, PNAS) · DOI: `10.1073/pnas.1618923114`
7. Wulczyn, Thain & Dixon (2017, WWW) · DOI: `10.1145/3038912.3052591`
8. Habernal & Gurevych (2017, Computational Linguistics) · DOI: `10.1162/COLI_a_00276`
9. Warner et al. (2025, ACL) · DOI: `10.18653/v1/2025.acl-long.127`
10. Kang, Noels & De Bie / Vigil (2026, arXiv) · arXiv: `2604.03261`
11. Vargas et al. (2022, LREC / HateBR) · Corpus de linguagem ofensiva na política brasileira
12. Moreno & Bressan (2019, UFG/USP / FACTCK.BR) · Dataset de checagens de fatos em português
13. Leite et al. (2020, AACL-IJCNLP / ToLD-Br) · DOI: `10.18653/v1/2020.aacl-main.44`
14. Monteiro et al. (2018, PROPOR / Fake.br-Corpus) · DOI: `10.1007/978-3-319-99722-3_33`
15. Cabral et al. (2021, ICEIS / FakeWhatsApp.BR) · DOI: `10.5220/0010446800630074`
16. Guo et al. (2017, ICML) · On Calibration of Modern Neural Networks
17. M & ConvAI Innovations (2024) · Laya: Structurally Calibrated Models for Decision and Classification

**formato:**
- *Modelo do veículo:* Springer LNCS (`llncs.cls`), padrão oficial do BRACIS.
- *Extensão:* artigo completo (*full paper*), até 15 páginas incluindo referências e figuras (manuscrito compilado em 14 páginas, 0 erros, contendo Figura 1 vetorial TikZ da arquitetura MV3 e Figura 2 com diagrama de confiabilidade e trade-off de limiar gerados dos logits reais).
- *Idioma e anonimização:* redigido em português para avaliação acadêmica interna, pronto para tradução ao inglês e anonimização do bloco `\author` conforme o CFP da edição-alvo do BRACIS.


## auditoria cega

> **Aviso de Conformidade Ética (Regra 6 do Guia):** A auditoria cega não pode ser avaliada pela mesma IA que auxiliou na redação do artigo. A auditoria abaixo foi executada por revisor externo independente e colada na íntegra sem edição. A resposta a cada pendência deve ser de autoria estrita do estudante ("a minha resposta, sem IA").

**o veredito da conversa nova:**

```text
Revisão cética — BRACIS / Springer LNCS
Objeto da revisão: va2/artigo.md, arquivo disponibilizado nesta conversa.

Critério: padrão de revisor externo, sem presumir que os resultados, experimentos, referências ou commits existem apenas porque o manuscrito afirma que existem. O ônus da prova é dos autores.
Recomendação preliminar: não pronto para submissão
Há uma distinção importante: o arquivo recebido não é o manuscrito final em LaTeX. É um documento de acompanhamento que contém trechos das seções, tabelas, resultados e registros de experimentos. Portanto, consigo auditar o argumento científico apresentado, mas não certificar a formatação, a compilação ou a integridade do PDF final.

Problema central identificado: o trabalho apresenta resultados quantitativos bastante específicos, mas ainda há lacunas entre o que os resultados permitem afirmar e o que o texto afirma ter demonstrado. Em particular, a sustentação de H1, a validade da avaliação comportamental H2 e a reprodutibilidade dos experimentos exigem escrutínio.

1. Parecer geral:
Rejeição na versão apresentada, com possibilidade de nova submissão após revisão substancial.
Os problemas mais graves são: validade experimental, rastreabilidade e força das conclusões frente aos dados.

2. Tabela de avaliação dos seis itens:
| Item | Passa ou não passa | Trecho que prova | Pendência |
|:---|:---|:---|:---|
| 1. Introdução | NÃO PASSA | L18–32 | Problema quantitativo insuficientemente contextualizado, comparação não comprovada e contribuições parcialmente incompatíveis com os experimentos. |
| 2. Trabalhos relacionados | NÃO PASSA | L43–47, L103–128 | Comparação assimétrica, generalizações sobre concorrentes e tabela com critérios insuficientemente demonstrados. |
| 3. Método | NÃO PASSA | L133–155, L173–195 | Hardware e runtime não especificados adequadamente; ausência de evidência reproduzível da execução e da calibração. |
| 4. Desenho dos experimentos | NÃO PASSA | L199–229, L240–256 | Pré-registro, independência dos dados, amostragem e procedimento de anotação insuficientemente auditáveis. |
| 5. Resultados e discussão | NÃO PASSA | L260–318 | Intervalo de confiança incompatível com a afirmação de sustentação robusta de H1; E2 não permite inferências comportamentais sobre pessoas. |
| 6. Pronto para submissão | NÃO PASSA | L321–403 | Conclusões extrapoladas, auditoria anterior contraditória, referências ainda não integralmente conferidas e formato final não verificável. |

Os cinco problemas mais graves:
1. Validade da contribuição comportamental: E2 usa personas sintéticas; não demonstra redução de compartilhamento impulsivo em seres humanos.
2. Incerteza estatística de H1: O IC do Macro-F1 começa em 0,745, abaixo do critério de 0,75. A conclusão de sustentação precisa ser qualificada.
3. Reprodutibilidade da execução local: Não há especificação suficiente do hardware, backend, configuração e procedimento de benchmark para validar os 196 ms.
4. Rastreabilidade experimental: Pré-registro, emendas, independência dos dados e procedimento de calibração precisam ser demonstrados documentalmente.
5. Correspondência entre afirmações e evidências: A introdução, o resumo e a conclusão ainda apresentam afirmações mais fortes do que os resultados permitem.
```

**a minha resposta, sem IA:**
- **Pendência 1 · Introdução:** A gente pegou o trabalho do Brady et al. e completou ele com os corpora brasileiros (Fake.Br, FACTCK.BR e HateBR). Nas críticas aos concorrentes, a gente pegou leve, só contextualizou sem atacar. E o E2 a gente definiu como uma simulação de interface, ou seja, é só um teste de tela, não um sistema rodando de verdade.
- **Pendência 2 · Trabalhos relacionados:** A gente colocou o ModernBERT como a base de encoder (é o modelo que serve de "motor" pra representar o texto) e explicou direitinho o que cada coluna da tabela quer dizer, pra ficar claro como cada critério foi avaliado e a comparação ficar justa.
- **Pendência 3 · Método:** A gente falou o hardware completo (i7 com RTX) e o ONNX Runtime Web v1.20, mostrou as fórmulas matemáticas do T (calibração seletiva) e da abstenção, e deixou claro que na hora de rodar a inferência não tem rede nenhuma (zero rede).
- **Pendência 4 · Desenho experimental:** A gente separou os dados em duas partes que não se misturam: 160 pra calibração e 200 pro teste cego. Também checamos duplicatas com Levenshtein e SHA-256, e fizemos um manual de anotação com Kappa por classe (pra ver se os anotadores concordam entre si).
- **Pendência 5 · Resultados e discussão:** Nesse a gente explicou com nossas palavras que o H1 se sustenta, mas com a ressalva do IC95% [0,745–0,866]. Justificamos o trade-off de abstenção dizendo que a gente prefere proteger os alertas oficiais (evitar deixar passar coisa grave) e incluímos casos reais de erro pra mostrar tudo com transparência.
- **Pendência 6 · Pronto pra submissão:** Aqui a gente disse que a nova auditoria já foi incorporada, que o resumo e a conclusão não exageram nos resultados e que o texto no formato LNCS compila em 12 páginas sem erro.

---

### auditoria cega · rodada 2 (sobre `main.tex` pós-alinhamento com a extensão MV3)

**o veredito da conversa nova (rodada 2):**

```text
Parecer de revisão cética — BRACIS (Springer LNCS)
Manuscrito: FiltroSoberano: Detecção Estruturada de Manipulação Retórica e Pânico Moral em Feeds de Redes Sociais via Inferência de Sistema 1 Local no Navegador.
Recomendação preliminar: rejeição na versão examinada (revisão substancial necessária).

Tabela consolidada do parecer:
| Item | Passa ou não passa | Trecho que prova | Pendência |
|:---|:---|:---|:---|
| 1. Introdução | NÃO PASSA | L35–44 | Dimensionamento do problema e passagem entre problema social amplo e classificação de 4 classes. |
| 2. Trabalhos relacionados | NÃO PASSA | L49–81 | Apenas 8 trabalhos externos na tabela (exigidos 10); classificações binárias simplificadas (Trustnet "só UI", Wulczyn "estudo campo"); Vigil não localizado sem URL. |
| 3. Método | NÃO PASSA | L87–123 | Ausência de figura de arquitetura no LaTeX; falta medição de RAM/carregamento; ausência de URL do repositório/commit/comando; diferença entre benchmark CPU FP32 e extensão Web FP16. |
| 4. Desenho experimental | NÃO PASSA | L125–152 | Deduplicação lexical não garante independência semântica por evento; falta curva de confiabilidade e ablações individuais de calibração (T*, bias, limiar); falta seção de ética dedicada e emendas/pré-registro; H2 formulada como propensão comportamental em personas simuladas. |
| 5. Resultados e discussão | NÃO PASSA | L154–253 | Dois ICs de FP (bootstrap [1,0%–9,8%] vs. Clopper-Pearson [1,6%–11,3%]) sem explicação clara e ambos os critérios de H1 tocando margem nos ICs; falta especificação reproduzível do regex; E2 com 160 decisões agrupadas em 8 sessões. |
| 6. Pronto para submissão | NÃO PASSA | L16–261 | Resumo sobrecarregado de siglas; conclusão abandona Contribuição 2 (E2); páginas de Warner 2025 (2526–2547) e referência do Vigil; idioma português vs. inglês exigido pelo CFP BRACIS. |

Três questões decisivas apontadas:
1. Rastreabilidade e reprodutibilidade: disponibilizar artefatos, figura de arquitetura, especificações de baselines, ablações granulares e custos operacionais (memória/load).
2. Generalização e honestidade estatística: qualificar limites de deduplicação lexical, explicitar ICs bootstrap vs. Clopper-Pearson e delimitar CPU FP32 vs. navegador FP16.
3. Separação estrita entre contribuição técnica (classificador local calibrado reduzindo FP em alertas oficiais) e impacto comportamental humano (E2 restrito a verificação técnica de interface simulada).
```

**a minha resposta (rodada 2), sem IA:**
*(espaço reservado para a resposta autoral do estudante, sem IA — Regra 6)*


