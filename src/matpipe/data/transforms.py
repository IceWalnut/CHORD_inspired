from __future__ import annotations
import random
from typing import Dict

import torchvision.transforms.functional as TF


def apply_joint_transforms(
    sample: Dict,
    random_flip: bool = True,
    random_rotate_90: bool = True,
) -> Dict:
    """对 sample["images"] 中所有图像执行联合几何变换，保证多张 map 严格对齐。"""
    images = sample["images"]

    if random_flip and random.random() < 0.5:
        images = {k: TF.hflip(v) for k, v in images.items()}

    if random_rotate_90:
        k = random.choice([0, 1, 2, 3])
        if k > 0:
            images = {name: TF.rotate(img, 90 * k) for name, img in images.items()}

    sample["images"] = images
    return sample
