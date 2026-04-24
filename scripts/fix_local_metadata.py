"""一次性修复已下载样本的 metadata.json：
- NaN / Infinity → null
- category 数字字符串 → 名称字符串（如 "10" → "stone"）

用法：
    python scripts/fix_local_metadata.py --root ./data/raw/matsynth
运行后重新生成 manifest：
    python scripts/build_manifest.py
"""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path

CATEGORY_NAMES = [
    "ceramic", "concrete", "fabric", "ground", "leather",
    "marble", "metal", "misc", "plaster", "plastic",
    "stone", "terracotta", "wood",
]


def _fix_value(v):
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def _decode_category(raw) -> str:
    if isinstance(raw, int) and 0 <= raw < len(CATEGORY_NAMES):
        return CATEGORY_NAMES[raw]
    if isinstance(raw, str):
        try:
            idx = int(raw)
            if 0 <= idx < len(CATEGORY_NAMES):
                return CATEGORY_NAMES[idx]
        except ValueError:
            pass
        return raw
    return "unknown"


def fix_metadata(path: Path) -> bool:
    # Python json 模块写出的 NaN 需要用 parse_constant 容忍读入
    raw = path.read_text(encoding="utf-8")
    # 把裸 NaN 替换成 null 再解析
    raw_fixed = raw.replace(": NaN", ": null").replace(":NaN", ":null")
    try:
        meta = json.loads(raw_fixed)
    except json.JSONDecodeError as e:
        print(f"  [error] {path}: {e}")
        return False

    meta = {k: _fix_value(v) for k, v in meta.items()}
    if "category" in meta:
        meta["category"] = _decode_category(meta["category"])

    path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default="./data/raw/matsynth")
    args = parser.parse_args()

    root = Path(args.root)
    fixed = 0
    for meta_path in sorted(root.glob("*/metadata.json")):
        ok = fix_metadata(meta_path)
        print(f"  {'OK' if ok else 'FAIL'} {meta_path.parent.name}")
        if ok:
            fixed += 1

    print(f"\n修复完成：{fixed} 个文件")
    print("请重新运行：python scripts/build_manifest.py")


if __name__ == "__main__":
    main()
