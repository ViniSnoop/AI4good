#!/usr/bin/env python3
"""
Benchmark local de viabilidade de OCR ONNX (PT-BR) integrado ao FiltroSoberano.

Gera um conjunto controlado de 100 imagens realistas de redes sociais brasileiras:
  - 80 imagens com texto real do conjunto de teste cego congelado (20 por classe)
    em 6 estilos visuais: WhatsApp, Instagram card, Twitter modo escuro, Meme clássico,
    Portal de notícias e Print comprimido (JPEG Q=28 + ruído + leve rotação).
  - 20 imagens SEM texto (controle negativo para medir Fast Reject e alucinação de OCR).

Avalia latência (det, rec, total, fast-reject), qualidade de leitura (CER, acentos PT-BR)
e impacto end-to-end no Macro-F1 / FPs do classificador FiltroSoberano ONNX.
"""

import io
import json
import math
import os
import random
import re
import sys
import time
import unicodedata
from collections import defaultdict
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from rapidocr import RapidOCR, LangDet, LangRec, ModelType, OCRVersion

WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(WORKSPACE, "tec"))

from filtro_soberano_inferencia import FiltroSoberano, CLASSES  # noqa: E402

DATASET_PATH = os.path.join(WORKSPACE, "exp", "dataset_teste_cego_200.json")
MODEL_ROOT = os.path.join(WORKSPACE, "models", "ocr_bench")
OUT_JSON = os.path.join(WORKSPACE, "exp", "resultados_benchmark_ocr.json")

FONT_PATHS = {
    "sans": [
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ],
    "sans_bold": [
        "/usr/share/fonts/truetype/roboto/unhinted/RobotoTTF/Roboto-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ],
    "serif_bold": [
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}


def load_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_PATHS.get(style, FONT_PATHS["sans"]):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: int) -> List[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        cand = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), cand, font=font)
        if bbox[2] - bbox[0] <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def render_whatsapp(text: str, rng: random.Random) -> Image.Image:
    w = 720
    font = load_font("sans", 24)
    meta_font = load_font("sans", 16)
    tmp = ImageDraw.Draw(Image.new("RGB", (w, 200)))
    lines = wrap_text(tmp, text, font, w - 130)
    line_h = 33
    bubble_h = 56 + len(lines) * line_h + 26
    h = max(240, bubble_h + 70)

    img = Image.new("RGB", (w, h), (236, 229, 221))
    # Textura leve de fundo estilo WhatsApp
    arr = np.array(img, dtype=np.int16)
    noise = np.random.default_rng(rng.randint(0, 10**6)).integers(-5, 6, size=arr.shape)
    img = Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(img)

    bubble_color = (220, 248, 198) if rng.random() < 0.5 else (255, 255, 255)
    draw.rounded_rectangle([32, 32, w - 32, 32 + bubble_h], radius=16, fill=bubble_color, outline=(205, 205, 200))
    draw.text((54, 46), "Encaminhada com frequência", fill=(115, 115, 115), font=meta_font)

    y = 76
    for ln in lines:
        draw.text((54, y), ln, fill=(24, 24, 27), font=font)
        y += line_h
    draw.text((w - 110, 32 + bubble_h - 26), "19:42 ✓✓", fill=(120, 130, 120), font=meta_font)
    return img


def render_instagram_card(text: str, rng: random.Random) -> Image.Image:
    w, h = 760, 760
    palettes = [
        ((30, 58, 138), (124, 58, 237)),
        ((153, 27, 27), (217, 119, 6)),
        ((17, 24, 39), (55, 65, 81)),
        ((6, 78, 59), (14, 116, 144)),
    ]
    c1, c2 = rng.choice(palettes)
    ys = np.linspace(0, 1, h)[:, None]
    xs = np.linspace(0, 1, w)[None, :]
    t = 0.65 * ys + 0.35 * xs
    bg = np.zeros((h, w, 3), dtype=np.uint8)
    for ch in range(3):
        bg[:, :, ch] = np.clip(c1[ch] * (1 - t) + c2[ch] * t, 0, 255).astype(np.uint8)
    img = Image.fromarray(bg)
    draw = ImageDraw.Draw(img)

    font_size = 32 if len(text) < 160 else 26
    font = load_font("sans_bold", font_size)
    lines = wrap_text(draw, text, font, w - 120)
    line_h = int(font_size * 1.38)
    total_h = len(lines) * line_h
    y = max(60, (h - total_h) // 2)

    for ln in lines:
        bbox = draw.textbbox((0, 0), ln, font=font)
        tw = bbox[2] - bbox[0]
        x = (w - tw) // 2
        draw.text((x + 2, y + 2), ln, fill=(0, 0, 0), font=font)
        draw.text((x, y), ln, fill=(255, 255, 255), font=font)
        y += line_h
    return img


def render_twitter_dark(text: str, rng: random.Random) -> Image.Image:
    w = 760
    font = load_font("sans", 25)
    head_font = load_font("sans_bold", 20)
    sub_font = load_font("sans", 18)
    tmp = ImageDraw.Draw(Image.new("RGB", (w, 200)))
    lines = wrap_text(tmp, text, font, w - 96)
    line_h = 35
    h = max(260, 115 + len(lines) * line_h + 50)

    img = Image.new("RGB", (w, h), (21, 32, 43))
    draw = ImageDraw.Draw(img)
    draw.ellipse([36, 28, 86, 78], fill=(56, 189, 248))
    draw.text((100, 30), "Perfil Rede BR", fill=(247, 249, 249), font=head_font)
    draw.text((100, 56), "@debates_br · 2h", fill=(139, 152, 165), font=sub_font)

    y = 104
    for ln in lines:
        draw.text((40, y), ln, fill=(231, 233, 234), font=font)
        y += line_h
    draw.line([36, h - 38, w - 36, h - 38], fill=(56, 68, 77), width=1)
    return img


def render_meme_classico(text: str, rng: random.Random) -> Image.Image:
    w, h = 760, 580
    np_rng = np.random.default_rng(rng.randint(0, 10**6))
    # Fundo complexo colorido simulando foto/cena de meme
    base = np_rng.integers(50, 190, size=(36, 48, 3), dtype=np.uint8)
    img = Image.fromarray(base).resize((w, h), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(img)
    for _ in range(12):
        x0, y0 = rng.randint(0, w - 80), rng.randint(0, h - 80)
        x1, y1 = x0 + rng.randint(60, 260), y0 + rng.randint(60, 220)
        col = (rng.randint(40, 220), rng.randint(40, 220), rng.randint(40, 220))
        draw.ellipse([x0, y0, x1, y1], fill=col)
    img = img.filter(ImageFilter.GaussianBlur(radius=6))
    draw = ImageDraw.Draw(img)

    font_size = 28 if len(text) < 160 else 23
    font = load_font("sans_bold", font_size)
    lines = wrap_text(draw, text.upper(), font, w - 64)
    line_h = int(font_size * 1.32)
    y = max(24, (h - len(lines) * line_h) // 2)
    for ln in lines:
        bbox = draw.textbbox((0, 0), ln, font=font, stroke_width=3)
        tw = bbox[2] - bbox[0]
        x = max(20, (w - tw) // 2)
        draw.text((x, y), ln, fill=(255, 255, 255), font=font, stroke_width=3, stroke_fill=(0, 0, 0))
        y += line_h
    return img


def render_portal_noticia(text: str, rng: random.Random) -> Image.Image:
    w = 780
    font = load_font("serif_bold", 26)
    banner_font = load_font("sans_bold", 20)
    tmp = ImageDraw.Draw(Image.new("RGB", (w, 200)))
    lines = wrap_text(tmp, text, font, w - 88)
    line_h = 36
    h = max(280, 105 + len(lines) * line_h + 48)

    img = Image.new("RGB", (w, h), (250, 250, 250))
    draw = ImageDraw.Draw(img)
    banner_col = rng.choice([(185, 28, 28), (29, 78, 216), (15, 118, 110)])
    draw.rectangle([0, 0, w, 58], fill=banner_col)
    draw.text((32, 18), "PORTAL BRASIL · DESTAQUE", fill=(255, 255, 255), font=banner_font)

    y = 86
    for ln in lines:
        draw.text((40, y), ln, fill=(24, 24, 27), font=font)
        y += line_h
    return img


def render_print_comprimido(text: str, rng: random.Random) -> Image.Image:
    # Baseado em WhatsApp ou card, mas com compressão JPEG forte + ruído + rotação leve
    img = render_whatsapp(text, rng) if rng.random() < 0.6 else render_instagram_card(text, rng)
    angle = rng.uniform(-1.6, 1.6)
    img = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=(230, 230, 230))
    arr = np.array(img, dtype=np.int16)
    noise = np.random.default_rng(rng.randint(0, 10**6)).normal(0, 6.0, size=arr.shape)
    img = Image.fromarray(np.clip(arr + noise, 0, 255).astype(np.uint8))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=28)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def render_no_text_image(idx: int, rng: random.Random) -> Image.Image:
    sizes = [(640, 480), (760, 560), (720, 720), (800, 500)]
    w, h = sizes[idx % len(sizes)]
    np_rng = np.random.default_rng(1000 + idx)

    if idx % 3 == 0:
        # Paisagem sintética suave (céu + montanhas + sol)
        ys = np.linspace(0, 1, h)[:, None]
        bg = np.zeros((h, w, 3), dtype=np.uint8)
        bg[:, :, 0] = np.clip(70 + 130 * ys, 0, 255)
        bg[:, :, 1] = np.clip(130 + 70 * ys, 0, 255)
        bg[:, :, 2] = np.clip(220 - 80 * ys, 0, 255)
        img = Image.fromarray(bg)
        draw = ImageDraw.Draw(img)
        draw.ellipse([w - 160, 40, w - 60, 140], fill=(253, 224, 71))
        draw.polygon([(0, h), (w // 3, h // 2), (2 * w // 3, h)], fill=(34, 84, 61))
        draw.polygon([(w // 3, h), (3 * w // 4, int(h * 0.42)), (w, h)], fill=(22, 101, 52))
        return img.filter(ImageFilter.GaussianBlur(radius=1.2))
    elif idx % 3 == 1:
        # Foto texturizada abstrata / comida / objeto com curvas
        base = np_rng.integers(30, 230, size=(24, 24, 3), dtype=np.uint8)
        img = Image.fromarray(base).resize((w, h), Image.Resampling.BICUBIC)
        draw = ImageDraw.Draw(img)
        for _ in range(18):
            x0, y0 = rng.randint(0, w - 50), rng.randint(0, h - 50)
            r = rng.randint(25, 130)
            col = (rng.randint(20, 240), rng.randint(20, 240), rng.randint(20, 240))
            draw.ellipse([x0, y0, x0 + r, y0 + r], fill=col)
        return img.filter(ImageFilter.GaussianBlur(radius=2.0))
    else:
        # Textura natural / arquitetura sem texto (linhas/blocos)
        img = Image.new("RGB", (w, h), (rng.randint(150, 220), rng.randint(150, 220), rng.randint(150, 220)))
        draw = ImageDraw.Draw(img)
        for _ in range(20):
            x0, y0 = rng.randint(0, w - 40), rng.randint(0, h - 40)
            x1, y1 = min(w, x0 + rng.randint(40, 220)), min(h, y0 + rng.randint(40, 220))
            col = (rng.randint(40, 200), rng.randint(40, 200), rng.randint(40, 200))
            draw.rectangle([x0, y0, x1, y1], fill=col)
        return img


def normalize_text(s: str, strip_accents: bool = False) -> str:
    s = re.sub(r"\s+", " ", (s or "")).strip().lower()
    if strip_accents:
        s = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")
    return s


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            cur.append(min(cur[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = cur
    return prev[-1]


def compute_cer(ref: str, hyp: str, strip_accents: bool = False) -> float:
    r = normalize_text(ref, strip_accents=strip_accents)
    h = normalize_text(hyp, strip_accents=strip_accents)
    if not r:
        return 0.0
    return min(1.0, levenshtein_distance(r, h) / len(r))


def accent_preservation(ref: str, hyp: str) -> Tuple[int, int]:
    acc_chars = set("áàâãéêíóôõúüç")
    r = normalize_text(ref, strip_accents=False)
    h = normalize_text(hyp, strip_accents=False)
    ref_counts = defaultdict(int)
    hyp_counts = defaultdict(int)
    for ch in r:
        if ch in acc_chars:
            ref_counts[ch] += 1
    for ch in h:
        if ch in acc_chars:
            hyp_counts[ch] += 1
    total = sum(ref_counts.values())
    matched = sum(min(ref_counts[ch], hyp_counts[ch]) for ch in ref_counts)
    return matched, total


def compute_metrics_4class(y_true: List[str], y_pred: List[str]) -> Dict[str, float]:
    f1s = []
    for c in CLASSES:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == c and p == c)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != c and p == c)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == c and p != c)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1s.append(2 * prec * rec / (prec + rec) if (prec + rec) else 0.0)
    acc = sum(1 for t, p in zip(y_true, y_pred) if t == p) / len(y_true)
    legit_total = sum(1 for t in y_true if t == "legitimo")
    fp_legit = sum(1 for t, p in zip(y_true, y_pred) if t == "legitimo" and p != "legitimo")
    return {
        "macro_f1": round(sum(f1s) / len(f1s), 4),
        "accuracy": round(acc, 4),
        "fp_rate": round(fp_legit / legit_total if legit_total else 0.0, 4),
    }


def filter_ocr_ui_chrome(lines: List[str], style: str) -> str:
    """Remove pequenos elementos de interface dos prints simulados apenas para medir CER fiel do corpo."""
    cleaned = []
    for ln in lines:
        low = ln.strip().lower()
        if not low:
            continue
        if style in ("whatsapp_print", "print_comprimido"):
            if "encaminhada com frequ" in low or re.fullmatch(r"\d{1,2}:\d{2}(\s*[✓v]+)?", low):
                continue
        elif style == "twitter_dark":
            if low.startswith("perfil rede br") or low.startswith("@debates_br"):
                continue
        elif style == "portal_noticia":
            if "portal brasil" in low and "destaque" in low:
                continue
        cleaned.append(ln.strip())
    return " ".join(cleaned)


def get_model_pair_size_mb(engine: RapidOCR) -> float:
    total = 0
    for attr in ("text_det", "text_rec"):
        comp = getattr(engine, attr, None)
        sess = getattr(comp, "session", None)
        path = getattr(sess, "model_path", None)
        if path and os.path.exists(path):
            total += os.path.getsize(path)
    return round(total / (1024 * 1024), 2)


def build_benchmark_images() -> Tuple[List[dict], List[dict]]:
    with open(DATASET_PATH, encoding="utf-8") as f:
        data = json.load(f)

    rng = random.Random(42)
    by_class = defaultdict(list)
    for row in data:
        by_class[row["gabarito_tatica"]].append(row)

    selected = []
    for c in CLASSES:
        pool = by_class[c]
        # Evita textos gigantescos que não caberiam em um único card de meme (>280 chars)
        fit = [r for r in pool if 25 <= len(r["texto"]) <= 280]
        if len(fit) < 20:
            fit = pool
        selected.extend(fit[:20])

    rng.shuffle(selected)

    styles = [
        ("whatsapp_print", render_whatsapp),
        ("instagram_card", render_instagram_card),
        ("twitter_dark", render_twitter_dark),
        ("meme_classico", render_meme_classico),
        ("portal_noticia", render_portal_noticia),
        ("print_comprimido", render_print_comprimido),
    ]

    text_samples = []
    for i, row in enumerate(selected):
        style_name, fn = styles[i % len(styles)]
        img = fn(row["texto"], rng)
        text_samples.append({
            "id": row["id"],
            "texto": row["texto"],
            "gabarito": row["gabarito_tatica"],
            "style": style_name,
            "image": np.array(img),
            "shape": img.size,
        })

    no_text_samples = []
    for i in range(20):
        img = render_no_text_image(i, rng)
        no_text_samples.append({
            "id": f"notext_{i:02d}",
            "image": np.array(img),
            "shape": img.size,
        })

    return text_samples, no_text_samples


def main():
    print("Gerando 100 imagens realistas PT-BR (80 com texto + 20 controle sem texto)...")
    text_samples, no_text_samples = build_benchmark_images()
    print(f"  -> {len(text_samples)} imagens com texto, {len(no_text_samples)} imagens sem texto prontas.")

    print("\nCarregando classificador FiltroSoberano ONNX para avaliação baseline + end-to-end...")
    motor = FiltroSoberano()
    y_true = [s["gabarito"] for s in text_samples]
    base_preds = []
    base_lats = []
    for s in text_samples:
        r = motor.analisar(s["texto"])
        base_preds.append(r["tatica"])
        base_lats.append(r["latencia_ms"])
    base_metrics = compute_metrics_4class(y_true, base_preds)
    print(
        f"  -> Baseline texto puro (80 posts): Macro-F1={base_metrics['macro_f1']:.3f} | "
        f"Acc={base_metrics['accuracy']*100:.1f}% | FP={base_metrics['fp_rate']*100:.1f}% | "
        f"Latência média={np.mean(base_lats):.1f} ms"
    )

    candidates = [
        (
            "PP-OCRv4_Mobile_Latin_640",
            {
                "Global.model_root_dir": MODEL_ROOT,
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
                "Det.ocr_version": OCRVersion.PPOCRV4,
                "Det.lang_type": LangDet.EN,
                "Det.model_type": ModelType.MOBILE,
                "Det.limit_side_len": 640,
                "Det.limit_type": "max",
                "Rec.ocr_version": OCRVersion.PPOCRV4,
                "Rec.lang_type": LangRec.LATIN,
                "Rec.model_type": ModelType.MOBILE,
            },
        ),
        (
            "PP-OCRv5_Mobile_Latin_640",
            {
                "Global.model_root_dir": MODEL_ROOT,
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
                "Det.ocr_version": OCRVersion.PPOCRV5,
                "Det.lang_type": LangDet.CH,
                "Det.model_type": ModelType.MOBILE,
                "Det.limit_side_len": 640,
                "Det.limit_type": "max",
                "Rec.ocr_version": OCRVersion.PPOCRV5,
                "Rec.lang_type": LangRec.LATIN,
                "Rec.model_type": ModelType.MOBILE,
            },
        ),
        (
            "PP-OCRv6_Tiny_PT_640",
            {
                "Global.model_root_dir": MODEL_ROOT,
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Det.lang_type": "pt",
                "Det.model_type": ModelType.TINY,
                "Det.limit_side_len": 640,
                "Det.limit_type": "max",
                "Rec.ocr_version": OCRVersion.PPOCRV6,
                "Rec.lang_type": "pt",
                "Rec.model_type": ModelType.TINY,
            },
        ),
        (
            "PP-OCRv6_Tiny_PT_960",
            {
                "Global.model_root_dir": MODEL_ROOT,
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Det.lang_type": "pt",
                "Det.model_type": ModelType.TINY,
                "Det.limit_side_len": 960,
                "Det.limit_type": "max",
                "Rec.ocr_version": OCRVersion.PPOCRV6,
                "Rec.lang_type": "pt",
                "Rec.model_type": ModelType.TINY,
            },
        ),
        (
            "PP-OCRv6_Small_PT_640",
            {
                "Global.use_cls": False,
                "Global.log_level": "error",
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Det.lang_type": "pt",
                "Det.model_type": ModelType.SMALL,
                "Det.limit_side_len": 640,
                "Det.limit_type": "max",
                "Rec.ocr_version": OCRVersion.PPOCRV6,
                "Rec.lang_type": "pt",
                "Rec.model_type": ModelType.SMALL,
            },
        ),
    ]

    all_results = {
        "n_text_images": len(text_samples),
        "n_notext_images": len(no_text_samples),
        "baseline_texto_puro": {
            **base_metrics,
            "latencia_media_ms": round(float(np.mean(base_lats)), 1),
        },
        "modelos": {},
    }

    for name, params in candidates:
        print(f"\n{'='*76}\nAvaliando {name}...")
        ocr = RapidOCR(params=params)
        # Warmup
        _ = ocr(text_samples[0]["image"])
        size_mb = get_model_pair_size_mb(ocr)

        lats_total, lats_det, lats_rec = [], [], []
        cers, cers_noacc = [], []
        cer_by_style = defaultdict(list)
        acc_matched_total, acc_ref_total = 0, 0
        ocr_preds = []
        agree_with_base = 0
        e2e_lats = []
        empty_reads = 0

        for idx, s in enumerate(text_samples):
            t0 = time.perf_counter()
            res = ocr(s["image"])
            ocr_ms = (time.perf_counter() - t0) * 1000.0
            lats_total.append(ocr_ms)
            if res.elapse_list and len(res.elapse_list) >= 3:
                lats_det.append(float(res.elapse_list[0] or 0.0) * 1000.0)
                lats_rec.append(float(res.elapse_list[2] or 0.0) * 1000.0)

            txts = list(res.txts) if res.txts else []
            extracted_raw = " ".join(txts)
            extracted_body = filter_ocr_ui_chrome(txts, s["style"])
            if len(extracted_body.strip()) < 5:
                empty_reads += 1

            cer = compute_cer(s["texto"], extracted_body, strip_accents=False)
            cer_na = compute_cer(s["texto"], extracted_body, strip_accents=True)
            cers.append(cer)
            cers_noacc.append(cer_na)
            cer_by_style[s["style"]].append(cer)

            m, tot = accent_preservation(s["texto"], extracted_body)
            acc_matched_total += m
            acc_ref_total += tot

            # End-to-end no FiltroSoberano (usando texto bruto do OCR, exatamente como faria a extensão!)
            r_cls = motor.analisar(extracted_raw)
            ocr_preds.append(r_cls["tatica"])
            if r_cls["tatica"] == base_preds[idx]:
                agree_with_base += 1
            e2e_lats.append(ocr_ms + r_cls["latencia_ms"])

        # Avaliar 20 imagens SEM texto (Fast Reject)
        notext_lats = []
        notext_false_reads = 0
        notext_false_triggers = 0
        for s in no_text_samples:
            t0 = time.perf_counter()
            res = ocr(s["image"])
            nt_ms = (time.perf_counter() - t0) * 1000.0
            notext_lats.append(nt_ms)
            txts = list(res.txts) if res.txts else []
            joined = " ".join(txts).strip()
            if len(joined) >= 15:
                notext_false_reads += 1
                if motor.analisar(joined)["exibir_nudge"]:
                    notext_false_triggers += 1

        cls_metrics = compute_metrics_4class(y_true, ocr_preds)
        summary = {
            "tamanho_onnx_mb": size_mb,
            "ocr_lat_media_ms": round(float(np.mean(lats_total)), 1),
            "ocr_lat_p50_ms": round(float(np.median(lats_total)), 1),
            "ocr_lat_p90_ms": round(float(np.percentile(lats_total, 90)), 1),
            "det_media_ms": round(float(np.mean(lats_det)), 1) if lats_det else None,
            "rec_media_ms": round(float(np.mean(lats_rec)), 1) if lats_rec else None,
            "fast_reject_media_ms": round(float(np.mean(notext_lats)), 1),
            "fast_reject_p50_ms": round(float(np.median(notext_lats)), 1),
            "notext_alucinacoes_15c": notext_false_reads,
            "notext_falsos_nudges": notext_false_triggers,
            "cer_medio_pct": round(float(np.mean(cers)) * 100, 2),
            "cer_sem_acento_pct": round(float(np.mean(cers_noacc)) * 100, 2),
            "preservacao_acentos_pct": round((acc_matched_total / acc_ref_total) * 100, 1) if acc_ref_total else 0.0,
            "leituras_vazias": empty_reads,
            "cer_por_estilo_pct": {k: round(float(np.mean(v)) * 100, 2) for k, v in sorted(cer_by_style.items())},
            "e2e_macro_f1": cls_metrics["macro_f1"],
            "e2e_accuracy_pct": round(cls_metrics["accuracy"] * 100, 1),
            "e2e_fp_rate_pct": round(cls_metrics["fp_rate"] * 100, 1),
            "concordancia_com_texto_puro_pct": round((agree_with_base / len(text_samples)) * 100, 1),
            "e2e_lat_media_ms": round(float(np.mean(e2e_lats)), 1),
        }
        all_results["modelos"][name] = summary

        print(
            f"  Peso ONNX: {size_mb:.2f} MB | OCR média: {summary['ocr_lat_media_ms']} ms "
            f"(p50={summary['ocr_lat_p50_ms']}, det={summary['det_media_ms']}, rec={summary['rec_media_ms']})"
        )
        print(
            f"  Fast-Reject (sem texto): {summary['fast_reject_media_ms']} ms (p50={summary['fast_reject_p50_ms']}) | "
            f"Alucinações >=15c: {notext_false_reads}/20 | Falsos Nudges: {notext_false_triggers}/20"
        )
        print(
            f"  Qualidade PT-BR: CER={summary['cer_medio_pct']}% (sem acento={summary['cer_sem_acento_pct']}%) | "
            f"Acentos={summary['preservacao_acentos_pct']}% | Vazias={empty_reads}/80"
        )
        print(f"  CER por estilo: {summary['cer_por_estilo_pct']}")
        print(
            f"  End-to-End FiltroSoberano: Macro-F1={summary['e2e_macro_f1']:.3f} (base {base_metrics['macro_f1']:.3f}) | "
            f"FP={summary['e2e_fp_rate_pct']}% | Concordância={summary['concordancia_com_texto_puro_pct']}% | "
            f"E2E média={summary['e2e_lat_media_ms']} ms"
        )

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print(f"\nRelatório salvo em {OUT_JSON}")


if __name__ == "__main__":
    main()
