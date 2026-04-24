from __future__ import annotations
from typing import Dict

import torch
import torchvision.transforms.functional as TF
from PIL import Image

from matpipe.postprocess.orm_pack import pack_orm


@torch.no_grad()
def predict_from_rgb(
    model: torch.nn.Module,
    image_path: str,
    device: str = "cuda",
) -> Dict[str, torch.Tensor]:
    image = Image.open(image_path).convert("RGB")
    x = TF.to_tensor(image).unsqueeze(0).to(device)

    model = model.to(device).eval()
    pred = model(x)

    basecolor = pred["basecolor"][0].cpu().clamp(0, 1)

    normal = pred["normal"][0].cpu()
    normal = normal / (torch.norm(normal, dim=0, keepdim=True) + 1e-6)
    normal = ((normal + 1.0) * 0.5).clamp(0, 1)

    roughness = pred["roughness"][0].cpu().clamp(0, 1)
    metallic  = pred["metallic"][0].cpu().clamp(0, 1)
    orm       = pack_orm(roughness, metallic)

    return {
        "basecolor": basecolor,
        "normal":    normal,
        "roughness": roughness,
        "metallic":  metallic,
        "orm":       orm,
    }
