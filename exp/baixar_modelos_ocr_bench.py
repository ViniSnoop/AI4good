#!/usr/bin/env python3
"""Baixa localmente os pares de modelos ONNX do RapidOCR para benchmark offline PT-BR."""

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from rapidocr import RapidOCR, LangDet, LangRec, ModelType, OCRVersion

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_ROOT = os.path.join(WORKSPACE, "models", "ocr_bench")
os.makedirs(MODEL_ROOT, exist_ok=True)

img = Image.new("RGB", (600, 120), (255, 255, 255))
draw = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28)
except Exception:
    font = ImageFont.load_default()
draw.text((20, 40), "Ação urgente: atenção, coração!", fill=(0, 0, 0), font=font)
dummy = np.array(img)

CONFIGS = [
    (
        "PP-OCRv4_Mobile_Latin",
        {
            "Global.model_root_dir": MODEL_ROOT,
            "Global.use_cls": False,
            "Global.log_level": "warning",
            "Det.ocr_version": OCRVersion.PPOCRV4,
            "Det.lang_type": LangDet.EN,
            "Det.model_type": ModelType.MOBILE,
            "Rec.ocr_version": OCRVersion.PPOCRV4,
            "Rec.lang_type": LangRec.LATIN,
            "Rec.model_type": ModelType.MOBILE,
        },
    ),
    (
        "PP-OCRv5_Mobile_Latin",
        {
            "Global.model_root_dir": MODEL_ROOT,
            "Global.use_cls": False,
            "Global.log_level": "warning",
            "Det.ocr_version": OCRVersion.PPOCRV5,
            "Det.lang_type": LangDet.CH,
            "Det.model_type": ModelType.MOBILE,
            "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Rec.lang_type": LangRec.LATIN,
            "Rec.model_type": ModelType.MOBILE,
        },
    ),
    (
        "PP-OCRv6_Tiny_PT",
        {
            "Global.model_root_dir": MODEL_ROOT,
            "Global.use_cls": False,
            "Global.log_level": "warning",
            "Det.ocr_version": OCRVersion.PPOCRV6,
            "Det.lang_type": "pt",
            "Det.model_type": ModelType.TINY,
            "Rec.ocr_version": OCRVersion.PPOCRV6,
            "Rec.lang_type": "pt",
            "Rec.model_type": ModelType.TINY,
        },
    ),
]

for name, params in CONFIGS:
    print(f"Inicializando/baixando {name}...")
    try:
        engine = RapidOCR(params=params)
        engine(dummy)
        print(f"  OK: {name}")
    except Exception as e:
        print(f"  ERRO em {name}: {e}")

print("\nArquivos ONNX em", MODEL_ROOT)
for root, _, files in os.walk(MODEL_ROOT):
    for f in sorted(files):
        if f.endswith(".onnx"):
            fp = os.path.join(root, f)
            size_mb = os.path.getsize(fp) / (1024 * 1024)
            print(f"  {os.path.relpath(fp, MODEL_ROOT):55s} {size_mb:6.2f} MB")
