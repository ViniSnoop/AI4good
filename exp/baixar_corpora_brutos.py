#!/usr/bin/env python3
"""
Download único e cache local dos corpora acadêmicos abertos em PT-BR
para treinamento supervisionado (RLCD), calibração e avaliação cega do FiltroSoberano:
1. HateBR (Vargas et al., LREC 2022) - 7.000 comentários políticos reais
2. ToLD-Br (Leite et al., AACL 2020) - 21.000 tweets brasileiros anotados
3. FakeWhatsApp.Br (Cabral et al., ICEIS 2021) - mensagens reais de grupos públicos de WhatsApp
4. FACTCK.BR (Filho et al., 2019) - checagens Aos Fatos / Agência Lupa
5. Fake.Br Corpus (Monteiro et al., PROPOR 2018) - 7.200 textos reais e falsos alinhados
6. Avisos Meteorológicos Oficiais Ativos do INMET (API pública)
"""

import io
import json
import os
import urllib.request
import zipfile

RAW_DIR = "workspace/exp/raw_corpora"


def download_file(url: str, dest: str, timeout: int = 60) -> bool:
    if os.path.exists(dest) and os.path.getsize(dest) > 1024:
        print(f"[OK - cache] {dest} ({os.path.getsize(dest) / 1024:.1f} KB)")
        return True
    print(f"[Baixando] {url} -> {dest} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    with open(dest, "wb") as f:
        f.write(data)
    print(f"  Salvo: {len(data) / 1024:.1f} KB")
    return True


def main():
    os.makedirs(RAW_DIR, exist_ok=True)

    sources = [
        (
            "https://raw.githubusercontent.com/franciellevargas/HateBR/main/dataset/HateBR.csv",
            os.path.join(RAW_DIR, "HateBR.csv"),
        ),
        (
            "https://raw.githubusercontent.com/joaoaleite/ToLD-Br/main/ToLD-BR.csv",
            os.path.join(RAW_DIR, "ToLD-BR.csv"),
        ),
        (
            "https://raw.githubusercontent.com/cabrau/FakeWhatsApp.Br/master/data/2018/fakeWhatsApp.BR_2018.csv",
            os.path.join(RAW_DIR, "fakeWhatsApp.BR_2018.csv"),
        ),
        (
            "https://raw.githubusercontent.com/jghm-f/FACTCK.BR/master/FACTCKBR.tsv",
            os.path.join(RAW_DIR, "FACTCKBR.tsv"),
        ),
    ]

    for url, dest in sources:
        try:
            download_file(url, dest, timeout=90)
        except Exception as e:
            print(f"  [AVISO] Falha em {url}: {e}")

    # Fake.Br Corpus (textos integrais com acentuação preservada em size_normalized_texts)
    fakebr_json = os.path.join(RAW_DIR, "fakebr_texts.json")
    if not os.path.exists(fakebr_json):
        zip_url = "https://codeload.github.com/roneysco/Fake.br-Corpus/zip/refs/heads/master"
        print(f"[Baixando] Fake.Br Corpus zip ({zip_url}) ...")
        try:
            req = urllib.request.Request(zip_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                zbytes = resp.read()
            records = []
            with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
                for name in zf.namelist():
                    if "/size_normalized_texts/fake/" in name and name.endswith(".txt"):
                        txt = zf.read(name).decode("utf-8", errors="replace").strip()
                        if txt:
                            records.append({"label": "fake", "file": os.path.basename(name), "text": txt})
                    elif "/size_normalized_texts/true/" in name and name.endswith(".txt"):
                        txt = zf.read(name).decode("utf-8", errors="replace").strip()
                        if txt:
                            records.append({"label": "true", "file": os.path.basename(name), "text": txt})
            with open(fakebr_json, "w", encoding="utf-8") as f:
                json.dump(records, f, ensure_ascii=False)
            print(f"  Salvo Fake.Br: {len(records)} textos em {fakebr_json}")
        except Exception as e:
            print(f"  [AVISO] Falha ao baixar Fake.Br zip: {e}")

    # Avisos oficiais ativos do INMET (opcional)
    inmet_dest = os.path.join(RAW_DIR, "inmet_avisos.json")
    if not os.path.exists(inmet_dest):
        try:
            download_file("https://apiprevmet3.inmet.gov.br/avisos/ativos", inmet_dest, timeout=20)
        except Exception as e:
            print(f"  [AVISO] API INMET indisponível no momento ({e})")

    print("\nConcluído! Arquivos disponíveis em:", RAW_DIR)
    for fn in sorted(os.listdir(RAW_DIR)):
        p = os.path.join(RAW_DIR, fn)
        print(f" - {fn}: {os.path.getsize(p) / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    main()
