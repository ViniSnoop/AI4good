#!/usr/bin/env python3
"""
Baixa o pacote oficial `onnxruntime-web` (distribuído via npm registry) e extrai apenas
os binários `dist/` (JS + WASM SIMD + WebGPU JSEP) para `workspace/extension/vendor/`,
tornando a pasta `workspace/extension/` 100% autocontida e offline.
"""

import io
import json
import os
import tarfile
import urllib.request

VENDOR_DIR = "workspace/extension/vendor"


def main():
    os.makedirs(VENDOR_DIR, exist_ok=True)
    meta_url = "https://registry.npmjs.org/onnxruntime-web/latest"
    print(f"Consultando versão estável em {meta_url} ...")
    req = urllib.request.Request(meta_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        meta = json.loads(resp.read().decode("utf-8"))

    version = meta["version"]
    tarball_url = meta["dist"]["tarball"]
    print(f"Baixando onnxruntime-web@{version} ({tarball_url}) ...")

    req_tb = urllib.request.Request(tarball_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req_tb, timeout=90) as resp:
        tb_bytes = resp.read()

    keep_files = {
        "ort.all.min.js",
        "ort.wasm.min.js",
        "ort.webgpu.min.js",
        "ort-wasm-simd-threaded.wasm",
        "ort-wasm-simd-threaded.mjs",
        "ort-wasm-simd-threaded.jsep.wasm",
        "ort-wasm-simd-threaded.jsep.mjs",
    }

    extracted = []
    with tarfile.open(fileobj=io.BytesIO(tb_bytes), mode="r:gz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            # extrai todos os arquivos essenciais de package/dist/
            if member.name.startswith("package/dist/"):
                bn = os.path.basename(member.name)
                if bn in keep_files or bn.endswith(".wasm") or bn.endswith(".mjs"):
                    dest = os.path.join(VENDOR_DIR, bn)
                    with tf.extractfile(member) as src_f, open(dest, "wb") as dst_f:
                        dst_f.write(src_f.read())
                    extracted.append((bn, os.path.getsize(dest) / (1024 * 1024)))

    print(f"Extraídos {len(extracted)} arquivos de onnxruntime-web@{version} em {VENDOR_DIR}:")
    for fn, mb in sorted(extracted):
        print(f"  - {fn}: {mb:.2f} MB")


if __name__ == "__main__":
    main()
