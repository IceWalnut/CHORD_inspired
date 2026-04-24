"""把本地 MatSynth parquet 分片转换成目录化数据集。

目标输出结构：
    <out_dir>/<split>/<category>/<name>/
        diffuse.png
        basecolor.png
        normal.png
        roughness.png
        metallic.png
        metadata.json

默认只导出当前训练管线需要的 5 张贴图。
如果需要保留官方脚本里的更多通道，可以加 `--all-maps`。

示例：
    .\\.venv\\Scripts\\python.exe scripts\\download_dataset\\convert_matsynth_parquet.py \
        --parquet-dir E:\\Data\\MatSynth --out-dir E:\\Workspace\\Python\\CHORD_inspired\\data\\raw\\matsynth
"""
from __future__ import annotations

import argparse
import json
import math
import os
from io import BytesIO
from pathlib import Path
import shutil
from typing import Any

import pyarrow.parquet as pq
from PIL import Image


CATEGORY_NAMES = [
    "ceramic", "concrete", "fabric", "ground", "leather",
    "marble", "metal", "misc", "plaster", "plastic",
    "stone", "terracotta", "wood",
]

DEFAULT_REQUIRED_MAPS = ["diffuse", "basecolor", "normal", "roughness", "metallic"]
DEFAULT_ALL_MAPS = [
    "basecolor",
    "diffuse",
    "displacement",
    "specular",
    "height",
    "metallic",
    "normal",
    "opacity",
    "roughness",
    "blend_mask",
]
OPTIONAL_MAPS = {"blend_mask"}
DEFAULT_BATCH_SIZE = 64


def _decode_category(raw) -> str:
    """把 parquet 行里的 category 字段（整数索引或字符串）统一转成名称字符串。"""
    if isinstance(raw, int) and 0 <= raw < len(CATEGORY_NAMES):
        return CATEGORY_NAMES[raw]
    if isinstance(raw, str):
        try:
            idx = int(raw)
            if 0 <= idx < len(CATEGORY_NAMES):
                return CATEGORY_NAMES[idx]
        except ValueError:
            pass
        return raw.lower()
    return "unknown"


def _normalize_split_name(parquet_path: Path) -> str:
    """从文件名推导 split 名称。"""
    stem = parquet_path.stem
    if "-" in stem:
        return stem.split("-", 1)[0]
    return "unknown"


def _json_safe(value: Any) -> Any:
    """把任意值递归转换为可 JSON 序列化的形式。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    return str(value)


def _decode_image(value: Any) -> Image.Image | None:
    """把 parquet 单元格中的图像值解码成 PIL Image。"""
    if value is None:
        return None
    if isinstance(value, Image.Image):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return Image.open(BytesIO(bytes(value)))
    if isinstance(value, dict):
        raw_bytes = value.get("bytes")
        raw_path = value.get("path")
        if raw_bytes is not None:
            return Image.open(BytesIO(raw_bytes))
        if raw_path:
            return Image.open(raw_path)
    raise TypeError(f"不支持的图像值类型: {type(value)!r}")


def _candidate_output_dirs(out_dir: Path, split_name: str, category: str, material_name: str) -> list[Path]:
    """生成候选输出目录，用于检查是否已完整导出。"""
    base_dir = out_dir / split_name / category / material_name
    return [base_dir]


def _is_export_complete(output_dir: Path, required_maps: list[str]) -> bool:
    """判断一个材质目录是否已经完整导出。"""
    if not output_dir.is_dir():
        return False
    metadata_path = output_dir / "metadata.json"
    if not metadata_path.is_file():
        return False
    for map_name in required_maps:
        image_path = output_dir / f"{map_name}.png"
        if not image_path.is_file():
            return False
    return True


def _write_sample(
    row: dict[str, Any],
    output_dir: Path,
    image_fields: list[str],
    required_fields: list[str],
    split_name: str,
    source_file: str,
    row_index: int,
    skip_existing: bool,
) -> bool:
    """把单条 parquet 记录写成一个材质目录。"""
    raw_metadata = row.get("metadata") or {}
    raw_cat = raw_metadata.get("category") or row.get("category") or "unknown"
    category = _decode_category(raw_cat)
    material_name = row.get("name") or f"{split_name}_{row_index:08d}"
    material_dir = output_dir / split_name / str(category) / str(material_name)

    if skip_existing and _is_export_complete(material_dir, required_fields):
        print(f"[skip] {material_dir}")
        return False

    if material_dir.exists():
        if _is_export_complete(material_dir, required_fields):
            print(f"[skip] {material_dir}")
            return False
        print(f"[warn] 不完整目录，清理后重新导出: {material_dir}")
        shutil.rmtree(material_dir, ignore_errors=True)

    material_dir.mkdir(parents=True, exist_ok=True)
    try:
        for field_name in image_fields:
            image_value = row.get(field_name)
            if image_value is None:
                if field_name in OPTIONAL_MAPS:
                    continue
                print(f"[skip] {material_name}: 缺少 {field_name}")
                shutil.rmtree(material_dir, ignore_errors=True)
                return False

            try:
                image = _decode_image(image_value)
            except Exception as exc:  # noqa: BLE001
                print(f"[skip] {material_name}: 解码 {field_name} 失败: {exc}")
                shutil.rmtree(material_dir, ignore_errors=True)
                return False

            if image is None:
                if field_name in OPTIONAL_MAPS:
                    continue
                print(f"[skip] {material_name}: {field_name} 为空")
                shutil.rmtree(material_dir, ignore_errors=True)
                return False

            image.save(material_dir / f"{field_name}.png")

        metadata = _json_safe(raw_metadata)
        if isinstance(metadata, dict):
            metadata["name"] = str(material_name)
            metadata["category"] = str(category)
            metadata["split"] = split_name
            metadata["source_parquet"] = source_file
            metadata["source_row_index"] = row_index

        with (material_dir / "metadata.json").open("w", encoding="utf-8") as metadata_file:
            json.dump(metadata, metadata_file, ensure_ascii=False, indent=2)

    except Exception as exc:  # noqa: BLE001
        print(f"[skip] {material_name}: 写入失败: {exc}")
        shutil.rmtree(material_dir, ignore_errors=True)
        return False

    return True


def _discover_parquet_files(parquet_root: Path) -> list[Path]:
    """收集需要转换的 parquet 文件。"""
    if parquet_root.is_file():
        return [parquet_root]
    return sorted(parquet_root.rglob("*.parquet"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Convert MatSynth parquet shards to folder dataset.")
    parser.add_argument("--parquet-dir", required=True, help="本地 parquet 根目录或单个 parquet 文件")
    parser.add_argument("--out-dir", default=r"./data/raw/matsynth", help="输出目录")
    parser.add_argument(
        "--all-maps",
        action="store_true",
        help="保存官方脚本里全部贴图，否则只保存当前训练管线需要的 5 张图",
    )
    parser.add_argument(
        "--categories",
        nargs="*",
        default=None,
        help=(
            "只转换指定类别，不填则转换全部。"
            f"可选值：{', '.join(CATEGORY_NAMES)}"
        ),
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="如果目标目录已经完整导出，则直接跳过",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="每次从 parquet 读取多少行，默认 64",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="最多导出多少条材质后停止，不填则不限制",
    )
    args = parser.parse_args()

    parquet_root = Path(args.parquet_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    image_fields = DEFAULT_ALL_MAPS if args.all_maps else DEFAULT_REQUIRED_MAPS
    required_fields = DEFAULT_REQUIRED_MAPS
    category_filter: set[str] | None = set(args.categories) if args.categories else None
    limit: int | None = args.limit

    parquet_files = _discover_parquet_files(parquet_root)
    if not parquet_files:
        raise FileNotFoundError(f"未找到 parquet 文件: {parquet_root}")

    total_rows = 0
    exported_rows = 0
    skipped_rows = 0
    limit_reached = False

    for parquet_path in parquet_files:
        if limit_reached:
            break
        split_name = _normalize_split_name(parquet_path)
        print(f"[INFO] 读取 {parquet_path}")
        parquet_file = pq.ParquetFile(parquet_path)
        columns = list(dict.fromkeys(["name", "metadata", "category"] + image_fields))

        for batch_index, record_batch in enumerate(
            parquet_file.iter_batches(batch_size=args.batch_size, columns=columns)
        ):
            if limit_reached:
                break
            rows = record_batch.to_pylist()
            for row_index, row in enumerate(rows):
                total_rows += 1
                if category_filter is not None:
                    raw_cat = (row.get("metadata") or {}).get("category") or row.get("category")
                    if _decode_category(raw_cat) not in category_filter:
                        skipped_rows += 1
                        continue
                source_file = str(parquet_path)
                wrote = _write_sample(
                    row=row,
                    output_dir=out_dir,
                    image_fields=image_fields,
                    required_fields=required_fields,
                    split_name=split_name,
                    source_file=source_file,
                    row_index=batch_index * args.batch_size + row_index,
                    skip_existing=args.skip_existing,
                )
                if wrote:
                    exported_rows += 1
                    if limit is not None and exported_rows >= limit:
                        limit_reached = True
                        break
                else:
                    skipped_rows += 1

    print(
        f"[DONE] total={total_rows} exported={exported_rows} skipped={skipped_rows} "
        f"out={out_dir.resolve()}"
    )


if __name__ == "__main__":
    main()
