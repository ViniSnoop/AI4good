#!/usr/bin/env python3
"""
Gera os artefatos enxutos e exatos para a Extensão Web 100% no Navegador (`workspace/extension/model/`):
  1. `laya_web_config.json`: contém `head_ids` e `markers` pré-computados exatamente pelo Python,
     parâmetros calibrados (`T*`, `class_bias`, `thresh_manip`, `thresh_top`) e catálogo pedagógico.
  2. `bpe_vocab.json`: vocabulário e ranks de merge compactados (sem indentação gigante) para carga em ~60 ms no JS.
  3. Copia/move `model_web_fp16.onnx` (616 MB, arquivo único sem sidecar `.data`, F1=0.808 exato) para `workspace/extension/model/`.
"""

import json
import os
import shutil
from transformers import AutoTokenizer
from laya.common import build_head
import laya.onnx_agent as oa

from workspace.tec.filtro_soberano_inferencia import CATALOGO_PEDAGOGICO, CLASSES, QUESTIONS_SCHEMA


def main():
    ext_model_dir = "workspace/extension/model"
    os.makedirs(ext_model_dir, exist_ok=True)

    tok_dir = "workspace/models/onnx/laya_ptbr_finetuned/tokenizer"
    tok = AutoTokenizer.from_pretrained(tok_dir)

    q_internal = oa.ONNXAgent._to_internal(QUESTIONS_SCHEMA["tatica"])
    head_max_len = 128
    max_len = 192
    head_ids, markers, stats = build_head(tok, q_internal, head_max_len)

    with open("workspace/models/laya_ptbr_finetuned/calibracao_seletiva.json", encoding="utf-8") as f:
        calib = json.load(f)

    web_cfg = {
        "classes": CLASSES,
        "max_len": max_len,
        "head_max_len": head_max_len,
        "head_ids": head_ids,
        "markers": markers,
        "sep_token_id": int(tok.sep_token_id),
        "pad_token_id": int(tok.pad_token_id),
        "mask_token": str(tok.mask_token),
        "qtype_choice": 0,
        "temperature_choice_4": float(calib["temperature_choice_4"]),
        "class_bias": [float(x) for x in calib["class_bias"]],
        "thresh_manip": float(calib["thresh_manip"]),
        "thresh_top": float(calib["thresh_top"]),
        "catalogo_pedagogico": CATALOGO_PEDAGOGICO,
        "head_stats": stats,
    }

    cfg_path = os.path.join(ext_model_dir, "laya_web_config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(web_cfg, f, ensure_ascii=False, indent=2)
    print(f"Salvo {cfg_path}: len(head_ids)={len(head_ids)}, markers={markers}")

    # Compactar tokenizer.json (remove 28 MB de quebras de linha/indentação mantendo 100% do BPE)
    with open(os.path.join(tok_dir, "tokenizer.json"), encoding="utf-8") as f:
        tj = json.load(f)

    compact_bpe = {
        "vocab": tj["model"]["vocab"],
        "merges": [" ".join(pair) if isinstance(pair, list) else pair for pair in tj["model"]["merges"]],
        "unk_id": int(tj["model"]["vocab"].get("<unk>", 3)),
    }
    bpe_path = os.path.join(ext_model_dir, "bpe_vocab.json")
    with open(bpe_path, "w", encoding="utf-8") as f:
        json.dump(compact_bpe, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Salvo {bpe_path}: {os.path.getsize(bpe_path)/(1024*1024):.2f} MB")

    # Mover model_web_fp16.onnx para workspace/extension/model/model_web_fp16.onnx
    src_onnx = "workspace/models/onnx/laya_ptbr_finetuned/model_web_fp16.onnx"
    dst_onnx = os.path.join(ext_model_dir, "model_web_fp16.onnx")
    if os.path.exists(src_onnx) and not os.path.exists(dst_onnx):
        shutil.move(src_onnx, dst_onnx)
        print(f"Movido {dst_onnx} ({os.path.getsize(dst_onnx)/(1024*1024):.1f} MB)")
    elif os.path.exists(dst_onnx):
        print(f"Modelo web já presente em {dst_onnx} ({os.path.getsize(dst_onnx)/(1024*1024):.1f} MB)")


if __name__ == "__main__":
    main()
