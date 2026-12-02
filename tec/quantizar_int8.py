#!/usr/bin/env python3
"""
Quantização Dinâmica em INT8 do grafo ONNX do Laya Multilíngue.
Reduz a pegada de memória de ~1.3 GB (FP32) para ~350-420 MB (INT8),
viabilizando inferência sub-segundo no cliente com baixo consumo de RAM.
"""

import os
import time
from onnxruntime.quantization import quantize_dynamic, QuantType

def main():
    model_dir = "workspace/models/onnx/multilingual"
    src_model = os.path.join(model_dir, "model.onnx")
    dst_model = os.path.join(model_dir, "model_int8.onnx")

    print(f"Iniciando quantização dinâmica INT8 de {src_model}...")
    t0 = time.perf_counter()

    quantize_dynamic(
        model_input=src_model,
        model_output=dst_model,
        weight_type=QuantType.QInt8,
        per_channel=True,
        reduce_range=False,
        extra_options={"EnableSubgraph": True}
    )

    t_quant = time.perf_counter() - t0
    print(f"Quantização concluída em {t_quant:.2f} s!")

    # Tamanhos dos arquivos
    src_size_mb = (os.path.getsize(src_model) + os.path.getsize(src_model + ".data")) / (1024 * 1024)
    dst_size_mb = os.path.getsize(dst_model) / (1024 * 1024)
    if os.path.exists(dst_model + ".data"):
        dst_size_mb += os.path.getsize(dst_model + ".data") / (1024 * 1024)

    print(f"Tamanho original FP32: {src_size_mb:.1f} MB")
    print(f"Tamanho quantizado INT8: {dst_size_mb:.1f} MB")
    print(f"Taxa de compressão: {src_size_mb / dst_size_mb:.2f}x")

if __name__ == "__main__":
    main()
