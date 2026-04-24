from __future__ import annotations

import argparse
import csv
from pathlib import Path


def _read_metrics(csv_path: Path) -> dict[str, list[float]]:
    """读取训练指标 CSV，返回按列聚合后的数值序列。"""
    with csv_path.open("r", encoding="utf-8", newline="") as metrics_file:
        reader = csv.DictReader(metrics_file)
        fieldnames = reader.fieldnames
        if fieldnames is None:
            raise ValueError(f"CSV 缺少表头: {csv_path}")

        series: dict[str, list[float]] = {name: [] for name in fieldnames}
        for row in reader:
            for name in fieldnames:
                value = row.get(name, "")
                if value == "":
                    continue
                series[name].append(float(value))
    return series


def _plot_total_loss(series: dict[str, list[float]], output_path: Path) -> None:
    """绘制 train/val 总损失曲线。"""
    import matplotlib.pyplot as plt

    epochs = series["epoch"]
    plt.figure(figsize=(9, 5))
    plt.plot(epochs, series["train_total"], label="train_total", linewidth=2.0)
    plt.plot(epochs, series["val_total"], label="val_total", linewidth=2.0)
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.title("Total Loss Curve")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def _plot_val_per_map_loss(series: dict[str, list[float]], output_path: Path) -> None:
    """绘制验证集分项损失曲线，用于判断各 map 收敛与权重均衡性。"""
    import matplotlib.pyplot as plt

    epochs = series["epoch"]
    candidate_keys = [
        "val_basecolor_l1",
        "val_normal_l1",
        "val_normal_cosine",
        "val_normal_total",
        "val_roughness_l1",
        "val_metallic_l1",
        "val_metallic_bce",
    ]
    val_keys = [k for k in candidate_keys if k in series]
    plt.figure(figsize=(10, 6))
    for key in val_keys:
        plt.plot(epochs, series[key], label=key, linewidth=1.8)
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.title("Validation Per-map Loss Curves")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="训练输出的 metrics.csv 路径")
    parser.add_argument("--out-dir", default=None, help="曲线图输出目录，默认与 csv 同目录")
    args = parser.parse_args()

    metrics_csv_path = Path(args.csv).resolve()
    if not metrics_csv_path.exists():
        raise FileNotFoundError(f"找不到 metrics.csv: {metrics_csv_path}")

    if args.out_dir is None:
        output_dir = metrics_csv_path.parent
    else:
        output_dir = Path(args.out_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    metrics_series = _read_metrics(metrics_csv_path)
    required_columns = {
        "epoch",
        "train_total",
        "val_total",
        "val_basecolor_l1",
        "val_normal_l1",
        "val_normal_cosine",
        "val_normal_total",
        "val_roughness_l1",
        "val_metallic_l1",
    }
    missing_columns = sorted(required_columns - set(metrics_series.keys()))
    if missing_columns:
        missing_text = ", ".join(missing_columns)
        raise ValueError(f"metrics.csv 缺少必要列: {missing_text}")

    total_curve_path = output_dir / "loss_total.png"
    per_map_curve_path = output_dir / "loss_per_map_val.png"
    _plot_total_loss(metrics_series, total_curve_path)
    _plot_val_per_map_loss(metrics_series, per_map_curve_path)
    print(f"[OK] Saved total curve: {total_curve_path}")
    print(f"[OK] Saved per-map curve: {per_map_curve_path}")


if __name__ == "__main__":
    main()
