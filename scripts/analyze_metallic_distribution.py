"""分析本地 MatSynth 数据集中 metallic 贴图的像素值分布。

用法：
    python scripts/analyze_metallic_distribution.py --data-dir data/raw/matsynth
    python scripts/analyze_metallic_distribution.py --data-dir data/raw/matsynth --plot
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def collect_metallic_values(data_dir: Path) -> np.ndarray:
    """递归扫描 data_dir，读取所有 metallic.png 的像素值，返回展平后的 float32 数组。"""
    paths = sorted(data_dir.rglob("metallic.png"))
    if not paths:
        raise FileNotFoundError(f"在 {data_dir} 下未找到任何 metallic.png")

    print(f"[INFO] 找到 {len(paths)} 个 metallic.png，开始读取...")
    buckets: list[np.ndarray] = []
    for p in paths:
        arr = np.array(Image.open(p).convert("L"), dtype=np.float32) / 255.0
        buckets.append(arr.ravel())

    return np.concatenate(buckets)


def print_stats(vals: np.ndarray) -> None:
    low   = (vals < 0.1).mean()
    high  = (vals > 0.9).mean()
    mid   = ((vals >= 0.1) & (vals <= 0.9)).mean()

    print()
    print("=== Metallic 像素值分布 ===")
    print(f"  样本像素数  : {len(vals):,}")
    print(f"  mean        : {vals.mean():.4f}")
    print(f"  std         : {vals.std():.4f}")
    print(f"  median      : {np.median(vals):.4f}")
    print()
    print(f"  近零端  (<0.1) : {low:.1%}")
    print(f"  中间值 (0.1~0.9): {mid:.1%}")
    print(f"  近一端  (>0.9) : {high:.1%}")
    print()

    bimodal_ratio = low + high
    if bimodal_ratio >= 0.90:
        verdict = "双峰分布明显（≥90% 集中在两端），metallic_bce 有意义，建议权重 0.3~0.5"
    elif bimodal_ratio >= 0.75:
        verdict = "双峰倾向中等（75%~90% 在两端），可以加轻 BCE，权重 ≤ 0.3"
    else:
        verdict = "中间值比例偏高，BCE 会干扰收敛，建议不加或权重设为 0"

    print(f"  结论: {verdict}")
    print()


def plot_histogram(vals: np.ndarray, output_path: Path) -> None:
    import matplotlib.pyplot as plt

    plt.figure(figsize=(9, 4))
    plt.hist(vals, bins=100, range=(0.0, 1.0), color="steelblue", edgecolor="none", alpha=0.85)
    plt.axvline(0.1, color="red",    linestyle="--", linewidth=1.2, label="0.1 threshold")
    plt.axvline(0.9, color="orange", linestyle="--", linewidth=1.2, label="0.9 threshold")
    plt.xlabel("Metallic value")
    plt.ylabel("Pixel count")
    plt.title("MatSynth — Metallic pixel distribution")
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    print(f"[OK] 直方图已保存: {output_path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="data/raw/matsynth", help="本地 matsynth 目录")
    parser.add_argument("--plot", action="store_true", help="同时输出分布直方图")
    parser.add_argument("--out-dir", default=None, help="直方图保存目录，默认与 --data-dir 同级")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    vals = collect_metallic_values(data_dir)
    print_stats(vals)

    if args.plot:
        out_dir = Path(args.out_dir) if args.out_dir else data_dir.parent / "analysis"
        out_dir.mkdir(parents=True, exist_ok=True)
        plot_histogram(vals, out_dir / "metallic_distribution.png")


if __name__ == "__main__":
    main()
