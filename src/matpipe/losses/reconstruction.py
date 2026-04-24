from __future__ import annotations
import torch
import torch.nn.functional as F


def l1_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    return F.l1_loss(pred, target)


def bce_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    """Binary cross-entropy，用于鼓励 metallic 预测值向 0/1 靠拢。
    pred 和 target 均应在 [0, 1]。
    """
    return F.binary_cross_entropy(pred, target)
