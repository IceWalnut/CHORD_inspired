from __future__ import annotations
from pathlib import Path
from typing import Dict, List

import torch
import torchvision.transforms.functional as TF
from PIL import Image
from torch.utils.data import Dataset

from matpipe.data.manifest import read_jsonl
from matpipe.data.transforms import apply_joint_transforms

# 输出 dict。
# 训练时 batch["diffuse"] 喂给模型，
# batch["basecolor"] / batch["normal"] / batch["roughness"] / batch["metallic"] 作为 ground truth 计算 loss
class RGB2PBRDataset(Dataset):
    def __init__(
        self,
        manifest_path: str,
        split_ids_path: str | None = None,
        image_size: int = 512,
        random_flip: bool = False,
        random_rotate_90: bool = False,
    ) -> None:
        # 读取 manifest 记录
        self.records = read_jsonl(manifest_path)
        # 如果传了 split_ids_path，则只保留 split_ids_path 中的 material_id
        if split_ids_path:
            split_ids = set(Path(split_ids_path).read_text(encoding="utf-8").splitlines())
            self.records = [r for r in self.records if r["material_id"] in split_ids]

        self.image_size = image_size
        self.random_flip = random_flip
        self.random_rotate_90 = random_rotate_90

    def __len__(self) -> int:
        return len(self.records)

    # 加载并对齐 5 张图
    def _load_image(self, path: str, mode: str) -> Image.Image:
        img = Image.open(path)
        if mode == "RGB":
            img = img.convert("RGB")
        elif mode == "L":
            img = img.convert("L")
        # 对齐
        return img.resize((self.image_size, self.image_size), Image.BILINEAR)

    def __getitem__(self, index: int) -> Dict:
        record = self.records[index]
        paths = record["paths"]

        images = {
            "diffuse":   self._load_image(paths["diffuse"],   "RGB"),
            "basecolor": self._load_image(paths["basecolor"], "RGB"),
            "normal":    self._load_image(paths["normal"],    "RGB"),
            "roughness": self._load_image(paths["roughness"], "L"),
            "metallic":  self._load_image(paths["metallic"],  "L"),
        }

        sample = {"record": record, "images": images}

        # 联合几何增强 -> 转 Tensor
        # 反转和旋转时，5 张图使用同一个随机决策，保证空间对齐不被破坏。
        # 比如翻转了 diffuse, normal / roughness /metallic 也同步翻转
        sample = apply_joint_transforms(
            sample,
            random_flip=self.random_flip,
            random_rotate_90=self.random_rotate_90,
        )

        imgs = sample["images"]
        # TF.to_tensor 将 PIL Image 转成 [C, H, W] 的 float32 Tensor，值域归一化到 [0, 1]。
        # roughness 和 metallic 是灰度图，所以 shape 是 [1, 512, 512]，其余是 [3, 512, 512]
        return {
            "material_id": record["material_id"],
            "diffuse":   TF.to_tensor(imgs["diffuse"]),
            "basecolor": TF.to_tensor(imgs["basecolor"]),
            "normal":    TF.to_tensor(imgs["normal"]),
            "roughness": TF.to_tensor(imgs["roughness"]),
            "metallic":  TF.to_tensor(imgs["metallic"]),
        }
