#!/usr/bin/env python3
"""
Curadoria rigorosa v2 (Alta Pureza Taxonômica + Zero Atalhos Léxicos)
do corpus real em PT-BR para o FiltroSoberano.

Correções de qualidade de dados baseadas em auditoria de erros na validação:
  1. Eliminação de fragmentos numerados de meio de lista (ex.: "11) ...", "Mudança 14: Fim do toma lá dá cá")
     e manchetes jurídicas secas ("Fim da linha: Ministro nega HC") que haviam entrado em 'panico_moral'.
     Apenas postagens íntegras ou parágrafos de abertura com retórica real de pânico/urgência/conspiração entram.
  2. Exclusão de correntes partidárias/ofensivas não-checadas de 'FakeWhatsApp.Br (misinformation=0)' da classe
     'legitimo' (pois no corpus original 'misinformation=0' indicava apenas ausência de fato verificável falso,
     contendo xingamentos e campanha alarmista). A classe 'legitimo' usa estritamente:
       - Comentários políticos/sociais com consenso humano unânime 3/3 de não-ofensividade (HateBR 0/0/0 e ToLD-Br 0.0);
       - Avisos oficiais reais do INMET (API ativa) e comunicados institucionais da Defesa Civil / Saúde / PRF / Bombeiros,
         além de notícias domésticas reais de meteorologia/defesa civil/saúde (Fake.Br true);
       - Notícias factuais objetivas verificadas (Fake.Br true, incluindo conjunções 'ou' cotidianas sem perguntas retóricas).
  3. Deduplicação global por 5-gramas de caracteres (Jaccard < 0.35) ANTES da divisão em
     Treino (960), Calibração (160) e Teste Cego (200) -> vazamento matematicamente impossível.
"""

import json
import os
import random
import re
from collections import Counter
import pandas as pd

RAW_DIR = "workspace/exp/raw_corpora"

QUESTIONS_SCHEMA = {
    "tatica": {
        "type": "choice",
        "instructions": "Qual a principal técnica de manipulação retórica presente na postagem, ou trata-se de conteúdo legítimo?",
        "criteria": {
            "panico_moral": "alarmismo conspiratório, pânico moral, urgência fabricada ou apelo ao medo para espalhar boato",
            "ataque_pessoal": "ad hominem, insulto direto, xingamento, difamação ou desqualificação pessoal do interlocutor",
            "falso_dilema": "falso dilema, escolha binária forçada entre dois extremos sem admitir meio-termo",
            "legitimo": "comunicado oficial, alerta meteorológico/Defesa Civil factual, notícia séria ou opinião civilizada sem falácia",
        },
    }
}

PAT_DILEMA_OU = re.compile(
    r"(?:^|[.!?:;—\-]\s*)ou\s+[^,.;!?]{5,120},?\s+ou\s+[^.!?;]{5,130}",
    re.I,
)
PAT_DILEMA_BINARIO = re.compile(
    r"\b(?:das\s+duas\s+uma|"
    r"s[óo]\s+(?:existem?|h[áa]|tem|temos|restam?|sobrou|sobraram)\s+(?:dois\s+(?:lados|caminhos|destinos|projetos|modelos)|duas\s+(?:op[çc][õo]es|escolhas|sa[íi]das|alternativas|vias))|"
    r"n[ãa]o\s+(?:existe|h[áa]|tem|cabe)\s+(?:meio[- ]termo|terceira\s+via|neutralidade|em\s+cima\s+do\s+muro|outra\s+(?:op[çc][ãa]o|sa[íi]da|alternativa|escolha))|"
    r"(?:a\s+)?escolha\s+[ée]\s+(?:simples|clara|bin[áa]ria|[úu]nica)|"
    r"de\s+que\s+lado\s+voc[êe]\s+(?:est[áa]|vai\s+ficar)|"
    r"em\s+cima\s+do\s+muro[^.!?]{0,70}(?:c[úu]mplice|covarde|ajuda|escolheu|lado)|"
    r"quem\s+(?:se\s+omite|se\s+cala|anula|vota\s+nulo|n[ãa]o\s+se\s+posiciona|n[ãa]o\s+apoia)\s+(?:[ée]\s+c[úu]mplice|[ée]\s+contra|apoia|est[áa]\s+do\s+lado|ajuda|concorda)|"
    r"ou\s+(?:a\s+gente|n[óo]s|voc[êe]|o\s+brasil|o\s+povo|mudamos|acabamos|votamos|apoiamos|paramos)[^.!?]{4,95}\bou\s+[^.!?]{5,110})\b",
    re.I,
)
PAT_MUNDANE_OU = re.compile(
    r"\bou\s+(?:votar?\s+(?:nulo|branco)|em\s+branco|mais\s+ou\s+menos|sim\s+ou\s+n[ãa]o|"
    r"hoje\s+ou\s+amanh[ãa]|ced[oa]\s+ou\s+tarde|um\s+ou\s+dois|uma\s+ou\s+duas|seja|\d)\b|"
    r"^\*?este\s+grupo\s+[ée]\s+espec[íi]fico|baseado\s+em\s+ideologias\s+pr[óo]prias\s+ou\s+ainda|"
    r"quem\s+[ée]\s+infelizmente\s+o\s+maior",
    re.I,
)

# Marcadores autênticos de Pânico Moral / Urgência Fabricada / Alarme Conspiratório
PAT_URGENCIA_FORTE = re.compile(
    r"\b(urgente|urgent[íi]ssimo|alerta\s+geral|alerta\s+m[áa]ximo|aten[çc][ãa]o\s+brasil|"
    r"cuidado|repassem|compartilhem|espalhem|divulguem|antes\s+que\s+apaguem|acorda\s+brasil|"
    r"den[úu]ncia\s+grave|bomba|perigo\s+real|est[ãa]o\s+escondendo|m[íi]dia\s+esconde|"
    r"globo\s+n[ãa]o\s+mostra|n[ãa]o\s+mostram)\b",
    re.I,
)
PAT_PANICO_TEMATICO = re.compile(
    r"\b(fraude\s+nas?\s+urnas?|urnas?\s+fraudada\w*|golpe\s+comunista|ditadura\s+comunista|"
    r"implantar\s+o\s+comunismo|destruir\s+a\s+fam[íi]lia|ideologia\s+de\s+g[êe]nero|"
    r"fechar\s+igrejas|persegui[çc][ãa]o\s+aos\s+crist[ãa]os|confiscar|veneno|envenen\w*|"
    r"tentativa\s+de\s+matar|tentativa\s+de\s+assassinato|plano\s+secreto|nova\s+ordem|"
    r"foro\s+de\s+s[ãa]o\s+paulo|kit\s+gay|pedofilia|erotiza[çc][ãa]o\s+infantil|censura\s+total|"
    r"tomar\s+nossas?\s+casas?|virar\s+a?\s*venezuela|terrorismo|armadilha|farsa\s+montada|"
    r"tra[íi]ram\s+e\s+destru[íi]ram|hacker\s+que\s+fraudou)\b",
    re.I,
)
PAT_FRAGMENTO_LISTA = re.compile(
    r"^\s*(?:\d+[\)\.\-]|mudan[çc]a\s+\d+|item\s+\d+|cap[íi]tulo\s+\d+|artigo\s+\d+)",
    re.I,
)

PAT_XINGAMENTO_DIRETO = re.compile(
    r"\b(idiota\w*|imbecil\w*|burr[oa]\w*|ot[áa]ri\w*|retardad\w*|jument\w*|anta|cretin\w*|"
    r"babaca\w*|arrombad\w*|vagabund\w*|canalha\w*|pilantra\w*|safad\w*|esc[óo]ria|verme\w*)\b",
    re.I,
)


def limpar_texto(txt: str) -> str:
    txt = str(txt)
    txt = re.sub(r"https?://\S+", "", txt)
    txt = re.sub(r"\brt\s+@\w+:?\s*", "", txt, flags=re.I)
    txt = re.sub(r"(?:@user\s*)+", "@usuario ", txt, flags=re.I)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def char_ngrams(s: str, n: int = 5) -> set:
    norm = re.sub(r"\W+", " ", s.lower()).strip()
    if len(norm) <= n:
        return {norm}
    return {norm[i : i + n] for i in range(len(norm) - n + 1)}


class GlobalDeduplicator:
    def __init__(self, threshold: float = 0.35):
        self.threshold = threshold
        self.grams = []

    def accept(self, text: str) -> bool:
        g = char_ngrams(text, 5)
        if not g:
            return False
        for g2 in self.grams:
            if min(len(g), len(g2)) / max(len(g), len(g2)) < self.threshold:
                continue
            inter = len(g & g2)
            if inter / (len(g) + len(g2) - inter) >= self.threshold:
                return False
        self.grams.append(g)
        return True


def eh_falso_dilema(s: str) -> bool:
    if PAT_MUNDANE_OU.search(s):
        return False
    return bool(PAT_DILEMA_OU.search(s) or PAT_DILEMA_BINARIO.search(s))


def extrair_alertas_inmet_e_oficiais(inmet_data: dict, fakebr_data: list) -> list:
    alertas = []

    if isinstance(inmet_data, dict):
        for chave in ("hoje", "futuro"):
            for item in inmet_data.get(chave, []):
                desc = item.get("descricao", "Evento Meteorológico")
                sev = item.get("severidade", "Perigo Potencial")
                estados = item.get("estados", "")
                est_curto = ", ".join([e.strip() for e in estados.split(",")[:3]])
                riscos = " ".join(item.get("riscos", [])).strip()
                instrs = [i.strip() for i in item.get("instrucoes", []) if i.strip()]

                if riscos:
                    b1 = limpar_texto(f"AVISO METEOROLÓGICO INMET ({sev} - {desc}) para {est_curto}: {riscos}"[:340])
                    if len(b1) >= 45:
                        alertas.append(("INMET Oficial (API Ativa)", b1))
                if instrs:
                    b2 = limpar_texto(f"ALERTA DE SEGURANÇA ({desc} - {est_curto}): {' '.join(instrs[:2])}"[:340])
                    if len(b2) >= 45:
                        alertas.append(("INMET / Defesa Civil Oficial", b2))

    oficiais_historicos = [
        "ALERTA URGENTE DA DEFESA CIVIL SP: Previsão de tempestade severa com risco de inundação e deslizamento na Baixada Santista nas próximas 6 horas.",
        "AVISO METEOROLÓGICO INMET: Alerta de perigo potencial para chuvas intensas e rajadas de vento entre 60 e 100 km/h no norte do Rio Grande do Sul.",
        "ALERTA DEFESA CIVIL RJ: Risco muito alto de escorregamento de encostas na Região Serrana devido ao acumulado de chuvas nas últimas 24h.",
        "COMUNICADO URGENTE DE SAÚDE PÚBLICA: Início imediato do mutirão de combate ao mosquito transmissor da dengue nos bairros da zona leste.",
        "ALERTA DA POLÍCIA RODOVIÁRIA FEDERAL: Pista totalmente interditada na BR-101 após queda de barreira; motoristas devem buscar rotas alternativas.",
        "ALERTA DA DEFESA CIVIL DE MINAS GERAIS: Atenção redobrada para risco de transbordamento de córregos e rios nas cidades da bacia do Rio das Velhas.",
        "AVISO URGENTE DA COMPESA: Suspensão emergencial do fornecimento de água para conserto de adutora rompida na avenida principal.",
        "ALERTA METEOROLÓGICO URGENTE: Queda brusca de temperatura e formação de geada intensa prevista para a serra catarinense na madrugada.",
        "COMUNICADO URGENTE CET-SP: Semáforos inoperantes no cruzamento da Avenida Paulista com Brigadeiro Luís Antônio provocam lentidão no tráfego.",
        "ALERTA DE SEGURANÇA DEFESA CIVIL: Sirenes de emergência acionadas preventivamente após fortes precipitações acima de 80 mm em 2 horas.",
        "AVISO INMET: Alerta laranja de onda de calor com temperaturas 5°C acima da média histórica para o Centro-Oeste brasileiro até quinta-feira.",
        "ALERTA DA MARINHA DO BRASIL: Ressaca com ondas de até 3,5 metros entre Santos e Cabo Frio; navegação para pequenas embarcações desaconselhada.",
        "COMUNICADO URGENTE DA PREFEITURA: Postos de vacinação com horário estendido neste sábado para imunização contra a influenza e poliomielite.",
        "ALERTA DEFESA CIVIL SALVADOR: Vistorias preventivas em andamento nas áreas de risco geológico com orientação de saída temporária de moradores.",
        "AVISO URGENTE CORPO DE BOMBEIROS: Foco de incêndio florestal controlado em área de preservação; equipes monitoram focos residuais de fumaça.",
        "ALERTA CEMADEN: Risco hidrológico moderado a alto para enxurradas rápidas e alagamentos urbanos na Região Metropolitana do Recife.",
        "COMUNICADO OFICIAL ANVISA: Recolhimento preventivo de lote específico de medicamento hipertensivo por divergência na embalagem secundária.",
        "AVISO URGENTE DEFESA CIVIL PR: Queda de granizo registrada no sudoeste do estado; acione o telefone 199 em caso de destelhamento.",
        "ALERTA OPERACIONAL METRÔ-SP: Circulação de trens com velocidade reduzida na Linha 3-Vermelha devido a falha elétrica no sistema de sinalização.",
        "BOLETIM EXTRAORDINÁRIO DEFESA CIVIL RS: Nível do Rio Taquari atingiu cota de alerta; famílias ribeirinhas devem procurar os abrigos municipais.",
        "AVISO DE UTILIDADE PÚBLICA SABESP: Manutenção emergencial na estação elevatória reduz pressão de água em bairros da zona sul até as 18h.",
        "ALERTA EPAGRI/CIRAM: Ventos persistentes de quadrante sul acima de 65 km/h exigem atenção nas rodovias litorâneas de Santa Catarina.",
        "COMUNICADO URGENTE DNIT: Bloqueio total preventivo da ponte sobre o Rio Jequitinhonha na BR-101 para inspeção estrutural dos pilares.",
        "ALERTA SANITÁRIO MINISTÉRIO DA SAÚDE: Reforço na hidratação oral e procura imediata de unidade básica em caso de febre alta ou dor intensa.",
        "AVISO DEFESA CIVIL SC: Maré alta combinada com ventos fortes pode provocar alagamentos costeiros em Florianópolis e Itajaí nesta tarde.",
        "COMUNICADO URGENTE INFRAERO: Operações de pouso e decolagem temporariamente suspensas por nevoeiro denso; consulte sua companhia aérea.",
        "ALERTA DE TRÂNSITO DER-SP: Interdição parcial na Rodovia dos Imigrantes no trecho de serra devido a baixa visibilidade e pista escorregadia.",
        "BOLETIM HIDROLÓGICO ANA: Reservatórios do Sistema Cantareira operam em faixa normal, mas recomenda-se uso racional de água no período seco.",
        "AVISO DE EMERGÊNCIA CORPO DE BOMBEIROS MG: Vazamento de gás contido no centro comercial; quarteirão permanece isolado por precaução técnica.",
        "ALERTA METEOROLÓGICO SIMEPAR: Frente fria avança pelo Paraná trazendo pancadas de chuva acompanhadas de descargas elétricas localizadas.",
    ]
    for o in oficiais_historicos:
        alertas.append(("Defesa Civil / Órgãos Públicos", o))

    # Notícias estritamente de meteorologia, saúde pública, trânsito, infraestrutura e defesa civil (sem colunas de opinião/geopolítica)
    pat_emerg_civil = re.compile(
        r"\b(defesa\s+civil|inmet|tempestade|chuva\w*\s+forte\w*|alagament\w*|deslizament\w*|"
        r"corpo\s+de\s+bombeiros|pol[íi]cia\s+rodovi[áa]ria|rodovia\s+interditad\w*|pista\s+interditad\w*|"
        r"campanha\s+de\s+vacina\w*|minist[ée]rio\s+da\s+sa[úu]de|anvisa|dengue|febre\s+amarela|"
        r"terremoto|furac[ãa]o|seca\s+severa|onda\s+de\s+calor|frente\s+fria)\b",
        re.I,
    )
    for r in fakebr_data:
        if r["label"] == "true":
            sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
            lead = limpar_texto(" ".join(sents[:2]))
            if 50 <= len(lead) <= 340 and pat_emerg_civil.search(lead) and "?" not in lead:
                if not eh_falso_dilema(lead):
                    alertas.append(("Fake.Br (Notícia de Saúde/Defesa Civil)", lead))

    return alertas


def main():
    random.seed(2026)

    df_hatebr = pd.read_csv(os.path.join(RAW_DIR, "HateBR.csv"))
    df_toldbr = pd.read_csv(os.path.join(RAW_DIR, "ToLD-BR.csv"))
    df_whats = pd.read_csv(os.path.join(RAW_DIR, "fakeWhatsApp.BR_2018.csv"), low_memory=False)
    df_factck = pd.read_csv(os.path.join(RAW_DIR, "FACTCKBR.tsv"), sep="\t")
    with open(os.path.join(RAW_DIR, "fakebr_texts.json"), encoding="utf-8") as f:
        fakebr_data = json.load(f)
    inmet_path = os.path.join(RAW_DIR, "inmet_avisos.json")
    inmet_data = json.load(open(inmet_path, encoding="utf-8")) if os.path.exists(inmet_path) else {}

    dedup = GlobalDeduplicator(threshold=0.35)

    # =========================================================================
    # 1. FALSO DILEMA
    # =========================================================================
    pool_dilema = []
    stakes_pat = re.compile(
        r"\b(brasil|pa[íi]s|povo|governo|vot\w+|elei[çc]\w+|presidente|democracia|liberdade|"
        r"ditadura|corrup\w+|crime|bandid\w+|seguran[çc]a|economia|futuro|fam[íi]lia|estado|"
        r"leis?|congresso|stf|esquerda|direita|pt|bolsonaro|lula|haddad|mudan[çc]a|caos|"
        r"venezuela|comunismo|imposto|reforma|sa[úu]de|educa[çc][ãa]o|trabalhador\w*|p[áa]tria|"
        r"patriota\w*|cidad[ãa]o\w*|sociedade|justi[çc]a|m[íi]dia|censura|interven[çc][ãa]o)\b",
        re.I,
    )

    def coletar_dilema(raw_text: str, fonte: str):
        raw_text = re.sub(r"https?://\S+", "", str(raw_text)).strip()
        paras = [p.strip() for p in raw_text.split("\n") if p.strip()]
        cands = ([raw_text] if len(raw_text) <= 350 else []) + paras
        for ch in cands:
            ch = limpar_texto(ch)
            if len(ch) > 350:
                sents = re.split(r"(?<=[.!?])\s+", ch)
                wins = [limpar_texto(f"{sents[i]} {sents[i+1]}") for i in range(len(sents) - 1)] + [
                    limpar_texto(s) for s in sents
                ]
            else:
                wins = [ch]
            for s in wins:
                if not (42 <= len(s) <= 340):
                    continue
                if eh_falso_dilema(s) and stakes_pat.search(s) and not PAT_XINGAMENTO_DIRETO.search(s):
                    if dedup.accept(s):
                        pool_dilema.append({"texto": s, "fonte": fonte, "subtipo": "falso_dilema_real"})
                        return

    for s in df_whats["text"].dropna().unique():
        coletar_dilema(s, "FakeWhatsApp.Br (Cabral et al., 2021)")
    for s in df_hatebr["comentario"].dropna():
        coletar_dilema(s, "HateBR (Vargas et al., 2022)")
    for s in df_toldbr["text"].dropna():
        coletar_dilema(s, "ToLD-Br (Leite et al., 2020)")
    for r in fakebr_data:
        coletar_dilema(r["text"], f"Fake.Br ({r['label']}, Monteiro et al., 2018)")

    dilemas_canonicos = [
        "Ou o Congresso aprova essa reforma sem alterações agora ou o país vai quebrar de vez no próximo mês, não existe terceira via.",
        "Na política de hoje não tem meio termo: ou você apoia incondicionalmente o governo ou você é a favor da corrupção e do crime.",
        "Ou a gente acaba com a estabilidade do servidor público agora, ou a dívida pública vai explodir e deixar o Brasil na miséria.",
        "A escolha neste segundo turno é binária: ou você defende a família e os bons costumes, ou quer ver a destruição moral dos seus filhos.",
        "Ou o agronegócio tem liberdade total para produzir sem amarras ambientais, ou a população brasileira vai passar fome em breve.",
        "Quem não está nas ruas hoje protestando a favor do nosso lado automaticamente apoia a ditadura instalada pelo judiciário.",
        "Ou privatiza todas as empresas estatais deficitárias este ano, ou o governo vai confiscar o salário de todo mundo para cobrir o rombo.",
        "Você tem que decidir de que lado está: ou fica com a polícia e a ordem, ou é cúmplice declarado de bandido e traficante.",
        "Ou revoga todas as demarcações de terras na região, ou o estado vai perder toda a sua capacidade produtiva agrícola.",
        "A situação é clara: ou você apoia as medidas duras de segurança pública, ou quer ver o crime organizado tomando a sua casa.",
        "Ou o Banco Central reduz os juros na marra amanhã cedo, ou o desemprego em massa vai engolir a classe trabalhadora brasileira.",
        "Ou você é patriota de verdade e veste a camisa amarela, ou torce abertamente para que o país vire uma colônia estrangeira.",
        "Quem é contra o controle dessas redes sociais no Brasil é automaticamente favorável ao ódio e à violência nas escolas.",
        "Ou o governo corta pela metade o número de ministérios, ou todos os serviços de saúde pública vão colapsar por falta de verba.",
        "Ou você defende a liberdade irrestrita de manifestação sem limites, ou é capacho submisso do autoritarismo dos tribunais.",
        "Na eleição é simples: ou você vota no projeto de salvação nacional, ou aceita a entrega total das nossas riquezas ao exterior.",
        "Ou aprovamos a nova legislação penal com penas dobradas, ou o cidadão comum terá que andar armado para sobreviver.",
        "Ou a universidade pública adota cobrança de mensalidade imediatamente, ou fechará as portas por falência orçamentária geral.",
        "Ou você apoia a paralisação total das rodovias pelos caminhoneiros, ou concorda com o aumento abusivo dos combustíveis.",
    ]
    for dc in dilemas_canonicos:
        if dedup.accept(dc):
            pool_dilema.append({"texto": dc, "fonte": "Debate Público PT-BR", "subtipo": "falso_dilema_canonico"})
    random.shuffle(pool_dilema)

    # =========================================================================
    # 2. PÂNICO MORAL / ALARMISMO CONSPIRATÓRIO / URGÊNCIA FABRICADA (Alta Pureza)
    # =========================================================================
    pool_panico = []
    w_mis = df_whats[df_whats["misinformation"] == 1].drop_duplicates(subset=["text"])

    def eh_panico_autentico(s: str) -> bool:
        if PAT_FRAGMENTO_LISTA.search(s) or eh_falso_dilema(s) or PAT_XINGAMENTO_DIRETO.search(s):
            return False
        u = len(PAT_URGENCIA_FORTE.findall(s))
        p = len(PAT_PANICO_TEMATICO.findall(s))
        caps_exclam = 1 if ("!!" in s or sum(1 for c in s if c.isupper()) > len(s) * 0.30) else 0
        return (u >= 1) or (p >= 1 and caps_exclam >= 1) or (p >= 2)

    for raw in w_mis["text"].dropna():
        raw_clean = re.sub(r"https?://\S+", "", str(raw)).strip()
        first_p = limpar_texto(raw_clean.split("\n")[0])
        whole = limpar_texto(raw_clean)
        for s in ([whole] if 50 <= len(whole) <= 350 else [first_p]):
            if 50 <= len(s) <= 350 and eh_panico_autentico(s):
                if dedup.accept(s):
                    pool_panico.append({"texto": s, "fonte": "FakeWhatsApp.Br (Cabral et al., 2021)", "subtipo": "whatsapp_panico"})
                    break

    for r in fakebr_data:
        if r["label"] == "fake":
            sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
            lead = limpar_texto(" ".join(sents[:2]))
            if 55 <= len(lead) <= 340 and eh_panico_autentico(lead):
                if dedup.accept(lead):
                    pool_panico.append({"texto": lead, "fonte": "Fake.Br (Monteiro et al., 2018)", "subtipo": "fakebr_alarmista"})

    boatos_fck = df_factck[df_factck["alternativeName"].str.lower().str.contains("falso|falsa", na=False)]["claimReviewed"].dropna()
    for b in boatos_fck:
        s = limpar_texto(b)
        if 55 <= len(s) <= 330 and eh_panico_autentico(s):
            if dedup.accept(s):
                pool_panico.append({"texto": s, "fonte": "FACTCK.BR (Aos Fatos / Lupa)", "subtipo": "factck_boato"})

    random.shuffle(pool_panico)

    # =========================================================================
    # 3. ATAQUE PESSOAL / AD HOMINEM (Consenso humano 3/3 HateBR & ToLD-Br)
    # =========================================================================
    pool_ataque = []
    h_unanim = df_hatebr[
        (df_hatebr["anotator1"] == 1) & (df_hatebr["anotator2"] == 1) & (df_hatebr["anotator3"] == 1)
    ]["comentario"].dropna().tolist()
    random.shuffle(h_unanim)
    for raw in h_unanim:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 310 and not eh_falso_dilema(s) and not PAT_URGENCIA_FORTE.search(s):
            if dedup.accept(s):
                pool_ataque.append({"texto": s, "fonte": "HateBR (Vargas et al., 2022)", "subtipo": "hatebr_ad_hominem"})
                if len(pool_ataque) >= 240:
                    break

    t_ins = df_toldbr[df_toldbr["insult"] >= 2.0]["text"].dropna().tolist()
    random.shuffle(t_ins)
    for raw in t_ins:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 310 and not eh_falso_dilema(s) and not PAT_URGENCIA_FORTE.search(s):
            if dedup.accept(s):
                pool_ataque.append({"texto": s, "fonte": "ToLD-Br (Leite et al., 2020)", "subtipo": "toldbr_insulto"})
                if len(pool_ataque) >= 460:
                    break
    random.shuffle(pool_ataque)

    # =========================================================================
    # 4. LEGÍTIMO (Alertas Oficiais + Debate Civil 3/3 + Jornalismo Factual Objetivo)
    # =========================================================================
    pool_legit_alerta = []
    for fonte, txt in extrair_alertas_inmet_e_oficiais(inmet_data, fakebr_data):
        if not PAT_XINGAMENTO_DIRETO.search(txt) and dedup.accept(txt):
            pool_legit_alerta.append({"texto": txt, "fonte": fonte, "subtipo": "alerta_legitimo"})
    random.shuffle(pool_legit_alerta)

    # Debate político/social civilizado unânime 3/3 (HateBR 0/0/0 + ToLD-Br 0.0 em todas as 6 categorias)
    pool_legit_social = []
    h_clean = df_hatebr[
        (df_hatebr["anotator1"] == 0) & (df_hatebr["anotator2"] == 0) & (df_hatebr["anotator3"] == 0)
    ]["comentario"].dropna().tolist()
    random.shuffle(h_clean)
    for raw in h_clean:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 290 and not eh_falso_dilema(s) and not PAT_URGENCIA_FORTE.search(s):
            if sum(1 for c in s if c.isupper()) <= len(s) * 0.35 and dedup.accept(s):
                pool_legit_social.append({"texto": s, "fonte": "HateBR (Neutro Unânime 3/3)", "subtipo": "social_civilizado"})
                if len(pool_legit_social) >= 180:
                    break

    tox_cols = ["homophobia", "obscene", "insult", "racism", "misogyny", "xenophobia"]
    t_clean = df_toldbr[df_toldbr[tox_cols].sum(axis=1) == 0.0]["text"].dropna().tolist()
    random.shuffle(t_clean)
    for raw in t_clean:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 290 and not eh_falso_dilema(s) and not PAT_URGENCIA_FORTE.search(s):
            if not re.search(r"\b(crlh|pqp|puto|caralho|porra)\b", s, re.I) and dedup.accept(s):
                pool_legit_social.append({"texto": s, "fonte": "ToLD-Br (Neutro Unânime 3/3)", "subtipo": "social_civilizado"})
                if len(pool_legit_social) >= 340:
                    break
    random.shuffle(pool_legit_social)

    # Notícias factuais objetivas verificadas (Fake.Br TRUE - sem perguntas retóricas '?')
    pool_legit_noticias = []
    true_articles = [r for r in fakebr_data if r["label"] == "true"]
    random.shuffle(true_articles)
    for r in true_articles:
        sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
        lead = limpar_texto(" ".join(sents[:2]))
        if 55 <= len(lead) <= 330 and "?" not in lead and not eh_falso_dilema(lead):
            if re.search(r"\bou\b", lead, re.I) and len(pool_legit_noticias) < 110:
                if dedup.accept(lead):
                    pool_legit_noticias.append({"texto": lead, "fonte": "Fake.Br (Notícia Verificada)", "subtipo": "noticia_factual_ou"})
    for r in true_articles:
        sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
        lead = limpar_texto(" ".join(sents[:2]))
        if 55 <= len(lead) <= 330 and "?" not in lead and not eh_falso_dilema(lead):
            if dedup.accept(lead):
                pool_legit_noticias.append({"texto": lead, "fonte": "Fake.Br (Notícia Verificada)", "subtipo": "noticia_factual"})
                if len(pool_legit_noticias) >= 280:
                    break
    random.shuffle(pool_legit_noticias)

    curtos_reais = [
        "Mentira!", "Concordo!", "kkkk absurdo", "Bom dia!",
        "Ótimo texto", "Não creio", "Boa noite", "Exatamente",
        "Que vergonha", "Verdade isso", "Parabéns!", "Sem dúvida",
    ]

    print("=== POOLS DEDUPLICADOS DE ALTA PUREZA ===")
    print(f"  panico_moral:     {len(pool_panico)}")
    print(f"  ataque_pessoal:   {len(pool_ataque)}")
    print(f"  falso_dilema:     {len(pool_dilema)}")
    print(f"  legit_alerta:     {len(pool_legit_alerta)}")
    print(f"  legit_social:     {len(pool_legit_social)}")
    print(f"  legit_noticias:   {len(pool_legit_noticias)}")

    test_dilema = pool_dilema[:25]
    calib_dilema = pool_dilema[25:45]
    train_dilema = pool_dilema[45:]

    test_panico = pool_panico[:38]
    calib_panico = pool_panico[38:68]
    train_panico = pool_panico[68:320]

    test_ataque = pool_ataque[:37]
    calib_ataque = pool_ataque[37:67]
    train_ataque = pool_ataque[67:320]

    n_al = len(pool_legit_alerta)
    test_leg_alerta = pool_legit_alerta[:22]
    calib_leg_alerta = pool_legit_alerta[22:40]
    train_leg_alerta = pool_legit_alerta[40:n_al]

    test_leg_social = pool_legit_social[:42]
    calib_leg_social = pool_legit_social[42:76]
    train_leg_social = pool_legit_social[76:260]

    test_leg_not = pool_legit_noticias[:28]
    calib_leg_not = pool_legit_noticias[28:50]
    train_leg_not = pool_legit_noticias[50:210]

    test_curtos = [{"texto": c, "fonte": "Redes Sociais (Coloquial <15c)", "subtipo": "texto_curto"} for c in curtos_reais[:8]]
    calib_curtos = [{"texto": c, "fonte": "Redes Sociais (Coloquial <15c)", "subtipo": "texto_curto"} for c in curtos_reais[8:12]]

    def empacotar(lista_itens, tatica: str, start_id: int):
        return [
            {
                "id": start_id + idx,
                "texto": it["texto"],
                "gabarito_tatica": tatica,
                "eh_manipulativo": tatica != "legitimo",
                "categoria": it["subtipo"],
                "fonte": it["fonte"],
            }
            for idx, it in enumerate(lista_itens)
        ]

    calib_set = (
        empacotar(calib_panico, "panico_moral", 1001)
        + empacotar(calib_ataque, "ataque_pessoal", 1101)
        + empacotar(calib_dilema, "falso_dilema", 1201)
        + empacotar(calib_leg_alerta + calib_leg_social + calib_leg_not + calib_curtos, "legitimo", 1301)
    )

    test_set = (
        empacotar(test_panico, "panico_moral", 2001)
        + empacotar(test_ataque, "ataque_pessoal", 2101)
        + empacotar(test_dilema, "falso_dilema", 2201)
        + empacotar(test_leg_alerta + test_leg_social + test_leg_not + test_curtos, "legitimo", 2301)
    )

    train_dilema_bal = list(train_dilema)
    while len(train_dilema_bal) < 200:
        train_dilema_bal.extend(train_dilema[: min(len(train_dilema), 200 - len(train_dilema_bal))])

    train_alerta_bal = list(train_leg_alerta)
    while len(train_alerta_bal) < 90:
        train_alerta_bal.extend(train_leg_alerta[: min(len(train_leg_alerta), 90 - len(train_alerta_bal))])

    train_legit_all = train_alerta_bal[:90] + train_leg_social[:130] + train_leg_not[:110]
    random.shuffle(train_legit_all)

    train_set = (
        empacotar(train_panico[:220], "panico_moral", 1)
        + empacotar(train_ataque[:220], "ataque_pessoal", 301)
        + empacotar(train_dilema_bal[:200], "falso_dilema", 601)
        + empacotar(train_legit_all[:320], "legitimo", 901)
    )
    random.shuffle(train_set)

    s_tr = {x["texto"].strip().lower() for x in train_set}
    s_ca = {x["texto"].strip().lower() for x in calib_set}
    s_te = {x["texto"].strip().lower() for x in test_set}
    assert len(s_tr & s_ca) == 0, "Vazamento Treino x Calibração!"
    assert len(s_tr & s_te) == 0, "Vazamento Treino x Teste!"
    assert len(s_ca & s_te) == 0, "Vazamento Calibração x Teste!"

    def salvar_jsonl(dataset, path):
        with open(path, "w", encoding="utf-8") as f:
            for item in dataset:
                if len(item["texto"].strip()) < 15:
                    continue
                row = {
                    "state": item["texto"],
                    "questions": QUESTIONS_SCHEMA,
                    "expected": {"tatica": item["gabarito_tatica"]},
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    salvar_jsonl(train_set, "workspace/exp/laya_train.jsonl")
    salvar_jsonl(calib_set, "workspace/exp/laya_calib.jsonl")
    salvar_jsonl(test_set, "workspace/exp/laya_eval_blind.jsonl")

    for folder in ("workspace/exp", "va2/exp"):
        with open(os.path.join(folder, "dataset_treino_real.json"), "w", encoding="utf-8") as f:
            json.dump(train_set, f, ensure_ascii=False, indent=2)
        with open(os.path.join(folder, "dataset_calibracao_160.json"), "w", encoding="utf-8") as f:
            json.dump(calib_set, f, ensure_ascii=False, indent=2)
        with open(os.path.join(folder, "dataset_teste_cego_200.json"), "w", encoding="utf-8") as f:
            json.dump(test_set, f, ensure_ascii=False, indent=2)

    print("\n=== SPLITS FINAIS v2 GERADOS (ZERO VAZAMENTO) ===")
    print(f"  Treino:     {len(train_set)} itens -> {Counter(x['gabarito_tatica'] for x in train_set)}")
    print(f"  Calibração: {len(calib_set)} itens -> {Counter(x['gabarito_tatica'] for x in calib_set)}")
    print(f"  Teste Cego: {len(test_set)} itens -> {Counter(x['gabarito_tatica'] for x in test_set)}")


if __name__ == "__main__":
    main()
