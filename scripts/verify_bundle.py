"""验证推理输出 bundle 的基本正确性。

用法：
    python scripts/verify_bundle.py --bundle outputs/predictions/test_concrete_010
"""
from __future__ import annotations
import argparse
import json
import numpy as np
from pathlib import Path
from PIL import Image


def check(name: str, ok: bool, detail: str = "") -> bool:
    status = "OK  " if ok else "FAIL"
    print(f"  [{status}] {name}{': ' + detail if detail else ''}")
    return ok


def verify(bundle_dir: Path) -> None:
    print(f"\n=== 验证 bundle: {bundle_dir} ===\n")
    all_ok = True

    # 1. 文件存在性
    print("-- 文件存在 --")
    required = ["basecolor.png", "normal.png", "roughness.png", "metallic.png", "orm.png", "meta.json"]
    for fname in required:
        exists = (bundle_dir / fname).exists()
        all_ok &= check(fname, exists)

    if not all_ok:
        print("\n有文件缺失，终止检查。")
        return

    # 2. 各图 shape / 值域
    print("\n-- 图像 shape & 值域 --")
    maps = {
        "basecolor": ("RGB",  3, 0.0, 1.0),
        "normal":    ("RGB",  3, 0.0, 1.0),
        "roughness": ("L",    1, 0.0, 1.0),
        "metallic":  ("L",    1, 0.0, 1.0),
        "orm":       ("RGB",  3, 0.0, 1.0),
    }
    arrays = {}
    for fname, (mode, expected_ch, lo, hi) in maps.items():
        img = Image.open(bundle_dir / f"{fname}.png").convert(mode)
        arr = np.array(img).astype(np.float32) / 255.0
        arrays[fname] = arr

        ch = arr.shape[2] if arr.ndim == 3 else 1
        vmin, vmax = float(arr.min()), float(arr.max())
        shape_ok = ch == expected_ch
        range_ok = vmin >= lo - 1e-3 and vmax <= hi + 1e-3
        all_ok &= check(f"{fname:10s}  channels={ch}  min={vmin:.3f}  max={vmax:.3f}",
                        shape_ok and range_ok)

    # 3. ORM 通道分析（重点）
    print("\n-- ORM 通道分析 --")
    orm = arrays["orm"]   # [H, W, 3]，float32 [0,1]
    r_ch = orm[:, :, 0]   # AO
    g_ch = orm[:, :, 1]   # Roughness
    b_ch = orm[:, :, 2]   # Metallic

    r_mean = float(r_ch.mean())
    r_all_white = r_mean > 0.99
    all_ok &= check(f"R(AO) 全白    mean={r_mean:.4f}", r_all_white,
                    "AO 当前置 1，应该全白")

    g_has_variation = float(g_ch.std()) > 0.01
    all_ok &= check(f"G(Roughness) 有变化  std={g_ch.std():.4f}", g_has_variation,
                    "应有明暗变化，不应全黑或全白")

    b_mean = float(b_ch.mean())
    all_ok &= check(f"B(Metallic) 偏低    mean={b_mean:.4f}", b_mean < 0.5,
                    "非金属材质应接近 0")

    # 4. Normal 偏蓝紫检查
    print("\n-- Normal 图检查 --")
    normal = arrays["normal"]   # [H, W, 3]
    b_dominant = float(normal[:, :, 2].mean()) > float(normal[:, :, 0].mean())
    all_ok &= check(f"B 通道均值({normal[:,:,2].mean():.3f}) > R 通道均值({normal[:,:,0].mean():.3f})",
                    b_dominant, "正常法线图 B 通道应偏大（偏蓝紫）")

    # 5. meta.json
    print("\n-- meta.json --")
    meta = json.loads((bundle_dir / "meta.json").read_text(encoding="utf-8"))
    all_ok &= check("meta.json 非空", len(meta) > 0)
    for key in ["model", "checkpoint", "input"]:
        all_ok &= check(f"  字段 '{key}'", key in meta)

    print(f"\n{'✓ 全部通过' if all_ok else '✗ 有项目未通过，见上方 FAIL'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True, help="推理输出目录")
    args = parser.parse_args()
    verify(Path(args.bundle))


if __name__ == "__main__":
    main()
