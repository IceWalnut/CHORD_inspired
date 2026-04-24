"""扫描 MatSynth 本地目录，生成 data/manifests/materials.jsonl 和 split 文件。

convert_matsynth_parquet.py 输出的目录结构：
    <root>/<split>/<category>/<name>/
        diffuse.png  basecolor.png  normal.png  roughness.png  metallic.png
        metadata.json

material_id 格式：<split>/<category>/<name>（与目录结构一一对应）

用法：
    python scripts/build_manifest.py
    python scripts/build_manifest.py --root ./data/raw/matsynth --out ./data/manifests/materials.jsonl --make-splits
"""
from __future__ import annotations
import argparse
import json
import math
import random
from pathlib import Path

from matpipe.data.manifest import write_jsonl

MAP_NAMES = {
    "diffuse":   ["diffuse.png"],
    "basecolor": ["basecolor.png"],
    "normal":    ["normal.png"],
    "roughness": ["roughness.png"],
    "metallic":  ["metallic.png"],
}


def _find_map(mat_dir: Path, candidates: list[str]) -> str | None:
    for name in candidates:
        p = mat_dir / name
        if p.exists():
            return str(p)
    return None


def build_manifest(root: Path) -> list[dict]:
    """扫描 root/<split>/<category>/<name>/ 三层结构，返回 manifest 记录列表。"""
    records = []
    for split_dir in sorted(root.iterdir()):
        if not split_dir.is_dir():
            continue
        split_name = split_dir.name
        for category_dir in sorted(split_dir.iterdir()):
            if not category_dir.is_dir():
                continue
            for mat_dir in sorted(category_dir.iterdir()):
                if not mat_dir.is_dir():
                    continue

                paths: dict[str, str | None] = {
                    k: _find_map(mat_dir, v) for k, v in MAP_NAMES.items()
                }
                missing = [k for k, v in paths.items() if v is None]
                if missing:
                    print(f"[skip] {mat_dir}: missing {missing}")
                    continue

                meta_path = mat_dir / "metadata.json"
                if meta_path.exists():
                    raw = meta_path.read_text(encoding="utf-8")
                    raw = raw.replace(": NaN", ": null").replace(":NaN", ":null")
                    meta = json.loads(raw)
                else:
                    meta = {}

                physical_size = meta.get("physical_size", None)
                if isinstance(physical_size, float) and (math.isnan(physical_size) or math.isinf(physical_size)):
                    physical_size = None

                material_id = f"{split_name}/{category_dir.name}/{mat_dir.name}"
                records.append({
                    "material_id":   material_id,
                    "split":         split_name,
                    "paths":         paths,
                    "license":       meta.get("license", "unknown"),
                    "source":        meta.get("source", "unknown"),
                    "category":      meta.get("category", category_dir.name),
                    "physical_size": physical_size,
                    "tags":          meta.get("tags", []),
                })

    return records


def write_splits(
    records: list[dict],
    splits_dir: Path,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> None:
    """生成 train.txt / val.txt。

    优先用 parquet 原生 split 字段：
    - split=="train" 的材质全部进 train.txt
    - split=="test"  的材质全部进 val.txt
    如果只有一种 split，则按 val_ratio 随机划分。
    """
    train_ids = [r["material_id"] for r in records if r["split"] == "train"]
    val_ids   = [r["material_id"] for r in records if r["split"] == "test"]

    if train_ids and val_ids:
        print(f"[split] 使用 parquet 原生 split：train={len(train_ids)}  val={len(val_ids)}")
    else:
        all_ids = [r["material_id"] for r in records]
        rng = random.Random(seed)
        rng.shuffle(all_ids)
        n_val = max(1, int(len(all_ids) * val_ratio))
        val_ids   = all_ids[:n_val]
        train_ids = all_ids[n_val:]
        print(f"[split] 随机划分（val_ratio={val_ratio}）：train={len(train_ids)}  val={len(val_ids)}")

    splits_dir.mkdir(parents=True, exist_ok=True)
    (splits_dir / "train.txt").write_text("\n".join(train_ids), encoding="utf-8")
    (splits_dir / "val.txt").write_text("\n".join(val_ids),   encoding="utf-8")
    print(f"[split] 写入 {splits_dir / 'train.txt'}")
    print(f"[split] 写入 {splits_dir / 'val.txt'}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build MatSynth manifest")
    parser.add_argument("--root",        default="./data/raw/matsynth",           help="MatSynth 本地数据根目录")
    parser.add_argument("--out",         default="./data/manifests/materials.jsonl")
    parser.add_argument("--make-splits", action="store_true",                     help="同时生成 data/splits/train.txt 和 val.txt")
    parser.add_argument("--splits-dir",  default="./data/splits")
    parser.add_argument("--val-ratio",   type=float, default=0.15,                help="无原生 test split 时随机划分的 val 比例")
    parser.add_argument("--seed",        type=int,   default=42)
    args = parser.parse_args()

    records = build_manifest(Path(args.root))
    write_jsonl(records, args.out)
    print(f"[manifest] 写入 {len(records)} 条 -> {args.out}")

    if args.make_splits:
        write_splits(records, Path(args.splits_dir), args.val_ratio, args.seed)


if __name__ == "__main__":
    main()

