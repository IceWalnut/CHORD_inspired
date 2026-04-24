# Python 的一个特性开关。作用是让类型注解延迟求值，常用于
# - 避免前向引用报错
# - 减少类型注解带来的运行期开销
# - 配合类型检查器更方便
from __future__ import annotations
import csv
from pathlib import Path
from typing import Dict

import torch
# tqdm 是一个进度条库，添加进度条和速度显示
from tqdm import tqdm

# normal 贴图相关的余弦loss，用来约束法线方向的一致性
from matpipe.losses.normal import normal_cosine_loss
from matpipe.losses.reconstruction import bce_loss, l1_loss


class Trainer:
    """
    Trainer 训练流程调度器
    Args:
        model: 网络本体
        optimizer: 参数更新器
     - 把 batch 搬到指定设备上 (CPU/GPU)
     - 调用模型做前向推理
     - 计算多个子 loss
     - 把多个子 loss 加权求和成总 loss
     - 在训练阶段反向传播并更新参数
     - 在验证阶段只做前向计算，不更新参数
     - 保存最新和最优模型权重
    """
    def __init__(
        self,
        model: torch.nn.Module,
        optimizer: torch.optim.Optimizer,
        device: str,
        output_dir: str,
        loss_weights: Dict[str, float],
    ) -> None:
        # 模型放到设备上
        self.model = model.to(device)
        # 保存优化器和基础配置
        self.optimizer = optimizer
        self.device = device
        self.output_dir = Path(output_dir)
        # 创建输出目录和 checkpoint 目录
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ckpt_dir = self.output_dir / "checkpoints"
        self.ckpt_dir.mkdir(exist_ok=True)
        # 每个 loss 的权重
        self.loss_weights = loss_weights
        # 最优验证集记录
        self.best_val = float("inf")
        self.loss_names = [
            "basecolor_l1",
            "normal_l1",
            "normal_cosine",
            "roughness_l1",
            "metallic_l1",
            "metallic_bce",
            "total",
        ]
        self.metrics_path = self.output_dir / "metrics.csv"
        self._init_metrics_file()

    
    def _move(self, batch: Dict) -> Dict:
        """
        把一个 batch 搬到设备上

        假设 dataloader 产出的 batch 长这样：
        {
            "diffuse": tensor(...),
            "basesolor": tensor(...),
            "normal": tensor(...),
            "roughness": tensor(...),
            "metallic": tensor(...),
            "name": ["a.png", "b.png"]
        }
        
        """
        return {k: v.to(self.device) if torch.is_tensor(v) else v for k, v in batch.items()}

    def compute_loss(self, pred: Dict, batch: Dict) -> Dict[str, torch.Tensor]:
        losses = {
            "basecolor_l1":  l1_loss(pred["basecolor"], batch["basecolor"]),
            "normal_l1":     l1_loss((pred["normal"] + 1.0) * 0.5, batch["normal"]),
            "normal_cosine": normal_cosine_loss(pred["normal"], batch["normal"]),
            "roughness_l1":  l1_loss(pred["roughness"], batch["roughness"]),
            "metallic_l1":   l1_loss(pred["metallic"],  batch["metallic"]),
            "metallic_bce":  bce_loss(pred["metallic"], batch["metallic"]),
        }
        total = sum(self.loss_weights.get(k, 1.0) * v for k, v in losses.items())
        losses["total"] = total
        return losses

    def _init_metrics_file(self) -> None:
        headers = ["epoch"]
        for stage in ("train", "val"):
            for loss_name in self.loss_names:
                headers.append(f"{stage}_{loss_name}")
        headers.append("val_normal_total")
        with self.metrics_path.open("w", newline="", encoding="utf-8") as metrics_file:
            writer = csv.writer(metrics_file)
            writer.writerow(headers)

    def _average_epoch_loss(self, meter: Dict[str, float], loader_len: int) -> Dict[str, float]:
        divisor = max(loader_len, 1)
        return {loss_name: meter[loss_name] / divisor for loss_name in self.loss_names}

    def _append_metrics_row(
        self,
        epoch_index: int,
        train_metrics: Dict[str, float],
        val_metrics: Dict[str, float],
    ) -> None:
        row = [epoch_index]
        for loss_name in self.loss_names:
            row.append(train_metrics[loss_name])
        for loss_name in self.loss_names:
            row.append(val_metrics[loss_name])
        row.append(val_metrics["normal_l1"] + val_metrics["normal_cosine"])
        with self.metrics_path.open("a", newline="", encoding="utf-8") as metrics_file:
            writer = csv.writer(metrics_file)
            writer.writerow(row)

    def train_one_epoch(self, loader) -> Dict[str, float]:
        """
        训练一轮
        Args:
            - loader: 训练集 dataloader

        Output:
            平均训练损失
        """

        # 让模型中的这些模块进入训练状态：
        # - Dropout 生效
        # - BatchNorm 使用当前 batch 的统计量
        self.model.train()
        meter = {loss_name: 0.0 for loss_name in self.loss_names}
        for batch in tqdm(loader, desc="train", leave=False):
            batch = self._move(batch)
            loss_dict = self.compute_loss(self.model(batch["diffuse"]), batch)
            self.optimizer.zero_grad()
            loss_dict["total"].backward()
            self.optimizer.step()
            for loss_name in self.loss_names:
                meter[loss_name] += float(loss_dict[loss_name].item())
        return self._average_epoch_loss(meter, len(loader))

    @torch.no_grad()
    def validate(self, loader) -> Dict[str, float]:
        self.model.eval()
        meter = {loss_name: 0.0 for loss_name in self.loss_names}
        for batch in tqdm(loader, desc="val", leave=False):
            batch = self._move(batch)
            loss_dict = self.compute_loss(self.model(batch["diffuse"]), batch)
            for loss_name in self.loss_names:
                meter[loss_name] += float(loss_dict[loss_name].item())
        return self._average_epoch_loss(meter, len(loader))

    def save_checkpoint(self, name: str) -> None:
        torch.save(self.model.state_dict(), self.ckpt_dir / name)

    def fit(self, train_loader, val_loader, epochs: int) -> None:
        for epoch in range(epochs):
            train_metrics = self.train_one_epoch(train_loader)
            val_metrics = self.validate(val_loader)
            train_loss = train_metrics["total"]
            val_loss = val_metrics["total"]
            print(f"[Epoch {epoch + 1:03d}] train={train_loss:.4f}  val={val_loss:.4f}")
            self._append_metrics_row(epoch + 1, train_metrics, val_metrics)
            self.save_checkpoint("last.pt")
            if val_loss < self.best_val:
                self.best_val = val_loss
                self.save_checkpoint("best.pt")
