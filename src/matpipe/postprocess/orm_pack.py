from __future__ import annotations
import torch


def pack_orm(roughness: torch.Tensor, metallic: torch.Tensor) -> torch.Tensor:
    """将 Roughness 和 Metallic 打包成 ORM (R=AO, G=Roughness, B=Metallic)。
    当前 AO 未训练，置全 1。
    """
    if roughness.ndim == 2:
        roughness = roughness.unsqueeze(0)
    if metallic.ndim == 2:
        metallic = metallic.unsqueeze(0)

    _, h, w = roughness.shape
    ao = torch.ones((1, h, w), dtype=roughness.dtype)
    return torch.cat([ao, roughness, metallic], dim=0).clamp(0, 1)
