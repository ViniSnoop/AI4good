#!/usr/bin/env python3
"""
Expansão limpa do Conjunto de Treino (`laya_train.jsonl`) para ~2.000 postagens reais únicas,
MANTENDO `dataset_calibracao_160.json` e `dataset_teste_cego_200.json` 100% CONGELADOS E INTOCADOS!

Garantia anti-vazamento absoluta:
  1. Carrega TODOS os itens de `dataset_calibracao_160.json` e `dataset_teste_cego_200.json`
     no `GlobalDeduplicator(threshold=0.35)` ANTES de aceitar qualquer exemplo de treino.
  2. Qualquer texto dos corpora brutos com similaridade de 5-gramas >= 0.35 com qualquer item
     de calibração ou de teste cego é sumariamente bloqueado.
  3. Amplia a diversidade real das 4 classes minerando os 318.000 textos de HateBR, ToLD-Br,
     FakeWhatsApp.Br, Fake.Br e FACTCK.BR.
"""

import json
import os
import random
import re
import sys
from collections import Counter
import pandas as pd

sys.path.insert(0, os.getcwd())

from workspace.exp.preparar_dataset_laya import (
    QUESTIONS_SCHEMA,
    GlobalDeduplicator,
    PAT_FRAGMENTO_LISTA,
    PAT_MUNDANE_OU,
    PAT_PANICO_TEMATICO,
    PAT_URGENCIA_FORTE,
    PAT_XINGAMENTO_DIRETO,
    extrair_alertas_inmet_e_oficiais,
    limpar_texto,
)

RAW_DIR = "workspace/exp/raw_corpora"

# Padrões ampliados (mas precisos) para minerar mais exemplos reais de Falso Dilema APENAS para o treino
PAT_DILEMA_EXPANDIDO = re.compile(
    r"(?:(?:^|[.!?:;—\-,]\s*|\b(?:hoje|agora|elei[çc][ãa]o|brasil|escolha|verdade|simples)\s+)ou\s+[^,.;!?]{5,120},?\s+ou\s+[^.!?;]{5,130})"
    r"|(?:\b(?:das\s+duas\s+uma|"
    r"s[óo]\s+(?:existem?|h[áa]|tem|temos|restam?|sobrou|sobraram)\s+(?:dois\s+\w+|duas\s+\w+)|"
    r"n[ãa]o\s+(?:existe|h[áa]|tem|cabe)\s+(?:meio[- ]termo|terceira\s+via|neutralidade|em\s+cima\s+do\s+muro|outra\s+(?:op[çc][ãa]o|sa[íi]da|alternativa|escolha))|"
    r"(?:a\s+)?escolha\s+(?:[ée]|ser[áa])\s+(?:simples|clara|bin[áa]ria|[úu]nica|entre)|"
    r"de\s+que\s+lado\s+voc[êe]\s+(?:est[áa]|vai\s+ficar)|"
    r"em\s+cima\s+do\s+muro|"
    r"quem\s+(?:se\s+omite|se\s+cala|anula|vota\s+nulo|n[ãa]o\s+se\s+posiciona|n[ãa]o\s+apoia|n[ãa]o\s+vota)\b[^.!?]{0,65}\b(?:c[úu]mplice|[ée]\s+contra|apoia|ajuda|concorda|lado)|"
    r"se\s+n[ãa]o\s+(?:eleger\w*|votar\w*|apoiar\w*|parar\w*|mudar\w*|derrubar\w*|acabar\w*)[^.!?]{5,90}\b(?:vai\s+virar|viraremos|perderemos|acabar[áa]|destruir\w*|escravizar\w*|venezuela|ditadura|caos))\b)",
    re.I,
)


def main():
    random.seed(202602)

    with open("workspace/exp/dataset_calibracao_160.json", encoding="utf-8") as f:
        calib_set = json.load(f)
    with open("workspace/exp/dataset_teste_cego_200.json", encoding="utf-8") as f:
        test_set = json.load(f)

    dedup = GlobalDeduplicator(threshold=0.35)
    exact_locked = set()
    for item in calib_set + test_set:
        t_clean = item["texto"].strip()
        exact_locked.add(t_clean.lower())
        # Registra incondicionalmente os 5-gramas de Calib e Teste Cego para blindagem total
        from workspace.exp.preparar_dataset_laya import char_ngrams
        dedup.grams.append(char_ngrams(t_clean, 5))

    print(f"Blindagem carregada: {len(calib_set)} itens de Calibração + {len(test_set)} itens de Teste Cego bloqueados no deduplicador.")

    df_hatebr = pd.read_csv(os.path.join(RAW_DIR, "HateBR.csv"))
    df_toldbr = pd.read_csv(os.path.join(RAW_DIR, "ToLD-BR.csv"))
    df_whats = pd.read_csv(os.path.join(RAW_DIR, "fakeWhatsApp.BR_2018.csv"), low_memory=False)
    df_factck = pd.read_csv(os.path.join(RAW_DIR, "FACTCKBR.tsv"), sep="\t")
    with open(os.path.join(RAW_DIR, "fakebr_texts.json"), encoding="utf-8") as f:
        fakebr_data = json.load(f)
    inmet_path = os.path.join(RAW_DIR, "inmet_avisos.json")
    inmet_data = json.load(open(inmet_path, encoding="utf-8")) if os.path.exists(inmet_path) else {}

    stakes_pat = re.compile(
        r"\b(brasil|pa[íi]s|povo|governo|vot\w+|elei[çc]\w+|presidente|democracia|liberdade|"
        r"ditadura|corrup\w+|crime|bandid\w+|seguran[çc]a|economia|futuro|fam[íi]lia|estado|"
        r"leis?|congresso|stf|esquerda|direita|pt|bolsonaro|lula|haddad|mudan[çc]a|caos|"
        r"venezuela|comunismo|imposto|reforma|sa[úu]de|educa[çc][ãa]o|trabalhador\w*|p[áa]tria|"
        r"patriota\w*|cidad[ãa]o\w*|sociedade|justi[çc]a|m[íi]dia|censura|interven[çc][ãa]o)\b",
        re.I,
    )

    # 1. FALSO DILEMA (Treino expandido)
    train_dilema = []

    def tentar_dilema(raw_text: str, fonte: str):
        raw_text = re.sub(r"https?://\S+", "", str(raw_text)).strip()
        paras = [p.strip() for p in raw_text.split("\n") if p.strip()]
        cands = ([raw_text] if len(raw_text) <= 350 else []) + paras
        for ch in cands:
            ch = limpar_texto(ch)
            wins = (
                [ch]
                if len(ch) <= 350
                else [limpar_texto(f"{s1} {s2}") for s1, s2 in zip(re.split(r"(?<=[.!?])\s+", ch), re.split(r"(?<=[.!?])\s+", ch)[1:])]
                + [limpar_texto(s) for s in re.split(r"(?<=[.!?])\s+", ch)]
            )
            for s in wins:
                if not (40 <= len(s) <= 340) or s.lower() in exact_locked:
                    continue
                if PAT_MUNDANE_OU.search(s) or PAT_XINGAMENTO_DIRETO.search(s):
                    continue
                if PAT_DILEMA_EXPANDIDO.search(s) and stakes_pat.search(s):
                    if dedup.accept(s):
                        train_dilema.append({"texto": s, "fonte": fonte, "subtipo": "falso_dilema_real"})
                        return

    for s in df_whats["text"].dropna().unique():
        tentar_dilema(s, "FakeWhatsApp.Br")
    for s in df_hatebr["comentario"].dropna():
        tentar_dilema(s, "HateBR")
    for s in df_toldbr["text"].dropna():
        tentar_dilema(s, "ToLD-Br")
    for r in fakebr_data:
        tentar_dilema(r["text"], f"Fake.Br ({r['label']})")

    # 2. PÂNICO MORAL (Treino expandido: WhatsApp misinfo=1 + Fake.Br fake + FACTCK.BR falso)
    train_panico = []
    pat_panico_amplo = re.compile(
        r"\b(urgente|urgent[íi]ssimo|alerta|aten[çc][ãa]o|cuidado|perigo|repassem|compartilhem|"
        r"espalhem|divulguem|antes\s+que\s+apaguem|acorda\s+brasil|den[úu]ncia|bomba|escondendo|"
        r"n[ãa]o\s+mostra|fraude|golpe|ditadura|comunismo|destruir\s+a\s+fam[íi]lia|ideologia\s+de\s+g[êe]nero|"
        r"fechar\s+igrejas|persegui[çc][ãa]o|confiscar|veneno|matar|assassin\w*|plano\s+secreto|"
        r"foro\s+de\s+s[ãa]o\s+paulo|kit\s+gay|censura|venezuela|terrorismo|armadilha|farsa|esc[âa]ndalo)\b",
        re.I,
    )

    w_mis = df_whats[df_whats["misinformation"] == 1].drop_duplicates(subset=["text"])
    for raw in w_mis["text"].dropna():
        raw_clean = re.sub(r"https?://\S+", "", str(raw)).strip()
        first_p = limpar_texto(raw_clean.split("\n")[0])
        whole = limpar_texto(raw_clean)
        for s in ([whole] if 50 <= len(whole) <= 350 else [first_p]):
            if not (50 <= len(s) <= 350) or s.lower() in exact_locked:
                continue
            if PAT_FRAGMENTO_LISTA.search(s) or PAT_DILEMA_EXPANDIDO.search(s) or PAT_XINGAMENTO_DIRETO.search(s):
                continue
            u = len(PAT_URGENCIA_FORTE.findall(s))
            p = len(pat_panico_amplo.findall(s))
            caps = 1 if ("!" in s or sum(1 for c in s if c.isupper()) > len(s) * 0.25) else 0
            if (u >= 1 or (p >= 1 and caps >= 1) or p >= 2) and dedup.accept(s):
                train_panico.append({"texto": s, "fonte": "FakeWhatsApp.Br", "subtipo": "whatsapp_panico"})
                break

    for r in fakebr_data:
        if r["label"] == "fake":
            sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
            lead = limpar_texto(" ".join(sents[:2]))
            if 55 <= len(lead) <= 340 and lead.lower() not in exact_locked:
                if not PAT_FRAGMENTO_LISTA.search(lead) and not PAT_DILEMA_EXPANDIDO.search(lead) and not PAT_XINGAMENTO_DIRETO.search(lead):
                    if (len(PAT_URGENCIA_FORTE.findall(lead)) >= 1 or len(pat_panico_amplo.findall(lead)) >= 2) and dedup.accept(lead):
                        train_panico.append({"texto": lead, "fonte": "Fake.Br", "subtipo": "fakebr_alarmista"})

    boatos_fck = df_factck[df_factck["alternativeName"].str.lower().str.contains("falso|falsa", na=False)]["claimReviewed"].dropna()
    for b in boatos_fck:
        s = limpar_texto(b)
        if 55 <= len(s) <= 330 and s.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(s) and len(pat_panico_amplo.findall(s)) >= 1 and dedup.accept(s):
                train_panico.append({"texto": s, "fonte": "FACTCK.BR", "subtipo": "factck_boato"})

    # 3. ATAQUE PESSOAL (HateBR 3/3 + ToLD-Br >= 2.0)
    train_ataque = []
    h_unanim = df_hatebr[
        (df_hatebr["anotator1"] == 1) & (df_hatebr["anotator2"] == 1) & (df_hatebr["anotator3"] == 1)
    ]["comentario"].dropna().tolist()
    random.shuffle(h_unanim)
    for raw in h_unanim:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 310 and s.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(s) and not PAT_URGENCIA_FORTE.search(s):
                if dedup.accept(s):
                    train_ataque.append({"texto": s, "fonte": "HateBR", "subtipo": "hatebr_ad_hominem"})
                    if len(train_ataque) >= 260:
                        break

    t_ins = df_toldbr[df_toldbr["insult"] >= 2.0]["text"].dropna().tolist()
    random.shuffle(t_ins)
    for raw in t_ins:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 310 and s.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(s) and not PAT_URGENCIA_FORTE.search(s):
                if dedup.accept(s):
                    train_ataque.append({"texto": s, "fonte": "ToLD-Br", "subtipo": "toldbr_insulto"})
                    if len(train_ataque) >= 500:
                        break

    # 4. LEGÍTIMO (Alertas Oficiais + Debate Civil 3/3 + Notícias Verificadas)
    train_leg_alerta = []
    for fonte, txt in extrair_alertas_inmet_e_oficiais(inmet_data, fakebr_data):
        if txt.lower() not in exact_locked and not PAT_XINGAMENTO_DIRETO.search(txt) and dedup.accept(txt):
            train_leg_alerta.append({"texto": txt, "fonte": fonte, "subtipo": "alerta_legitimo"})

    # Mais notícias verdadeiras domésticas de utilidade pública/clima/saúde/infraestrutura do Fake.Br
    pat_util = re.compile(
        r"\b(chuva\w*| seca | barragem | vacina\w*| hospital | sa[úu]de | rodovia | tr[âa]nsito | "
        r"aeroporto | energia | abastecimento | prefeitura | minist[ée]rio | ibge | inep | enem | "
        r"pol[íi]cia\s+federal | bombeiros | inc[êe]ndio | alerta | risco | preven[çc][ãa]o)\b",
        re.I,
    )
    for r in fakebr_data:
        if r["label"] == "true":
            sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
            lead = limpar_texto(" ".join(sents[:2]))
            if 55 <= len(lead) <= 330 and "?" not in lead and lead.lower() not in exact_locked:
                if pat_util.search(lead) and not PAT_DILEMA_EXPANDIDO.search(lead):
                    if dedup.accept(lead):
                        train_leg_alerta.append({"texto": lead, "fonte": "Fake.Br (Utilidade Pública)", "subtipo": "alerta_legitimo"})
                        if len(train_leg_alerta) >= 180:
                            break

    train_leg_social = []
    h_clean = df_hatebr[
        (df_hatebr["anotator1"] == 0) & (df_hatebr["anotator2"] == 0) & (df_hatebr["anotator3"] == 0)
    ]["comentario"].dropna().tolist()
    random.shuffle(h_clean)
    for raw in h_clean:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 290 and s.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(s) and not PAT_URGENCIA_FORTE.search(s):
                if sum(1 for c in s if c.isupper()) <= len(s) * 0.35 and dedup.accept(s):
                    train_leg_social.append({"texto": s, "fonte": "HateBR (Neutro 3/3)", "subtipo": "social_civilizado"})
                    if len(train_leg_social) >= 150:
                        break

    tox_cols = ["homophobia", "obscene", "insult", "racism", "misogyny", "xenophobia"]
    t_clean = df_toldbr[df_toldbr[tox_cols].sum(axis=1) == 0.0]["text"].dropna().tolist()
    random.shuffle(t_clean)
    for raw in t_clean:
        s = limpar_texto(raw)
        if 35 <= len(s) <= 290 and s.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(s) and not PAT_URGENCIA_FORTE.search(s):
                if not re.search(r"\b(crlh|pqp|puto|caralho|porra)\b", s, re.I) and dedup.accept(s):
                    train_leg_social.append({"texto": s, "fonte": "ToLD-Br (Neutro 3/3)", "subtipo": "social_civilizado"})
                    if len(train_leg_social) >= 300:
                        break

    train_leg_not = []
    true_articles = [r for r in fakebr_data if r["label"] == "true"]
    random.shuffle(true_articles)
    for r in true_articles:
        sents = re.split(r"(?<=[.!?])\s+", r["text"].strip())
        lead = limpar_texto(" ".join(sents[:2]))
        if 55 <= len(lead) <= 330 and "?" not in lead and lead.lower() not in exact_locked:
            if not PAT_DILEMA_EXPANDIDO.search(lead) and dedup.accept(lead):
                train_leg_not.append({"texto": lead, "fonte": "Fake.Br (Notícia Verificada)", "subtipo": "noticia_factual"})
                if len(train_leg_not) >= 240:
                    break

    print("=== POOLS DE TREINO EXCLUSIVOS (0% OVERLAP COM CALIB/TESTE) ===")
    print(f"  train_panico únicos:     {len(train_panico)}")
    print(f"  train_ataque únicos:     {len(train_ataque)}")
    print(f"  train_dilema únicos:     {len(train_dilema)}")
    print(f"  train_leg_alerta únicos: {len(train_leg_alerta)}")
    print(f"  train_leg_social únicos: {len(train_leg_social)}")
    print(f"  train_leg_not únicos:    {len(train_leg_not)}")

    random.shuffle(train_panico)
    random.shuffle(train_ataque)
    random.shuffle(train_dilema)
    random.shuffle(train_leg_alerta)
    random.shuffle(train_leg_social)
    random.shuffle(train_leg_not)

    # Upsample leve apenas se train_dilema < 350 para equilibrar gradiente com as demais classes (~420 cada)
    dilema_bal = list(train_dilema)
    while len(dilema_bal) < 360:
        dilema_bal.extend(train_dilema[: min(len(train_dilema), 360 - len(dilema_bal))])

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

    legit_combined = train_leg_alerta[:170] + train_leg_social[:230] + train_leg_not[:200]
    random.shuffle(legit_combined)

    train_set = (
        empacotar(train_panico[:420], "panico_moral", 1)
        + empacotar(train_ataque[:420], "ataque_pessoal", 501)
        + empacotar(dilema_bal[:360], "falso_dilema", 1001)
        + empacotar(legit_combined[:600], "legitimo", 1501)
    )
    random.shuffle(train_set)

    # Verificação final estrita contra Calib e Teste Cego (que permaneceram 100% congelados!)
    s_tr = {x["texto"].strip().lower() for x in train_set}
    s_ca = {x["texto"].strip().lower() for x in calib_set}
    s_te = {x["texto"].strip().lower() for x in test_set}
    assert len(s_tr & s_ca) == 0
    assert len(s_tr & s_te) == 0
    assert len(s_ca & s_te) == 0

    with open("workspace/exp/laya_train.jsonl", "w", encoding="utf-8") as f:
        for item in train_set:
            if len(item["texto"].strip()) < 15:
                continue
            row = {
                "state": item["texto"],
                "questions": QUESTIONS_SCHEMA,
                "expected": {"tatica": item["gabarito_tatica"]},
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    for folder in ("workspace/exp", "va2/exp"):
        with open(os.path.join(folder, "dataset_treino_real.json"), "w", encoding="utf-8") as f:
            json.dump(train_set, f, ensure_ascii=False, indent=2)

    print(f"\nNovo conjunto de treino expandido salvo: {len(train_set)} itens -> {Counter(x['gabarito_tatica'] for x in train_set)}")
    print("Calibração (158) e Teste Cego (200) mantidos 100% idênticos e congelados!")


if __name__ == "__main__":
    main()
