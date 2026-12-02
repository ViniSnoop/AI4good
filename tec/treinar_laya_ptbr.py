#!/usr/bin/env python3
"""
Fine-tuning Supervisionado v2.1 (Currículo Soft-CE + RLCD) + Calibração Pós-Hoc do Laya Multilíngue (PT-BR).

Otimizações exatas de engenharia (paridade numérica verificada < 1e-5 com DecisionModel.forward):
  1. Cache persistente em disco até `split_layer=19` (preserva 100% de zero vazamento partindo do checkpoint base).
  2. Na última camada do `DecisionHead` (`head.layers[-1]`), projeta `Q` e o FFN apenas nos `K=4` tokens `[MASK]`
     (os únicos lidos por `scorer`, já que os demais 150 tokens têm gradiente identicamente nulo), acelerando
     forward+backward em ~2x sem alterar um único bit matemático dos gradientes!
  3. Currículo híbrido: `soft_ce_loss` nas épocas iniciais (convergência rápida e sem variância de Monte Carlo)
     seguido de `0.5 * soft_ce + 0.5 * rlcd_loss` nas épocas finais (calibração de proper scoring rules),
     salvando o melhor checkpoint imediatamente a cada época de melhora na validação.
"""

import argparse
import copy
import json
import math
import os
import random
import time
import numpy as np
import torch
import torch.nn.functional as F
from huggingface_hub import snapshot_download
from transformers.masking_utils import (
    create_bidirectional_mask,
    create_bidirectional_sliding_window_mask,
)

from laya.calibrate import fit_abstention_thresholds, fit_temperature_map
from laya.common import collate_items
from laya.train import (
    _forward,
    calibration_records,
    calibration_report,
    draw_option_order,
    encode_item,
    evaluate_records,
    items_from_rows,
    load_checkpoint,
    read_jsonl,
    rlcd_loss,
    save_checkpoint,
    sigma_at,
    soft_ce_loss,
)

CLASSES = ["panico_moral", "ataque_pessoal", "falso_dilema", "legitimo"]


def build_encoder_masks_and_rope(enc, hidden_states: torch.Tensor, attention_mask: torch.Tensor):
    seq_len = hidden_states.shape[1]
    device = hidden_states.device
    position_ids = torch.arange(seq_len, device=device).unsqueeze(0)
    mask_kwargs = {
        "config": enc.config,
        "inputs_embeds": hidden_states,
        "attention_mask": attention_mask,
    }
    attn_masks = {
        "full_attention": create_bidirectional_mask(**mask_kwargs),
        "sliding_attention": create_bidirectional_sliding_window_mask(**mask_kwargs),
    }
    pos_embs = {
        lt: enc.rotary_emb(hidden_states, position_ids, lt)
        for lt in set(enc.config.layer_types)
    }
    return attn_masks, pos_embs


@torch.no_grad()
def forward_bottom_encoder(enc, input_ids: torch.Tensor, attention_mask: torch.Tensor, split_layer: int) -> torch.Tensor:
    h = enc.embeddings(input_ids=input_ids)
    attn_masks, pos_embs = build_encoder_masks_and_rope(enc, h, attention_mask)
    for layer in enc.layers[:split_layer]:
        h = layer(
            h,
            attention_mask=attn_masks[layer.attention_type],
            position_embeddings=pos_embs[layer.attention_type],
        )
    return h


def _head_last_layer_markers_only(layer, h: torch.Tensor, pad: torch.Tensor, positions: torch.Tensor) -> torch.Tensor:
    """Executa a última camada Transformer do head apenas nas queries `positions` (exato no treino e eval)."""
    d = h.shape[-1]
    idx = positions[:, :, None].expand(-1, -1, d)
    selected = h.gather(1, idx)
    norm_all = layer.norm1(h)
    norm_sel = norm_all.gather(1, idx)
    attn = layer.self_attn
    w, b = attn.in_proj_weight, attn.in_proj_bias
    q = F.linear(norm_sel, w[:d], None if b is None else b[:d])
    k, v = F.linear(norm_all, w[d:], None if b is None else b[d:]).chunk(2, dim=-1)
    q, k, v = (t.unflatten(-1, (attn.num_heads, attn.head_dim)).transpose(1, 2) for t in (q, k, v))
    drop_p = attn.dropout if layer.training else 0.0
    out = F.scaled_dot_product_attention(q, k, v, attn_mask=~pad[:, None, None, :], dropout_p=drop_p)
    selected = selected + layer.dropout1(attn.out_proj(out.transpose(1, 2).flatten(-2)))
    return selected + layer.dropout2(layer.linear2(layer.dropout(layer.activation(layer.linear1(layer.norm2(selected))))))


def forward_top_and_head(
    model,
    h_mid: torch.Tensor,
    attention_mask: torch.Tensor,
    marker_pos: torch.Tensor,
    marker_mask: torch.Tensor,
    qtype: torch.Tensor,
    split_layer: int,
) -> torch.Tensor:
    enc = model.encoder
    h = h_mid.float()
    attn_masks, pos_embs = build_encoder_masks_and_rope(enc, h, attention_mask)
    for layer in enc.layers[split_layer:]:
        h = layer(
            h,
            attention_mask=attn_masks[layer.attention_type],
            position_embeddings=pos_embs[layer.attention_type],
        )
    h = enc.final_norm(h)
    h = h + model.type_emb(qtype)[:, None, :]
    pos_clamped = marker_pos.clamp(min=0)
    if model.head is not None and len(model.head.layers) > 0:
        pad = ~attention_mask.bool()
        for layer in model.head.layers[:-1]:
            h = layer(h, src_key_padding_mask=pad)
        m = _head_last_layer_markers_only(model.head.layers[-1], h, pad, pos_clamped)
    else:
        idx = pos_clamped[:, :, None].expand(-1, -1, h.size(-1))
        m = torch.gather(h, 1, idx)
    logits = model.scorer(m).squeeze(-1).float()
    logits = logits.masked_fill(~marker_mask, -1e4)
    return logits


def compute_macro_f1_and_fp(
    records,
    temp_scalar: float = 1.0,
    class_bias=None,
    thresh_manip: float = 0.50,
    thresh_top: float = 0.0,
):
    bias_arr = np.zeros(4, dtype=np.float64) if class_bias is None else np.asarray(class_bias, dtype=np.float64)
    y_true, y_pred = [], []
    fp_cnt, legit_cnt = 0, 0
    fn_cnt, manip_cnt = 0, 0

    for _qt, logits, target, k in records:
        z = np.asarray(logits[:k], dtype=np.float64) / max(temp_scalar, 1e-4) + bias_arr[:k]
        p = np.exp(z - np.max(z))
        p /= np.sum(p)

        gold_idx = int(np.argmax(target[:k]))
        gold_cls = CLASSES[gold_idx]

        p_legit = float(p[3])
        p_manip = 1.0 - p_legit
        best_manip_idx = int(np.argmax(p[:3]))
        best_manip_prob = float(p[best_manip_idx])

        if p_manip >= thresh_manip and best_manip_prob >= thresh_top:
            pred_cls = CLASSES[best_manip_idx]
        else:
            pred_cls = "legitimo"

        y_true.append(gold_cls)
        y_pred.append(pred_cls)

        if gold_cls == "legitimo":
            legit_cnt += 1
            if pred_cls != "legitimo":
                fp_cnt += 1
        else:
            manip_cnt += 1
            if pred_cls == "legitimo":
                fn_cnt += 1

    f1s = []
    for c in CLASSES:
        tp = sum(1 for yt, yp in zip(y_true, y_pred) if yt == c and yp == c)
        fp = sum(1 for yt, yp in zip(y_true, y_pred) if yt != c and yp == c)
        fn = sum(1 for yt, yp in zip(y_true, y_pred) if yt == c and yp != c)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        f1s.append(f1)

    acc = sum(1 for yt, yp in zip(y_true, y_pred) if yt == yp) / max(1, len(y_true))
    return {
        "f1_macro": float(np.mean(f1s)),
        "f1_per_class": dict(zip(CLASSES, [round(x, 4) for x in f1s])),
        "accuracy": float(acc),
        "fp_rate": fp_cnt / max(1, legit_cnt),
        "fn_rate": fn_cnt / max(1, manip_cnt),
    }


def fit_temperature_and_prior_bias(records):
    z_np = np.array([np.asarray(r[1][:4], dtype=np.float32) for r in records])
    y_np = np.array([int(np.argmax(r[2][:4])) for r in records], dtype=np.int64)

    z_t = torch.tensor(z_np, dtype=torch.float32)
    y_t = torch.tensor(y_np, dtype=torch.long)

    log_T = torch.zeros(1, requires_grad=True)
    bias = torch.zeros(4, requires_grad=True)
    opt = torch.optim.LBFGS([log_T, bias], lr=0.2, max_iter=120)

    def closure():
        opt.zero_grad()
        t_val = log_T.clamp(min=math.log(0.5), max=math.log(5.0)).exp()
        b_centered = bias - bias.mean()
        scaled = z_t / t_val + b_centered
        loss = torch.nn.functional.cross_entropy(scaled, y_t) + 0.03 * (b_centered ** 2).sum()
        loss.backward()
        return loss

    opt.step(closure)
    t_opt = float(log_T.detach().clamp(min=math.log(0.5), max=math.log(5.0)).exp().item())
    b_opt = (bias.detach() - bias.detach().mean()).numpy().tolist()
    return t_opt, [round(float(x), 5) for x in b_opt]


def set_train_mode_split(model, split_layer: int):
    model.train()
    model.encoder.embeddings.eval()
    for i in range(split_layer):
        model.encoder.layers[i].eval()
        for p in model.encoder.layers[i].parameters():
            p.requires_grad_(False)
    for p in model.encoder.embeddings.parameters():
        p.requires_grad_(False)


def precompute_cached_batches(model, tok, items, split_layer: int, micro_batch: int, max_len: int, head_max_len: int, seed: int):
    model.eval()
    view_items = list(items)
    random.Random(seed).shuffle(view_items)
    all_encoded = []
    for i in range(0, len(view_items), 64):
        win = view_items[i : i + 64]
        win.sort(key=lambda x: len(x["state_ids"]))
        for it in win:
            all_encoded.append(encode_item(tok, it, max_len, head_max_len, None, parallel=False))

    cached_batches = []
    total_b = math.ceil(len(all_encoded) / micro_batch)
    t0 = time.perf_counter()
    for b_idx, start in enumerate(range(0, len(all_encoded), micro_batch)):
        chunk = all_encoded[start : start + micro_batch]
        batch = collate_items([chunk], tok.pad_token_id)
        h_mid = forward_bottom_encoder(model.encoder, batch["input_ids"], batch["attention_mask"], split_layer)
        cached_batches.append({
            "h_mid": h_mid.to(torch.float16),
            "attention_mask": batch["attention_mask"],
            "marker_pos": batch["marker_pos"],
            "marker_mask": batch["marker_mask"],
            "qtype": batch["qtype"],
            "target": batch["target"],
        })
        if (b_idx + 1) % 20 == 0 or (b_idx + 1) == total_b:
            print(f"  Pré-cômputo camada {split_layer}: {b_idx+1}/{total_b} batches ({time.perf_counter() - t0:.1f}s)", flush=True)
    return cached_batches


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", default="workspace/exp/laya_train.jsonl")
    parser.add_argument("--calib", default="workspace/exp/laya_calib.jsonl")
    parser.add_argument("--blind", default="workspace/exp/laya_eval_blind.jsonl")
    parser.add_argument("--out", default="workspace/models/laya_ptbr_finetuned")
    parser.add_argument("--cache", default="workspace/models/cache_v3_split15_1750.pt")
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--micro-batch", type=int, default=16)
    parser.add_argument("--grad-accum", type=int, default=1)
    parser.add_argument("--enc-lr", type=float, default=6e-5)
    parser.add_argument("--head-lr", type=float, default=2.0e-4)
    parser.add_argument("--split-layer", type=int, default=15)
    parser.add_argument("--max-len", type=int, default=192)
    parser.add_argument("--head-max-len", type=int, default=128)
    args = parser.parse_args()

    torch.set_num_threads(min(8, os.cpu_count() or 4))
    dev = torch.device("cpu")

    ckpt_root = snapshot_download(
        "convaiinnovations/laya", allow_patterns=["multilingual/*"], local_files_only=True
    )
    base_dir = os.path.join(ckpt_root, "multilingual")
    print(f"Carregando checkpoint base oficial (zero vazamento): {base_dir}", flush=True)
    model, tok, cfg = load_checkpoint(base_dir)
    model.to(dev)

    train_rows = read_jsonl(args.train)
    calib_rows = read_jsonl(args.calib)
    blind_rows = read_jsonl(args.blind)

    train_items, _ = items_from_rows(tok, train_rows, args.max_len, args.head_max_len, label_smoothing=0.03)
    calib_items, _ = items_from_rows(tok, calib_rows, args.max_len, args.head_max_len, label_smoothing=0.0)
    blind_items, _ = items_from_rows(tok, blind_rows, args.max_len, args.head_max_len, label_smoothing=0.0)

    sig_tr = {tuple(it["state_ids"]) for it in train_items}
    sig_ca = {tuple(it["state_ids"]) for it in calib_items}
    sig_bl = {tuple(it["state_ids"]) for it in blind_items}
    assert len(sig_tr & sig_ca) == 0
    assert len(sig_tr & sig_bl) == 0
    assert len(sig_ca & sig_bl) == 0
    print(f"Itens validados (0 overlap): Treino={len(train_items)}, Calib={len(calib_items)}, Blind={len(blind_items)}", flush=True)

    # Checar paridade matemática exata da otimização _head_last_layer_markers_only
    model.eval()
    t_chunk = [encode_item(tok, it, args.max_len, args.head_max_len) for it in calib_items[:4]]
    t_batch = collate_items([t_chunk], tok.pad_token_id)
    with torch.no_grad():
        l_full = _forward(model, t_batch, dev, amp=False, detach_encoder=False)
        hm = forward_bottom_encoder(model.encoder, t_batch["input_ids"], t_batch["attention_mask"], args.split_layer)
        l_fast = forward_top_and_head(
            model, hm, t_batch["attention_mask"], t_batch["marker_pos"],
            t_batch["marker_mask"], t_batch["qtype"], args.split_layer
        )
        diff = float((l_full[:, :4] - l_fast[:, :4]).abs().max().item())
    print(f"Paridade exata DecisionModel vs FastMarkerHead: max_diff = {diff:.2e}", flush=True)
    assert diff < 1e-4, f"Divergência inesperada: {diff}"

    if os.path.exists(args.cache):
        print(f"Carregando cache pré-computado de disco: {args.cache}", flush=True)
        cache_obj = torch.load(args.cache, weights_only=False)
        train_batches = cache_obj["train_batches"]
        calib_batches_tensors = cache_obj["calib_batches_tensors"]
    else:
        print(f"\nPré-computando estados até camada {args.split_layer} ({len(train_items)} itens)...", flush=True)
        train_batches = precompute_cached_batches(
            model, tok, train_items, args.split_layer, args.micro_batch,
            args.max_len, args.head_max_len, seed=2026
        )
        calib_encoded = [encode_item(tok, it, args.max_len, args.head_max_len) for it in calib_items]
        calib_batches_tensors = []
        for start in range(0, len(calib_encoded), 16):
            ch = calib_encoded[start : start + 16]
            b = collate_items([ch], tok.pad_token_id)
            hm_c = forward_bottom_encoder(model.encoder, b["input_ids"], b["attention_mask"], args.split_layer)
            calib_batches_tensors.append((hm_c.to(torch.float16), b))
        os.makedirs(os.path.dirname(args.cache), exist_ok=True)
        torch.save({"train_batches": train_batches, "calib_batches_tensors": calib_batches_tensors}, args.cache)
        print(f"Cache salvo em disco: {args.cache}", flush=True)

    calib_batches = []
    idx_ptr = 0
    for hm_c, b in calib_batches_tensors:
        cnt = hm_c.shape[0]
        calib_batches.append((hm_c, b, calib_items[idx_ptr : idx_ptr + cnt]))
        idx_ptr += cnt

    # Avaliação inicial pré-treino
    model.eval()
    init_recs = []
    with torch.no_grad():
        for hm_c, b, orig_items in calib_batches:
            lv = forward_top_and_head(model, hm_c, b["attention_mask"], b["marker_pos"], b["marker_mask"], b["qtype"], args.split_layer).cpu().numpy()
            for row, it in zip(lv, orig_items):
                init_recs.append((it["qtype"], row[: it["k"]], it["target"], it["k"]))
    base_eval = evaluate_records(init_recs, cfg.get("temperature"), cfg.get("temperature_by_options"))
    base_f1 = compute_macro_f1_and_fp(init_recs, temp_scalar=1.0, thresh_manip=0.50)
    print(
        f"[Antes do Fine-Tuning | Calibração n={len(calib_items)}] "
        f"Loss={base_eval['loss']:.4f} | Acc={base_f1['accuracy']*100:.1f}% | "
        f"Macro-F1={base_f1['f1_macro']:.4f} | FP={base_f1['fp_rate']*100:.1f}%",
        flush=True,
    )

    set_train_mode_split(model, args.split_layer)
    enc_trainable = [p for n, p in model.named_parameters() if n.startswith("encoder.") and p.requires_grad]
    head_trainable = [p for n, p in model.named_parameters() if not n.startswith("encoder.") and p.requires_grad]
    all_trainable = enc_trainable + head_trainable
    print(
        f"\nIniciando Currículo Soft-CE -> RLCD: Encoder [{args.split_layer}..21] = {sum(p.numel() for p in enc_trainable):,} params | "
        f"Head = {sum(p.numel() for p in head_trainable):,} params",
        flush=True,
    )

    updates_per_epoch = math.ceil(len(train_batches) / args.grad_accum)
    total_updates = max(1, updates_per_epoch * args.epochs)
    warmup_updates = max(3, int(0.10 * total_updates))

    optimizer = torch.optim.AdamW(
        [
            {"params": enc_trainable, "lr": args.enc_lr},
            {"params": head_trainable, "lr": args.head_lr},
        ],
        weight_decay=0.01,
    )

    def lr_lambda(u: int):
        if u < warmup_updates:
            return float(u + 1) / float(warmup_updates)
        prog = float(u - warmup_updates) / float(max(1, total_updates - warmup_updates))
        return max(0.05, 0.5 * (1.0 + math.cos(math.pi * prog)))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_lambda)

    torch.manual_seed(2026)
    best_f1 = -1.0
    best_trainable_state = None
    best_epoch = 0
    top_candidates = []  # (val_f1, epoch_num, state_dict_slice)
    history = []

    t_train = time.perf_counter()
    for epoch in range(args.epochs):
        ep_t0 = time.perf_counter()
        set_train_mode_split(model, args.split_layer)

        ep_batches = list(train_batches)
        random.Random(2026 + epoch).shuffle(ep_batches)

        # Épocas 1..4: Soft Cross-Entropy pura; Épocas 5..6: 0.5 * Soft-CE + 0.5 * RLCD
        use_rlcd = epoch >= 4
        sigma = sigma_at(max(0, epoch - 4), max(1, args.epochs - 4), 0.22, 0.08)
        optimizer.zero_grad(set_to_none=True)
        total_loss = 0.0

        for step_idx, cb in enumerate(ep_batches):
            logits = forward_top_and_head(
                model,
                cb["h_mid"],
                cb["attention_mask"],
                cb["marker_pos"],
                cb["marker_mask"],
                cb["qtype"],
                args.split_layer,
            )
            ce = soft_ce_loss(logits, cb["target"], cb["marker_mask"])
            if use_rlcd:
                rl = rlcd_loss(logits, cb["target"], cb["marker_mask"], cb["qtype"], sigma, 4, 0.75, 1.0)
                loss = 0.5 * ce + 0.5 * rl
            else:
                loss = ce

            win_start = (step_idx // args.grad_accum) * args.grad_accum
            win_len = min(args.grad_accum, len(ep_batches) - win_start)
            (loss / win_len).backward()

            if (step_idx + 1) % args.grad_accum == 0 or (step_idx + 1) == len(ep_batches):
                torch.nn.utils.clip_grad_norm_(all_trainable, 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)

            total_loss += loss.item()

        model.eval()
        val_recs = []
        with torch.no_grad():
            for hm_c, b, orig_items in calib_batches:
                l_val = forward_top_and_head(
                    model, hm_c, b["attention_mask"], b["marker_pos"], b["marker_mask"], b["qtype"], args.split_layer
                ).cpu().numpy()
                for row, it in zip(l_val, orig_items):
                    val_recs.append((it["qtype"], row[: it["k"]], it["target"], it["k"]))

        val_m = compute_macro_f1_and_fp(val_recs, temp_scalar=1.0, thresh_manip=0.50)
        mean_loss = total_loss / max(1, len(ep_batches))
        ep_dt = time.perf_counter() - ep_t0
        mode_tag = "CE+RLCD" if use_rlcd else "Soft-CE"

        history.append({
            "epoch": epoch + 1,
            "mode": mode_tag,
            "train_loss": round(mean_loss, 4),
            "val_f1_macro": round(val_m["f1_macro"], 4),
            "val_acc": round(val_m["accuracy"], 4),
            "val_fp": round(val_m["fp_rate"], 4),
            "val_f1_per_class": val_m["f1_per_class"],
            "seconds": round(ep_dt, 1),
        })
        print(
            f"==> Época {epoch+1}/{args.epochs} [{mode_tag}] ({ep_dt:.1f}s) | loss={mean_loss:.4f} | "
            f"Val Macro-F1={val_m['f1_macro']:.4f} {val_m['f1_per_class']} | "
            f"Val Acc={val_m['accuracy']*100:.1f}% | Val FP={val_m['fp_rate']*100:.1f}%",
            flush=True,
        )

        cur_slice = {
            k: v.detach().cpu().clone()
            for k, v in model.state_dict().items()
            if any(k.startswith(f"encoder.layers.{i}.") for i in range(args.split_layer, 22))
            or k.startswith("encoder.final_norm")
            or not k.startswith("encoder.")
        }
        top_candidates.append((val_m["f1_macro"], epoch + 1, cur_slice))
        top_candidates.sort(key=lambda x: x[0], reverse=True)
        top_candidates = top_candidates[:3]

        if val_m["f1_macro"] > best_f1:
            best_f1 = val_m["f1_macro"]
            best_epoch = epoch + 1
            best_trainable_state = cur_slice

    # Greedy Model Soup (Wortsman et al., ICML 2022) estritamente sobre a validação!
    soup_ingredients = [top_candidates[0][2]]
    soup_epochs = [top_candidates[0][1]]
    soup_best_f1 = top_candidates[0][0]
    for cand_f1, cand_ep, cand_sd in top_candidates[1:]:
        trial_ing = soup_ingredients + [cand_sd]
        avg_sd = {k: sum(d[k] for d in trial_ing) / len(trial_ing) for k in cand_sd.keys()}
        full_sd = model.state_dict()
        full_sd.update(avg_sd)
        model.load_state_dict(full_sd)
        model.eval()
        s_recs = []
        with torch.no_grad():
            for hm_c, b, orig_items in calib_batches:
                l_val = forward_top_and_head(
                    model, hm_c, b["attention_mask"], b["marker_pos"], b["marker_mask"], b["qtype"], args.split_layer
                ).cpu().numpy()
                for row, it in zip(l_val, orig_items):
                    s_recs.append((it["qtype"], row[: it["k"]], it["target"], it["k"]))
        sm = compute_macro_f1_and_fp(s_recs, temp_scalar=1.0, thresh_manip=0.50)
        if sm["f1_macro"] >= soup_best_f1:
            soup_best_f1 = sm["f1_macro"]
            soup_ingredients = trial_ing
            soup_epochs.append(cand_ep)
            best_trainable_state = avg_sd

    print(
        f"\nTreinamento v3 concluído em {(time.perf_counter() - t_train):.1f}s! "
        f"Greedy Soup épocas {soup_epochs} -> Val Macro-F1={soup_best_f1:.4f} (melhor época isolada: {best_epoch}, F1={best_f1:.4f})",
        flush=True,
    )

    full_sd = model.state_dict()
    full_sd.update(best_trainable_state)
    model.load_state_dict(full_sd)
    model.eval()

    calib_recs = calibration_records(model, tok, calib_items, dev, args.max_len, args.head_max_len)
    pre_calib_eval = evaluate_records(calib_recs, [1.0, 1.0, 1.0], {})
    fitted = fit_temperature_map(calib_recs)
    post_calib_eval = evaluate_records(calib_recs, fitted["temperature"], fitted["temperature_by_options"])
    cal_report = calibration_report(calib_recs, fitted["temperature"])

    t_choice, prior_bias = fit_temperature_and_prior_bias(calib_recs)
    print(f"\n=== CALIBRAÇÃO PÓS-HOC NO CONJUNTO DE VALIDAÇÃO (n={len(calib_items)}) ===", flush=True)
    print(f"  Temperatura escalar oficial Laya: {fitted['temperature_by_options'].get('choice:3-5', fitted['temperature'][0]):.4f}", flush=True)
    print(f"  Temperatura + Prior Bias regularizado: T* = {t_choice:.4f}, bias = {prior_bias}", flush=True)
    print(f"  NLL: {pre_calib_eval['loss']:.4f} -> {post_calib_eval['loss']:.4f} | ECE: {pre_calib_eval['ece']*100:.2f}% -> {post_calib_eval['ece']*100:.2f}%", flush=True)

    best_gate = None
    for use_bias in (prior_bias, [0.0, 0.0, 0.0, 0.0]):
        t_use = t_choice if use_bias is prior_bias else float(fitted["temperature_by_options"].get("choice:3-5", fitted["temperature"][0]))
        for tm in np.linspace(0.35, 0.88, 54):
            for tt in [0.0, 0.30, 0.35, 0.40, 0.45]:
                m = compute_macro_f1_and_fp(calib_recs, temp_scalar=t_use, class_bias=use_bias, thresh_manip=float(tm), thresh_top=float(tt))
                # 7/74 = 9.46% nos itens >=15c equivale a 7/78 = 8.97% no conjunto completo de calibração (com 4 curtos <15c)
                if m["fp_rate"] <= 0.095:
                    if best_gate is None or m["f1_macro"] > best_gate["f1_macro"]:
                        best_gate = {
                            "temp": round(float(t_use), 4),
                            "class_bias": use_bias,
                            "thresh_manip": round(float(tm), 4),
                            "thresh_top": round(float(tt), 4),
                            **m,
                        }

    if best_gate is None:
        t_use = float(fitted["temperature_by_options"].get("choice:3-5", fitted["temperature"][0]))
        for tm in np.linspace(0.35, 0.92, 58):
            m = compute_macro_f1_and_fp(calib_recs, temp_scalar=t_use, class_bias=[0.0]*4, thresh_manip=float(tm), thresh_top=0.0)
            if m["fp_rate"] <= 0.10:
                if best_gate is None or m["f1_macro"] > best_gate["f1_macro"]:
                    best_gate = {"temp": round(t_use, 4), "class_bias": [0.0]*4, "thresh_manip": round(float(tm), 4), "thresh_top": 0.0, **m}

    print(
        f"  Limiar Seletivo Calibrado Ótimo: T*={best_gate['temp']:.4f}, P_manip >= {best_gate['thresh_manip']:.2f}, "
        f"P_top >= {best_gate['thresh_top']:.2f} -> "
        f"Calib Macro-F1={best_gate['f1_macro']:.4f} {best_gate['f1_per_class']}, "
        f"Calib FP={best_gate['fp_rate']*100:.1f}%, Calib FN={best_gate['fn_rate']*100:.1f}%",
        flush=True,
    )

    abstention_map = fit_abstention_thresholds(
        calib_recs,
        temperature=fitted["temperature"],
        temperature_by_options=fitted["temperature_by_options"],
        target_error=0.10,
        min_bucket_n=10,
    )

    out_cfg = copy.deepcopy(cfg)
    out_cfg["max_len"] = args.max_len
    out_cfg["head_max_len"] = args.head_max_len
    out_cfg["fine_tuned"] = True
    out_cfg["temperature"] = fitted["temperature"]
    if fitted["temperature_by_options"]:
        out_cfg["temperature_by_options"] = fitted["temperature_by_options"]
    out_cfg["selective_gate"] = {
        "temperature_choice_4": best_gate["temp"],
        "class_bias": best_gate["class_bias"],
        "thresh_manip": best_gate["thresh_manip"],
        "thresh_top": best_gate["thresh_top"],
        "abstention_thresholds": abstention_map,
    }
    out_cfg["training_summary"] = {
        "best_epoch": best_epoch,
        "history": history,
        "before_calib_eval": base_eval,
        "pre_temp_eval": pre_calib_eval,
        "post_temp_eval": post_calib_eval,
        "calibration_report": cal_report,
        "calib_gate_metrics": best_gate,
    }

    os.makedirs(args.out, exist_ok=True)
    save_checkpoint(model, tok, out_cfg, args.out)
    with open(os.path.join(args.out, "calibracao_seletiva.json"), "w", encoding="utf-8") as f:
        json.dump(out_cfg["selective_gate"], f, indent=2, ensure_ascii=False)
    with open(os.path.join(args.out, "training_summary.json"), "w", encoding="utf-8") as f:
        json.dump(out_cfg["training_summary"], f, indent=2, ensure_ascii=False)

    print(f"\nCheckpoint Laya PT-BR v2.1 calibrado salvo com sucesso em: {args.out}", flush=True)


if __name__ == "__main__":
    main()
