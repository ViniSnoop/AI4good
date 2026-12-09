#!/usr/bin/env python3
"""
Gera as ablações granulares de calibração, medições de memória/carregamento e a
Figura 2 vetorial (`papers/fig_calibracao_limiar.pdf`) diretamente dos logits reais
do modelo ONNX Laya PT-BR sobre o conjunto de teste cego (n = 200).
"""

import json
import os
import resource
import sys
import time
import numpy as np

os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl_cache_fs")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from exp.avaliar_modelo_definitivo import FiltroSoberanoONNX, CLASSES


def softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - np.max(logits, axis=-1, keepdims=True)
    e = np.exp(z)
    return e / np.sum(e, axis=-1, keepdims=True)


def compute_ece_and_bins(probs: np.ndarray, y_true: np.ndarray, n_bins: int = 10):
    confs = np.max(probs, axis=1)
    preds = np.argmax(probs, axis=1)
    accs = (preds == y_true).astype(np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    bin_confs, bin_accs, bin_counts = [], [], []
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        mask = (confs >= lo) & (confs <= hi) if i == 0 else (confs > lo) & (confs <= hi)
        cnt = int(np.sum(mask))
        bin_counts.append(cnt)
        if cnt > 0:
            mc = float(np.mean(confs[mask]))
            ma = float(np.mean(accs[mask]))
            ece += (cnt / len(y_true)) * abs(ma - mc)
            bin_confs.append(mc)
            bin_accs.append(ma)
        else:
            bin_confs.append(np.nan)
            bin_accs.append(np.nan)
    nll = float(-np.mean(np.log(np.clip(probs[np.arange(len(y_true)), y_true], 1e-12, 1.0))))
    return ece, nll, bin_confs, bin_accs, bin_counts


def eval_predictions(dados, y_pred_idx):
    n = len(dados)
    y_true_idx = np.array([CLASSES.index(d["gabarito_tatica"]) for d in dados])
    y_pred_idx = np.asarray(y_pred_idx)

    f1_per_class = {}
    for c_i, cname in enumerate(CLASSES):
        tp = int(np.sum((y_true_idx == c_i) & (y_pred_idx == c_i)))
        fp = int(np.sum((y_true_idx != c_i) & (y_pred_idx == c_i)))
        fn = int(np.sum((y_true_idx == c_i) & (y_pred_idx != c_i)))
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1_per_class[cname] = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0

    macro_f1 = float(np.mean(list(f1_per_class.values())))
    acc = float(np.mean(y_true_idx == y_pred_idx))

    legit_mask = y_true_idx == 3
    manip_mask = y_true_idx != 3
    alerta_mask = np.array([d.get("categoria") == "alerta_legitimo" for d in dados])

    fp_count = int(np.sum((y_pred_idx != 3) & legit_mask))
    fn_count = int(np.sum((y_pred_idx == 3) & manip_mask))
    fp_alerta_count = int(np.sum((y_pred_idx != 3) & alerta_mask))

    return {
        "macro_f1": round(macro_f1, 4),
        "f1_por_classe": {k: round(v, 4) for k, v in f1_per_class.items()},
        "accuracy": round(acc, 4),
        "fp_rate": round(fp_count / int(np.sum(legit_mask)), 4),
        "fp_count": fp_count,
        "fp_alerta_rate": round(fp_alerta_count / int(np.sum(alerta_mask)), 4),
        "fp_alerta_count": fp_alerta_count,
        "fn_rate": round(fn_count / int(np.sum(manip_mask)), 4),
        "fn_count": fn_count,
        "coverage_manip_flagged": round(float(np.mean(y_pred_idx != 3)), 4),
    }


def predict_selective(dados, probs, thresh_manip, thresh_top, use_len_rule=True):
    preds = []
    for d, p in zip(dados, probs):
        if use_len_rule and len(d["texto"].strip()) < 15:
            preds.append(3)
            continue
        p_manip = 1.0 - float(p[3])
        best_i = int(np.argmax(p[:3]))
        if p_manip >= thresh_manip and float(p[best_i]) >= thresh_top:
            preds.append(best_i)
        else:
            preds.append(3)
    return preds


def main():
    workspace = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(workspace, "exp", "dataset_teste_cego_200.json"), encoding="utf-8") as f:
        test_data = json.load(f)
    with open(os.path.join(workspace, "models", "laya_ptbr_finetuned", "calibracao_seletiva.json"), encoding="utf-8") as f:
        cfg = json.load(f)

    t_star = float(cfg["temperature_choice_4"])
    c_bias = np.asarray(cfg["class_bias"], dtype=np.float64)
    th_manip = float(cfg["thresh_manip"])
    th_top = float(cfg["thresh_top"])

    rss_before_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    t_load0 = time.perf_counter()
    motor = FiltroSoberanoONNX(
        checkpoint_dir=os.path.join(workspace, "models", "onnx", "laya_ptbr_finetuned"),
        onnx_path=os.path.join(workspace, "models", "onnx", "laya_ptbr_finetuned", "model.onnx"),
    )
    load_s = time.perf_counter() - t_load0

    logits_list = []
    lat_ms = []
    for d in test_data:
        t0 = time.perf_counter()
        z = motor.extrair_logits(d["texto"]).astype(np.float64)
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
        logits_list.append(z)
    rss_peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0

    Z = np.vstack(logits_list)
    y_true = np.array([CLASSES.index(d["gabarito_tatica"]) for d in test_data])

    probs_raw = softmax(Z)
    probs_temp = softmax(Z / t_star)
    probs_temp_bias = softmax(Z / t_star + c_bias[None, :])

    ece_raw, nll_raw, bc_raw, ba_raw, cnt_raw = compute_ece_and_bins(probs_raw, y_true)
    ece_temp, nll_temp, _, _, _ = compute_ece_and_bins(probs_temp, y_true)
    ece_tb, nll_tb, bc_cal, ba_cal, cnt_cal = compute_ece_and_bins(probs_temp_bias, y_true)

    def apply_len_argmax(probs):
        out = []
        for d, p in zip(test_data, probs):
            out.append(3 if len(d["texto"].strip()) < 15 else int(np.argmax(p)))
        return out

    ablations = {
        "1_finetuned_cru_argmax": {
            **eval_predictions(test_data, apply_len_argmax(probs_raw)),
            "ece_pct": round(ece_raw * 100, 2),
            "nll": round(nll_raw, 4),
        },
        "2_temperature_isolado_argmax": {
            **eval_predictions(test_data, apply_len_argmax(probs_temp)),
            "ece_pct": round(ece_temp * 100, 2),
            "nll": round(nll_temp, 4),
        },
        "3_temp_mais_bias_argmax": {
            **eval_predictions(test_data, apply_len_argmax(probs_temp_bias)),
            "ece_pct": round(ece_tb * 100, 2),
            "nll": round(nll_tb, 4),
        },
        "4_completo_seletivo_producao": {
            **eval_predictions(test_data, predict_selective(test_data, probs_temp_bias, th_manip, th_top, True)),
            "ece_pct": round(ece_tb * 100, 2),
            "nll": round(nll_tb, 4),
        },
    }

    # Varredura real do limiar theta_manip (mantendo theta_top = 0.45)
    sweep_thresholds = np.round(np.linspace(0.40, 0.90, 26), 2)
    sweep = []
    for tm in sweep_thresholds:
        m = eval_predictions(test_data, predict_selective(test_data, probs_temp_bias, float(tm), th_top, True))
        sweep.append({"theta_manip": float(tm), **m})

    summary = {
        "n_test": len(test_data),
        "runtime_metrics": {
            "onnx_load_warmup_s": round(load_s, 3),
            "rss_before_mb": round(rss_before_mb, 1),
            "rss_peak_mb": round(rss_peak_mb, 1),
            "mean_inference_ms": round(float(np.mean(lat_ms)), 1),
            "p95_inference_ms": round(float(np.percentile(lat_ms, 95)), 1),
        },
        "ablacoes_calibracao": ablations,
        "sweep_theta_manip": sweep,
    }

    out_json = os.path.join(workspace, "exp", "resultados_ablacao_calibracao.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(json.dumps(summary["runtime_metrics"], indent=2))
    print(json.dumps(summary["ablacoes_calibracao"], indent=2))

    # Gerar Figura 2 vetorial (2 paineis lado a lado)
    plt.rcParams.update({
        "font.size": 8.5,
        "axes.titlesize": 9.5,
        "axes.labelsize": 8.5,
        "legend.fontsize": 7.5,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "font.family": "serif",
    })
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9.2, 3.3), dpi=300)

    # Painel (a): Curva de Confiabilidade (Teste Cego, n=200)
    ax1.plot([0, 1], [0, 1], "k--", lw=1.0, alpha=0.7, label="Calibração perfeita")
    valid_raw = [(c, a) for c, a, n in zip(bc_raw, ba_raw, cnt_raw) if n > 0]
    valid_cal = [(c, a) for c, a, n in zip(bc_cal, ba_cal, cnt_cal) if n > 0]
    ax1.plot(
        [x[0] for x in valid_raw],
        [x[1] for x in valid_raw],
        "o-", color="#d95f02", lw=1.5, ms=4.5,
        label=f"Sem calibração (ECE={ece_raw*100:.2f}%)",
    )
    ax1.plot(
        [x[0] for x in valid_cal],
        [x[1] for x in valid_cal],
        "s-", color="#1b9e77", lw=1.7, ms=4.8,
        label=f"Calibrado T*+b (ECE={ece_tb*100:.2f}%)",
    )
    ax1.set_title("(a) Diagrama de Confiabilidade (Teste Cego, n=200)")
    ax1.set_xlabel("Confiança média prevista")
    ax1.set_ylabel("Acurácia empírica")
    ax1.set_xlim(0.25, 1.02)
    ax1.set_ylim(0.25, 1.02)
    ax1.grid(True, linestyle=":", alpha=0.5)
    ax1.legend(loc="lower right", frameon=True)

    # Painel (b): Sensibilidade do Limiar Seletivo theta_manip
    ts = [s["theta_manip"] for s in sweep]
    f1s = [s["macro_f1"] for s in sweep]
    fps = [s["fp_rate"] for s in sweep]
    fp_al = [s["fp_alerta_rate"] for s in sweep]
    fns = [s["fn_rate"] for s in sweep]

    ax2.plot(ts, f1s, "-", color="#1f77b4", lw=1.8, label="Macro-F1")
    ax2.plot(ts, fps, "--", color="#d62728", lw=1.5, label="FP Global")
    ax2.plot(ts, fp_al, "-.", color="#ff7f0e", lw=1.5, label="FP Alertas (n=22)")
    ax2.plot(ts, fns, ":", color="#7f7f7f", lw=1.7, label="Erro Silencioso (FN)")
    ax2.axvline(th_manip, color="#2ca02c", linestyle="-", lw=1.3, alpha=0.85, label=f"Operação ($\\theta$={th_manip:.2f})")
    ax2.axhline(0.10, color="#d62728", linestyle=":", lw=0.8, alpha=0.45)

    ax2.set_title("(b) Trade-off de Abstenção por Limiar ($\\theta_{\\mathrm{top}}=0{,}45$)")
    ax2.set_xlabel("Limiar de manipulação ($\\theta_{\\mathrm{manip}}$)")
    ax2.set_ylabel("Taxa / Escore (0 a 1)")
    ax2.set_xlim(0.40, 0.90)
    ax2.set_ylim(0.0, 0.92)
    ax2.grid(True, linestyle=":", alpha=0.5)
    ax2.legend(loc="center right", frameon=True, ncol=1)

    plt.tight_layout()
    out_pdf = os.path.join(workspace, "papers", "fig_calibracao_limiar.pdf")
    fig.savefig(out_pdf, bbox_inches="tight")
    print(f"Figura salva em: {out_pdf}")


if __name__ == "__main__":
    main()
