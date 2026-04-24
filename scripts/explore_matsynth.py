from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

from datasets import load_dataset

OUT_DIR = Path(__file__).parent.parent / "outputs" / "reports"
OUT_DIR.mkdir(parents=True, exist_ok=True)

META_KEYS = ["license", "category", "physical_size", "source", "tags", "origin", "name"]

# 用 features 读 schema，不下载任何图片数据
ds = load_dataset("gvecchio/MatSynth", split="train", streaming=True)
features = ds.features


def describe_feature(feat) -> dict:
    """将 datasets Feature 类型转成可序列化的 dict。"""
    type_name = type(feat).__name__
    if type_name == "Image":
        return {"type": "Image"}
    if type_name == "Value":
        return {"type": "Value", "dtype": feat.dtype}
    if type_name == "Sequence":
        return {"type": "Sequence", "feature": describe_feature(feat.feature)}
    if type_name == "ClassLabel":
        return {"type": "ClassLabel", "names": feat.names}
    if hasattr(feat, "feature"):
        return {"type": type_name, "feature": describe_feature(feat.feature)}
    return {"type": type_name}


all_fields = {k: describe_feature(v) for k, v in features.items()}
image_fields = {k: v for k, v in all_fields.items() if v["type"] == "Image"}
meta_fields  = {k: all_fields.get(k) for k in META_KEYS}

# 单独拉一条样本，只取非图像字段，探查 metadata dict 的内部结构
print("正在拉取一条样本以探查 metadata 内部结构（只取非图像字段）...")
ds_meta_only = ds.remove_columns(list(image_fields.keys()))
sample = next(iter(ds_meta_only))

metadata_content: dict = {}
if "metadata" in sample and isinstance(sample["metadata"], dict):
    metadata_content = {
        k: v for k, v in sample["metadata"].items()
        if not hasattr(v, "size")  # 跳过 PIL Image
    }

sample_non_image = {
    k: v for k, v in sample.items()
    if k != "metadata" and not hasattr(v, "size")
}

report = {
    "generated_at": datetime.now().isoformat(),
    "dataset": "gvecchio/MatSynth",
    "split": "train",
    "total_fields": len(all_fields),
    "all_fields": all_fields,
    "image_fields": image_fields,
    "meta_fields": meta_fields,
    "metadata_dict_content": metadata_content,
    "sample_non_image_values": sample_non_image,
    "notes": {
        "missing_top_level_meta_keys": [k for k in META_KEYS if k not in features],
        "image_field_names": list(image_fields.keys()),
        "rgb_field_exists": "rgb" in features,
        "suggested_rgb_input": "diffuse" if "diffuse" in features else "basecolor",
    },
}

out_path = OUT_DIR / "matsynth_fields.json"
out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"报告已写入: {out_path}")
