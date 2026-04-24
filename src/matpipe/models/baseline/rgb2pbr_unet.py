from __future__ import annotations
import torch
import torch.nn as nn


class ConvBlock(nn.Module):
    def __init__(self, in_ch: int, out_ch: int) -> None:
        super().__init__()
        self.block = nn.Sequential(
            nn.Conv2d(in_ch, out_ch, 3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(out_ch, out_ch, 3, padding=1),
            nn.ReLU(inplace=True),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.block(x)

# RGB2PBRUNet 是一个标准 U-Net，把一张 diffuse 图（3 通道）变成 4 张 PBR map
class RGB2PBRUNet(nn.Module):
    def __init__(self, in_channels: int = 3, base_channels: int = 64) -> None:
        super().__init__()
        c = base_channels

        # === 1. Encoder 下采样，提取特征 ===
        # 输入 [B, 3, 512, 512]
        # -> enc1: ConvBlock -> [B, 64,  512, 512] + MaxPool -> [B, 64,  256, 256]
        # -> enc2: ConvBlock -> [B, 128, 256, 256] + MaxPool -> [B, 128, 128, 128]
        # -> enc3: ConvBlock -> [B, 256, 128, 128] + MaxPool -> [B, 256,  64,  64]
        # -> bottleneck      -> [B, 512,  64,  64]
        # 每个 ConvBlock 是 两层 Conv2d + ReLU，逐步扩大通道数、缩小空间分辨率。
        # 图像变小了但 “理解” 更深
        self.enc1 = ConvBlock(in_channels, c)
        self.pool1 = nn.MaxPool2d(2)
        self.enc2 = ConvBlock(c, c * 2)
        self.pool2 = nn.MaxPool2d(2)
        self.enc3 = ConvBlock(c * 2, c * 4)
        self.pool3 = nn.MaxPool2d(2)

        self.bottleneck = ConvBlock(c * 4, c * 8)

        # === 2. Decoder 上采样，恢复分辨率 ===
        # [B, 512, 64, 64]
        # -> up3 + cat(e3) -> dec3 -> [B, 256, 128, 128]
        # -> up2 + cat(e2) -> dec2 -> [B, 128, 256, 256]
        # -> up1 + cat(e1) -> dec1 -> [B,  64, 512, 512]
        # ConvTranspose2d 是反卷积，上采样并融合特征。把分辨率翻倍，然后和 Encoder 对应层的特征 cat (拼接)
        # 再通过 ConvBlock。这个跳跃连接 skip connection 是 U-Net 的核心：
        # 让 decoder 既能看到高层语义，也能看到低层细节。没有它，输出图会很模糊
        self.up3 = nn.ConvTranspose2d(c * 8, c * 4, 2, stride=2)
        self.dec3 = ConvBlock(c * 8, c * 4)
        self.up2 = nn.ConvTranspose2d(c * 4, c * 2, 2, stride=2)
        self.dec2 = ConvBlock(c * 4, c * 2)
        self.up1 = nn.ConvTranspose2d(c * 2, c, 2, stride=2)
        self.dec1 = ConvBlock(c * 2, c)

        self.basecolor_head = nn.Conv2d(c, 3, 1)
        self.normal_head    = nn.Conv2d(c, 3, 1)
        self.roughness_head = nn.Conv2d(c, 1, 1)
        self.metallic_head  = nn.Conv2d(c, 1, 1)

    def forward(self, x: torch.Tensor) -> dict[str, torch.Tensor]:
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool1(e1))
        e3 = self.enc3(self.pool2(e2))
        b  = self.bottleneck(self.pool3(e3))

        d3 = self.dec3(torch.cat([self.up3(b),  e3], dim=1))
        d2 = self.dec2(torch.cat([self.up2(d3), e2], dim=1))
        d1 = self.dec1(torch.cat([self.up1(d2), e1], dim=1))

        return {
            "basecolor": torch.sigmoid(self.basecolor_head(d1)), # [B, 3, 512, 512] 值域 [0, 1]
            "normal":    torch.tanh(self.normal_head(d1)),       # [B, 3, 512, 512] 值域 [-1,1]，推理时再归一化
            "roughness": torch.sigmoid(self.roughness_head(d1)), # [B, 1, 512, 512] 值域 [0, 1]
            "metallic":  torch.sigmoid(self.metallic_head(d1)),  # [B, 1, 512, 512] 值域 [0, 1]
        }
