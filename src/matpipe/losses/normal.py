from __future__ import annotations
import torch


def normalize_normal_map(x: torch.Tensor, eps: float = 1e-6) -> torch.Tensor:
    return x / (torch.norm(x, dim=1, keepdim=True) + eps)


def normal_cosine_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    """
    pred:   tanh 输出，范围 [-1, 1]
    target: PNG 读入的 [0, 1]，内部先映射到 [-1, 1]
    """
    pred_n   = normalize_normal_map(pred)
    target_n = normalize_normal_map(target * 2.0 - 1.0)
    cosine   = (pred_n * target_n).sum(dim=1, keepdim=True)
    return (1.0 - cosine).mean()
