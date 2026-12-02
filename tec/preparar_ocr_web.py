#!/usr/bin/env python3
"""
Prepara os artefatos locais de OCR (Opção B Híbrida: PP-OCRv6 det_tiny + PP-OCRv6 rec_small)
para execução 100% no navegador via onnxruntime-web em `extension/model/`.

Gera:
  - extension/model/ocr_det_tiny.onnx      (~1.74 MB, PP-OCRv6_det_tiny)
  - extension/model/ocr_rec_small.onnx     (~20.25 MB, PP-OCRv6_rec_small)
  - extension/model/ocr_dict.json          (dicionário CTC exato extraído dos metadados ONNX)
"""

import json
import os
import shutil
import onnxruntime as ort
import rapidocr

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT_MODEL_DIR = os.path.join(WORKSPACE, "extension", "model")
os.makedirs(EXT_MODEL_DIR, exist_ok=True)

DET_SRC = os.path.join(WORKSPACE, "models", "ocr_bench", "PP-OCRv6_det_tiny.onnx")
REC_SRC = os.path.join(os.path.dirname(rapidocr.__file__), "models", "PP-OCRv6_rec_small.onnx")

DET_DST = os.path.join(EXT_MODEL_DIR, "ocr_det_tiny.onnx")
REC_DST = os.path.join(EXT_MODEL_DIR, "ocr_rec_small.onnx")
DICT_DST = os.path.join(EXT_MODEL_DIR, "ocr_dict.json")


def main():
    if not os.path.exists(DET_SRC):
        raise FileNotFoundError(
            f"Detector não encontrado em {DET_SRC}. Execute antes: .venv/bin/python exp/baixar_modelos_ocr_bench.py"
        )
    if not os.path.exists(REC_SRC):
        raise FileNotFoundError(f"Reconhecedor não encontrado em {REC_SRC}.")

    shutil.copy2(DET_SRC, DET_DST)
    shutil.copy2(REC_SRC, REC_DST)

    sess = ort.InferenceSession(REC_DST, providers=["CPUExecutionProvider"])
    meta = sess.get_modelmeta().custom_metadata_map
    raw_chars = meta.get("character", "")
    if not raw_chars:
        raise RuntimeError("Metadado 'character' ausente no modelo ONNX de reconhecimento.")

    # Formato exato do RapidOCR CTCLabelDecode:
    # índice 0 = "blank", índices 1..N = linhas do metadado, último índice = " " (use_space_char=True)
    char_lines = raw_chars.splitlines()
    vocab = ["blank"] + char_lines + [" "]

    out_dim = sess.get_outputs()[0].shape[-1]
    assert len(vocab) == out_dim, f"Divergência de vocabulário: {len(vocab)} vs saída ONNX {out_dim}"

    with open(DICT_DST, "w", encoding="utf-8") as f:
        json.dump(vocab, f, ensure_ascii=False, separators=(",", ":"))

    print("Artefatos OCR preparados com sucesso em extension/model/:")
    for p in (DET_DST, REC_DST, DICT_DST):
        sz = os.path.getsize(p)
        print(f"  {os.path.basename(p):24s} -> {sz / (1024 * 1024):6.2f} MB ({sz:,} bytes)")
    print(f"  Vocabulário CTC validado: {len(vocab)} classes (== dimensão de saída ONNX {out_dim})")


if __name__ == "__main__":
    main()
