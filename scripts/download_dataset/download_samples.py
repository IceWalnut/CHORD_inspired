"""从 HuggingFace 流式拉取 MatSynth 样本，存为本地目录结构。

用法：
    # 下载前 20 个样本（debug 用）
    python scripts/download_samples.py --n 20 --out ./data/raw/matsynth

    # 只下载 concrete / wood / stone 类别，最多 50 个
    python scripts/download_samples.py --n 50 --categories concrete wood stone

    # 只下载 CC0 license
    python scripts/download_samples.py --n 50 --license CC0

    # 如果访问 HuggingFace 超时，先设置镜像：
    #   Windows: set HF_ENDPOINT=https://hf-mirror.com
    #   然后再运行脚本

输出结构：
    <out>/<material_name>/
        diffuse.png
        basecolor.png
        normal.png
        roughness.png
        metallic.png
        metadata.json
"""
from __future__ import annotations
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import time

from datasets import load_dataset
from PIL import Image

REQUIRED_MAPS = ["diffuse", "basecolor", "normal", "roughness", "metallic"]

# ClassLabel 索引 → 名称（与 MatSynth features 保持一致）
CATEGORY_NAMES = [
    "ceramic", "concrete", "fabric", "ground", "leather",
    "marble", "metal", "misc", "plaster", "plastic",
    "stone", "terracotta", "wood",
]


def _decode_category(raw) -> str:
    if isinstance(raw, int) and 0 <= raw < len(CATEGORY_NAMES):
        return CATEGORY_NAMES[raw]
    if isinstance(raw, str):
        # 可能是 "10" 这样的数字字符串
        try:
            idx = int(raw)
            if 0 <= idx < len(CATEGORY_NAMES):
                return CATEGORY_NAMES[idx]
        except ValueError:
            pass
        return raw
    return "unknown"


def _sanitize_meta(meta: dict) -> dict:
    """将 NaN/Inf 替换为 None，确保合法 JSON。"""
    result = {}
    for k, v in meta.items():
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            result[k] = None
        else:
            result[k] = v
    return result


def _is_valid_image(path: Path) -> bool:
    """验证图片可被完整读取，避免把截断文件当作可用样本。"""
    try:
        with Image.open(path) as image:
            image.verify()
        return True
    except (OSError, ValueError):
        return False


def _is_complete_sample_dir(material_dir: Path) -> bool:
    """检查目录内是否包含完整可读的 5 张贴图与 metadata。"""
    if not material_dir.exists():
        return False
    if not (material_dir / "metadata.json").is_file():
        return False
    for map_name in REQUIRED_MAPS:
        image_path = material_dir / f"{map_name}.png"
        if not image_path.is_file():
            return False
        if not _is_valid_image(image_path):
            return False
    return True


def save_sample(sample: dict, out_dir: Path, skip_verify_existing: bool = False) -> bool:
    name = sample.get("name") or sample.get("material_id", "unknown")
    mat_dir = out_dir / name
    if skip_verify_existing and mat_dir.exists():
        print(f"  [skip] {name}: 目录已存在（跳过校验）")
        return False
    if _is_complete_sample_dir(mat_dir):
        print(f"  [skip] {name}: 已存在完整样本")
        return False
    if mat_dir.exists():
        # 避免覆盖已有目录，防止训练过程读到被替换中的文件
        print(f"  [skip] {name}: 目录已存在但不完整，请人工检查后再重试")
        return False

    tmp_dir = out_dir / f".{name}.tmp_{os.getpid()}"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir(parents=True, exist_ok=False)

    for map_name in REQUIRED_MAPS:
        img = sample.get(map_name)
        if img is None:
            print(f"  [skip] {name}: 缺少 {map_name}")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return False
        if not isinstance(img, Image.Image):
            print(f"  [skip] {name}: {map_name} 不是 Image 类型")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            return False
        mode = "L" if map_name in ("roughness", "metallic") else "RGB"
        img.convert(mode).save(tmp_dir / f"{map_name}.png")

    meta = _sanitize_meta(sample.get("metadata") or {})
    meta["category"] = _decode_category(sample.get("category"))

    with open(tmp_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    # 下载完成后一次性落盘，训练进程只会看到完整目录
    tmp_dir.replace(mat_dir)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Download MatSynth samples locally")
    parser.add_argument("--n",          type=int, default=20,   help="最多下载多少个样本")
    parser.add_argument("--out",        default="./data/raw/matsynth")
    parser.add_argument("--categories", nargs="*", default=None,
                        help="只下载指定类别，例如 --categories concrete wood stone")
    parser.add_argument("--license",    default=None,
                        help="只下载指定 license，例如 --license CC0")
    parser.add_argument("--stream-retries", type=int, default=8,
                        help="streaming 读取中断后的最大重试次数")
    parser.add_argument("--retry-wait-sec", type=float, default=3.0,
                        help="每次重试前等待秒数")
    parser.add_argument("--skip-verify-existing", action="store_true",
                        help="已存在目录时直接跳过，不做完整性校验（更快）")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    saved = 0
    skipped = 0
    attempt = 0
    while saved < args.n:
        try:
            print(f"加载 MatSynth（streaming 模式）... attempt={attempt + 1}")
            ds = load_dataset("gvecchio/MatSynth", split="train", streaming=True)
            for sample in ds:
                if saved >= args.n:
                    break

                if args.categories:
                    cat = _decode_category(sample.get("category", ""))
                    if cat not in args.categories:
                        continue

                if args.license:
                    meta = sample.get("metadata") or {}
                    if meta.get("license", "") != args.license:
                        continue

                name = sample.get("name", f"mat_{saved:05d}")
                print(f"[{saved + 1}/{args.n}] 保存 {name} ...", end=" ")

                if save_sample(sample, out_dir, skip_verify_existing=args.skip_verify_existing):
                    print("OK")
                    saved += 1
                else:
                    skipped += 1

            # 正常扫完整个流但仍未达到目标，说明筛选条件下样本不足
            if saved < args.n:
                print(f"\n[STOP] 数据流已遍历完，目标 {args.n}，实际保存 {saved}")
            break
        except Exception as exc:
            attempt += 1
            print(f"\n[WARN] streaming 读取失败: {exc}")
            if attempt > args.stream_retries:
                print("[ERROR] 重试次数已用尽，提前退出。")
                break
            print(f"[WARN] {args.retry_wait_sec} 秒后重试（{attempt}/{args.stream_retries}）...")
            time.sleep(args.retry_wait_sec)

    print(f"\n完成：saved={saved}  skipped={skipped}  输出目录={out_dir.resolve()}")


if __name__ == "__main__":
    main()
