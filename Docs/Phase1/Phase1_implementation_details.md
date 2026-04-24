**先在最短时间内跑通这一条链：**

**MatSynth 数据样本 → RGB2PBR baseline 训练 → 单张图推理 → 导出 maps → 生成 UE 导入脚本**

也就是说，先不追求优雅，不追求 full CHORD，只追求**最小闭环可运行**。

------

# 一、第一批先创建哪些文件

我建议你第一批只建这 18 个文件，够了。

```
material-pipeline/
├─ pyproject.toml
├─ README.md
├─ configs/
│  ├─ dataset/matsynth_rgb2pbr.yaml
│  ├─ model/baseline_unet.yaml
│  ├─ train/baseline_debug.yaml
│  └─ infer/rgb2pbr.yaml
├─ scripts/
│  ├─ build_manifest.py
│  ├─ train_baseline.py
│  ├─ infer_rgb2pbr.py
│  └─ export_to_ue.py
└─ src/matpipe/
   ├─ __init__.py
   ├─ config/load.py
   ├─ data/manifest.py
   ├─ data/dataset_rgb2pbr.py
   ├─ data/transforms.py
   ├─ models/baseline/rgb2pbr_unet.py
   ├─ losses/reconstruction.py
   ├─ losses/normal.py
   ├─ training/trainer.py
   ├─ inference/rgb2pbr.py
   ├─ postprocess/orm_pack.py
   ├─ exporters/material_bundle.py
   └─ ue_bridge/ue_python_writer.py
```

这版的原则是：

- **只做 baseline**
- **只支持 RGB → BaseColor / Normal / Roughness / Metallic**
- **先不做 render loss**
- **先不做 chain**
- **先不做 text-to-texture**
- **先不做合规模块的完整实现，只留 manifest 字段**

------

# 二、每个文件先写什么

------

## 1. `pyproject.toml`

先把项目装成包，避免后面 import 一团乱。

建议最小内容：

```
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "matpipe"
version = "0.1.0"
description = "CHORD-inspired material generation pipeline"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
    "torch",
    "torchvision",
    "pyyaml",
    "pillow",
    "numpy",
    "opencv-python",
    "tqdm",
]

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
```

------

## 2. `README.md`

先不用写长篇大论，只写 4 件事：

- 项目目标
- 目录结构
- 怎么 build manifest
- 怎么 train / infer / export

------

## 3. `configs/dataset/matsynth_rgb2pbr.yaml`

这个配置控制数据表示。

建议：

```
dataset:
  root: "./data/raw/matsynth"
  manifest_path: "./data/manifests/materials.jsonl"
  image_size: 512
  crop_size: 512
  random_flip: true
  random_rotate_90: true

  maps:
    input: "rgb"
    targets: ["basecolor", "normal", "roughness", "metallic"]

  conventions:
    normal: "opengl"
    basecolor_color_space: "srgb"
    scalar_color_space: "linear"

  split:
    train: "./data/splits/train.txt"
    val: "./data/splits/val.txt"
```

------

## 4. `configs/model/baseline_unet.yaml`

```
model:
  name: "rgb2pbr_unet"
  in_channels: 3
  base_channels: 64
  out_heads:
    basecolor: 3
    normal: 3
    roughness: 1
    metallic: 1
```

------

## 5. `configs/train/baseline_debug.yaml`

```
train:
  seed: 42
  epochs: 20
  batch_size: 4
  num_workers: 4
  lr: 1e-4
  device: "cuda"
  output_dir: "./outputs/runs/baseline_debug"

loss:
  weights:
    basecolor_l1: 1.0
    normal_l1: 1.0
    normal_cosine: 1.0
    roughness_l1: 1.0
    metallic_l1: 1.0
```

------

## 6. `configs/infer/rgb2pbr.yaml`

```
infer:
  checkpoint: "./outputs/runs/baseline_debug/checkpoints/best.pt"
  device: "cuda"
  output_dir: "./outputs/predictions/default"
  pack_orm: true
  save_png: true
```

------

# 三、脚本层先写哪些

------

## 7. `scripts/build_manifest.py`

这是第一步，不然后面 dataset 没法工作。

### 目标

扫描 MatSynth 数据目录，生成一份 `materials.jsonl`。

### 先支持的字段

每条记录至少包含：

```
{
  "material_id": "mat_000001",
  "paths": {
    "rgb": "...",
    "basecolor": "...",
    "normal": "...",
    "roughness": "...",
    "metallic": "..."
  },
  "license": "CC0",
  "source": "matsynth",
  "category": "wood",
  "physical_size": null
}
```

### 先别做太复杂

第一版只要：

- 能扫描
- 能检查文件是否存在
- 能写 jsonl

------

## 8. `scripts/train_baseline.py`

这是训练入口。

### 主要流程

1. 读 config
2. 建 dataset / dataloader
3. 建 model
4. 建 optimizer
5. 调 trainer.fit()

------

## 9. `scripts/infer_rgb2pbr.py`

### 主要流程

1. 读 checkpoint
2. 加载单张 RGB
3. 推理出 4 张图
4. 后处理
5. 导出 bundle

------

## 10. `scripts/export_to_ue.py`

### 作用

把一个 output bundle 转成一个 `.py` UE 导入脚本，或者直接吐到某个目录供你在 UE 内执行。

第一版不需要直接 remote 控 UE，只需要：

- 生成 `import_material_x.py`
- 指向 basecolor / normal / orm
- 生成材质实例接线代码

------

# 四、核心 Python 文件怎么写

------

## 11. `src/matpipe/config/load.py`

最小版：

```
from __future__ import annotations
import yaml
from pathlib import Path
from typing import Any, Dict


def load_yaml(path: str | Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)
```

后面再补 `merge_configs()`。

------

## 12. `src/matpipe/data/manifest.py`

负责 manifest 的读写。

建议先写两个函数：

```
from __future__ import annotations
import json
from pathlib import Path
from typing import Iterable, Dict, List


def write_jsonl(records: Iterable[Dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: str | Path) -> List[Dict]:
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    return records
```

------

## 13. `src/matpipe/data/transforms.py`

只写安全增强。

```
from __future__ import annotations
import random
from typing import Dict
from PIL import Image
import torchvision.transforms.functional as TF


def apply_joint_transforms(sample: Dict, random_flip: bool = True, random_rotate_90: bool = True) -> Dict:
    images = sample["images"]

    if random_flip and random.random() < 0.5:
        images = {k: TF.hflip(v) for k, v in images.items()}

    if random_rotate_90:
        k = random.choice([0, 1, 2, 3])
        if k > 0:
            angle = 90 * k
            images = {name: TF.rotate(img, angle) for name, img in images.items()}

    sample["images"] = images
    return sample
```

注意这里要对所有 maps **联合变换**，不能各变各的。

------

## 14. `src/matpipe/data/dataset_rgb2pbr.py`

这是 Phase 1 的核心。

### 职责

- 读 manifest
- 过滤出 train / val split
- 加载 RGB + 4 targets
- 做联合增强
- 转 tensor

建议先定义：

```
from __future__ import annotations
from pathlib import Path
from typing import Dict, List

import torch
from torch.utils.data import Dataset
from PIL import Image
import torchvision.transforms.functional as TF

from matpipe.data.manifest import read_jsonl
from matpipe.data.transforms import apply_joint_transforms


class RGB2PBRDataset(Dataset):
    def __init__(
        self,
        manifest_path: str,
        split_ids_path: str | None = None,
        image_size: int = 512,
        random_flip: bool = False,
        random_rotate_90: bool = False,
    ) -> None:
        self.records = read_jsonl(manifest_path)
        if split_ids_path:
            split_ids = set(Path(split_ids_path).read_text(encoding="utf-8").splitlines())
            self.records = [r for r in self.records if r["material_id"] in split_ids]

        self.image_size = image_size
        self.random_flip = random_flip
        self.random_rotate_90 = random_rotate_90

    def __len__(self) -> int:
        return len(self.records)

    def _load_image(self, path: str, mode: str) -> Image.Image:
        img = Image.open(path)
        if mode == "RGB":
            img = img.convert("RGB")
        elif mode == "L":
            img = img.convert("L")
        return img.resize((self.image_size, self.image_size))

    def __getitem__(self, index: int) -> Dict:
        record = self.records[index]
        paths = record["paths"]

        images = {
            "rgb": self._load_image(paths["rgb"], "RGB"),
            "basecolor": self._load_image(paths["basecolor"], "RGB"),
            "normal": self._load_image(paths["normal"], "RGB"),
            "roughness": self._load_image(paths["roughness"], "L"),
            "metallic": self._load_image(paths["metallic"], "L"),
        }

        sample = {"record": record, "images": images}
        sample = apply_joint_transforms(
            sample,
            random_flip=self.random_flip,
            random_rotate_90=self.random_rotate_90,
        )

        images = sample["images"]

        return {
            "material_id": record["material_id"],
            "rgb": TF.to_tensor(images["rgb"]),
            "basecolor": TF.to_tensor(images["basecolor"]),
            "normal": TF.to_tensor(images["normal"]),
            "roughness": TF.to_tensor(images["roughness"]),
            "metallic": TF.to_tensor(images["metallic"]),
        }
```

### 第一版先不做的东西

- patch index cache
- physical size conditioning
- color space explicit conversion
- normal OpenGL/DirectX 转换

先跑起来再说。

------

## 15. `src/matpipe/models/baseline/rgb2pbr_unet.py`

第一版别追求 fancy，做个简单 UNet 就行。

建议接口像这样：

```
from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F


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


class RGB2PBRUNet(nn.Module):
    def __init__(self, in_channels: int = 3, base_channels: int = 64) -> None:
        super().__init__()
        c = base_channels

        self.enc1 = ConvBlock(in_channels, c)
        self.pool1 = nn.MaxPool2d(2)
        self.enc2 = ConvBlock(c, c * 2)
        self.pool2 = nn.MaxPool2d(2)
        self.enc3 = ConvBlock(c * 2, c * 4)
        self.pool3 = nn.MaxPool2d(2)

        self.bottleneck = ConvBlock(c * 4, c * 8)

        self.up3 = nn.ConvTranspose2d(c * 8, c * 4, 2, stride=2)
        self.dec3 = ConvBlock(c * 8, c * 4)
        self.up2 = nn.ConvTranspose2d(c * 4, c * 2, 2, stride=2)
        self.dec2 = ConvBlock(c * 4, c * 2)
        self.up1 = nn.ConvTranspose2d(c * 2, c, 2, stride=2)
        self.dec1 = ConvBlock(c * 2, c)

        self.basecolor_head = nn.Conv2d(c, 3, 1)
        self.normal_head = nn.Conv2d(c, 3, 1)
        self.roughness_head = nn.Conv2d(c, 1, 1)
        self.metallic_head = nn.Conv2d(c, 1, 1)

    def forward(self, x: torch.Tensor) -> dict[str, torch.Tensor]:
        e1 = self.enc1(x)
        e2 = self.enc2(self.pool1(e1))
        e3 = self.enc3(self.pool2(e2))
        b = self.bottleneck(self.pool3(e3))

        d3 = self.up3(b)
        d3 = self.dec3(torch.cat([d3, e3], dim=1))
        d2 = self.up2(d3)
        d2 = self.dec2(torch.cat([d2, e2], dim=1))
        d1 = self.up1(d2)
        d1 = self.dec1(torch.cat([d1, e1], dim=1))

        basecolor = torch.sigmoid(self.basecolor_head(d1))
        normal = torch.tanh(self.normal_head(d1))
        roughness = torch.sigmoid(self.roughness_head(d1))
        metallic = torch.sigmoid(self.metallic_head(d1))

        return {
            "basecolor": basecolor,
            "normal": normal,
            "roughness": roughness,
            "metallic": metallic,
        }
```

### 这里有个小技巧

normal 头别直接 sigmoid，先 `tanh`，后面再 normalize。

------

## 16. `src/matpipe/losses/reconstruction.py`

```
from __future__ import annotations
import torch
import torch.nn.functional as F


def l1_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    return F.l1_loss(pred, target)
```

------

## 17. `src/matpipe/losses/normal.py`

```
from __future__ import annotations
import torch
import torch.nn.functional as F


def normalize_normal_map(x: torch.Tensor, eps: float = 1e-6) -> torch.Tensor:
    return x / (torch.norm(x, dim=1, keepdim=True) + eps)


def normal_cosine_loss(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    pred_n = normalize_normal_map(pred)
    target_n = normalize_normal_map(target * 2.0 - 1.0)
    cosine = (pred_n * target_n).sum(dim=1, keepdim=True)
    return (1.0 - cosine).mean()
```

这里假设 target normal 读进来是 `[0,1]`，所以先映射到 `[-1,1]`。

------

## 18. `src/matpipe/training/trainer.py`

第一版就写一个很朴素的 trainer。

```
from __future__ import annotations
from pathlib import Path
from typing import Dict

import torch
from tqdm import tqdm

from matpipe.losses.reconstruction import l1_loss
from matpipe.losses.normal import normal_cosine_loss


class Trainer:
    def __init__(
        self,
        model,
        optimizer,
        device: str,
        output_dir: str,
        loss_weights: Dict[str, float],
    ) -> None:
        self.model = model.to(device)
        self.optimizer = optimizer
        self.device = device
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.ckpt_dir = self.output_dir / "checkpoints"
        self.ckpt_dir.mkdir(exist_ok=True)

        self.loss_weights = loss_weights
        self.best_val = float("inf")

    def _move(self, batch: Dict) -> Dict:
        return {
            k: v.to(self.device) if torch.is_tensor(v) else v
            for k, v in batch.items()
        }

    def compute_loss(self, pred: Dict, batch: Dict) -> Dict[str, torch.Tensor]:
        losses = {}
        losses["basecolor_l1"] = l1_loss(pred["basecolor"], batch["basecolor"])
        losses["normal_l1"] = l1_loss((pred["normal"] + 1.0) * 0.5, batch["normal"])
        losses["normal_cosine"] = normal_cosine_loss(pred["normal"], batch["normal"])
        losses["roughness_l1"] = l1_loss(pred["roughness"], batch["roughness"])
        losses["metallic_l1"] = l1_loss(pred["metallic"], batch["metallic"])

        total = 0.0
        for name, value in losses.items():
            total = total + self.loss_weights.get(name, 1.0) * value
        losses["total"] = total
        return losses

    def train_one_epoch(self, loader):
        self.model.train()
        meter = 0.0
        for batch in tqdm(loader, desc="train", leave=False):
            batch = self._move(batch)
            pred = self.model(batch["rgb"])
            loss_dict = self.compute_loss(pred, batch)

            self.optimizer.zero_grad()
            loss_dict["total"].backward()
            self.optimizer.step()

            meter += loss_dict["total"].item()
        return meter / max(len(loader), 1)

    @torch.no_grad()
    def validate(self, loader):
        self.model.eval()
        meter = 0.0
        for batch in tqdm(loader, desc="val", leave=False):
            batch = self._move(batch)
            pred = self.model(batch["rgb"])
            loss_dict = self.compute_loss(pred, batch)
            meter += loss_dict["total"].item()
        return meter / max(len(loader), 1)

    def save_checkpoint(self, name: str):
        torch.save(self.model.state_dict(), self.ckpt_dir / name)

    def fit(self, train_loader, val_loader, epochs: int):
        for epoch in range(epochs):
            train_loss = self.train_one_epoch(train_loader)
            val_loss = self.validate(val_loader)

            print(f"[Epoch {epoch+1}] train={train_loss:.4f} val={val_loss:.4f}")
            self.save_checkpoint("last.pt")

            if val_loss < self.best_val:
                self.best_val = val_loss
                self.save_checkpoint("best.pt")
```

------

## 19. `src/matpipe/inference/rgb2pbr.py`

```
from __future__ import annotations
from pathlib import Path
from typing import Dict

import torch
from PIL import Image
import torchvision.transforms.functional as TF

from matpipe.postprocess.orm_pack import pack_orm


@torch.no_grad()
def predict_from_rgb(model, image_path: str, device: str = "cuda") -> Dict:
    image = Image.open(image_path).convert("RGB")
    x = TF.to_tensor(image).unsqueeze(0).to(device)

    model = model.to(device).eval()
    pred = model(x)

    basecolor = pred["basecolor"][0].cpu().clamp(0, 1)
    normal = pred["normal"][0].cpu()
    normal = normal / (torch.norm(normal, dim=0, keepdim=True) + 1e-6)
    normal = ((normal + 1.0) * 0.5).clamp(0, 1)

    roughness = pred["roughness"][0].cpu().clamp(0, 1)
    metallic = pred["metallic"][0].cpu().clamp(0, 1)

    orm = pack_orm(roughness, metallic)

    return {
        "basecolor": basecolor,
        "normal": normal,
        "roughness": roughness,
        "metallic": metallic,
        "orm": orm,
    }
```

------

## 20. `src/matpipe/postprocess/orm_pack.py`

UE 常见是 `R=AO, G=Roughness, B=Metallic`。
 你现在没 AO，就先置 1。

```
from __future__ import annotations
import torch


def pack_orm(roughness: torch.Tensor, metallic: torch.Tensor) -> torch.Tensor:
    if roughness.ndim == 3:
        _, h, w = roughness.shape
    else:
        h, w = roughness.shape

    ao = torch.ones((1, h, w), dtype=roughness.dtype)
    if roughness.ndim == 2:
        roughness = roughness.unsqueeze(0)
    if metallic.ndim == 2:
        metallic = metallic.unsqueeze(0)

    orm = torch.cat([ao, roughness, metallic], dim=0)
    return orm.clamp(0, 1)
```

------

## 21. `src/matpipe/exporters/material_bundle.py`

职责：把推理结果存成目录。

```
from __future__ import annotations
import json
from pathlib import Path

import torch
from PIL import Image
import torchvision.transforms.functional as TF


def save_tensor_image(tensor: torch.Tensor, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image = TF.to_pil_image(tensor)
    image.save(path)


def export_material_bundle(pred: dict, output_dir: str | Path, meta: dict | None = None) -> None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    save_tensor_image(pred["basecolor"], output_dir / "basecolor.png")
    save_tensor_image(pred["normal"], output_dir / "normal.png")
    save_tensor_image(pred["roughness"], output_dir / "roughness.png")
    save_tensor_image(pred["metallic"], output_dir / "metallic.png")
    save_tensor_image(pred["orm"], output_dir / "orm.png")

    with open(output_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta or {}, f, ensure_ascii=False, indent=2)
```

------

## 22. `src/matpipe/ue_bridge/ue_python_writer.py`

这个特别关键，因为它能把你的 AI 项目直接接到 UE 工作流里。

先不要写“直接控制 UE”，只写“生成一个 UE Python 脚本”。

```
from __future__ import annotations
from pathlib import Path


def build_ue_import_script(
    bundle_dir: str,
    destination_path: str = "/Game/AI_Materials/M_Mat_001",
    master_material_path: str = "/Game/Materials/M_MasterPBR_AIGen.M_MasterPBR_AIGen",
) -> str:
    bundle_dir = Path(bundle_dir).as_posix()

    return f'''
import unreal

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
editor_asset_lib = unreal.EditorAssetLibrary

basecolor_path = r"{bundle_dir}/basecolor.png"
normal_path = r"{bundle_dir}/normal.png"
orm_path = r"{bundle_dir}/orm.png"

dest_dir = "{destination_path.rsplit("/", 1)[0]}"
mi_name = "{destination_path.rsplit("/", 1)[1]}"
master_mat = unreal.load_asset("{master_material_path}")

task = unreal.AssetImportTask()
task.destination_path = dest_dir
task.automated = True
task.replace_existing = True
task.save = True

for src in [basecolor_path, normal_path, orm_path]:
    t = unreal.AssetImportTask()
    t.filename = src
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = True
    asset_tools.import_asset_tasks([t])

base_tex = unreal.load_asset(dest_dir + "/basecolor")
normal_tex = unreal.load_asset(dest_dir + "/normal")
orm_tex = unreal.load_asset(dest_dir + "/orm")

factory = unreal.MaterialInstanceConstantFactoryNew()
mi = asset_tools.create_asset(mi_name, dest_dir, unreal.MaterialInstanceConstant, factory)
unreal.MaterialEditingLibrary.set_material_instance_parent(mi, master_mat)

unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "BaseColorTex", base_tex)
unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "NormalTex", normal_tex)
unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "ORMTex", orm_tex)

editor_asset_lib.save_loaded_asset(mi)
print("Import completed:", mi.get_path_name())
'''
```

------

# 五、训练入口脚本骨架

------

## `scripts/train_baseline.py`

```
from __future__ import annotations
import torch
from torch.utils.data import DataLoader

from matpipe.config.load import load_yaml
from matpipe.data.dataset_rgb2pbr import RGB2PBRDataset
from matpipe.models.baseline.rgb2pbr_unet import RGB2PBRUNet
from matpipe.training.trainer import Trainer


def main():
    dataset_cfg = load_yaml("configs/dataset/matsynth_rgb2pbr.yaml")
    model_cfg = load_yaml("configs/model/baseline_unet.yaml")
    train_cfg = load_yaml("configs/train/baseline_debug.yaml")

    train_ds = RGB2PBRDataset(
        manifest_path=dataset_cfg["dataset"]["manifest_path"],
        split_ids_path=dataset_cfg["dataset"]["split"]["train"],
        image_size=dataset_cfg["dataset"]["image_size"],
        random_flip=dataset_cfg["dataset"]["random_flip"],
        random_rotate_90=dataset_cfg["dataset"]["random_rotate_90"],
    )

    val_ds = RGB2PBRDataset(
        manifest_path=dataset_cfg["dataset"]["manifest_path"],
        split_ids_path=dataset_cfg["dataset"]["split"]["val"],
        image_size=dataset_cfg["dataset"]["image_size"],
        random_flip=False,
        random_rotate_90=False,
    )

    train_loader = DataLoader(
        train_ds,
        batch_size=train_cfg["train"]["batch_size"],
        shuffle=True,
        num_workers=train_cfg["train"]["num_workers"],
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=train_cfg["train"]["batch_size"],
        shuffle=False,
        num_workers=train_cfg["train"]["num_workers"],
    )

    model = RGB2PBRUNet(
        in_channels=model_cfg["model"]["in_channels"],
        base_channels=model_cfg["model"]["base_channels"],
    )

    optimizer = torch.optim.Adam(model.parameters(), lr=train_cfg["train"]["lr"])

    trainer = Trainer(
        model=model,
        optimizer=optimizer,
        device=train_cfg["train"]["device"],
        output_dir=train_cfg["train"]["output_dir"],
        loss_weights=train_cfg["loss"]["weights"],
    )

    trainer.fit(train_loader, val_loader, train_cfg["train"]["epochs"])


if __name__ == "__main__":
    main()
```

------

# 六、推理入口脚本骨架

------

## `scripts/infer_rgb2pbr.py`

```
from __future__ import annotations
import argparse
import torch

from matpipe.config.load import load_yaml
from matpipe.models.baseline.rgb2pbr_unet import RGB2PBRUNet
from matpipe.inference.rgb2pbr import predict_from_rgb
from matpipe.exporters.material_bundle import export_material_bundle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Input RGB image path")
    parser.add_argument("--output", required=True, help="Output bundle directory")
    args = parser.parse_args()

    infer_cfg = load_yaml("configs/infer/rgb2pbr.yaml")
    model_cfg = load_yaml("configs/model/baseline_unet.yaml")

    model = RGB2PBRUNet(
        in_channels=model_cfg["model"]["in_channels"],
        base_channels=model_cfg["model"]["base_channels"],
    )
    state = torch.load(infer_cfg["infer"]["checkpoint"], map_location="cpu")
    model.load_state_dict(state)

    pred = predict_from_rgb(
        model=model,
        image_path=args.input,
        device=infer_cfg["infer"]["device"],
    )

    export_material_bundle(
        pred,
        output_dir=args.output,
        meta={
            "model": model_cfg["model"]["name"],
            "checkpoint": infer_cfg["infer"]["checkpoint"],
            "input": args.input,
        },
    )


if __name__ == "__main__":
    main()
```

------

# 七、导出 UE 脚本入口

------

## `scripts/export_to_ue.py`

```
from __future__ import annotations
import argparse
from pathlib import Path

from matpipe.ue_bridge.ue_python_writer import build_ue_import_script


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dest", default="/Game/AI_Materials/MI_AIGen_001")
    args = parser.parse_args()

    script_text = build_ue_import_script(
        bundle_dir=args.bundle,
        destination_path=args.dest,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(script_text, encoding="utf-8")
    print(f"UE import script written to: {out_path}")


if __name__ == "__main__":
    main()
```

------

# 八、第一版开发顺序

我建议你真的按这个顺序做，不要跳。

## Step 0：数据获取顺序

不要等全量数据下完再写代码，也不要写完代码才想到数据。推荐三步走：

### Step 0-A：先用 streaming 验证数据结构和字段名（不下载）

```python
from datasets import load_dataset

ds = load_dataset("gvecchio/MatSynth", split="train", streaming=True)
sample = next(iter(ds))
print(sample.keys())
```

streaming 模式按需拉取，不占本地磁盘，目的是确认字段名、图像格式、metadata 结构，
为 `build_manifest.py` 和 `dataset_rgb2pbr.py` 的设计提供依据。

### Step 0-B：手动存 10～20 个样本到本地，做 overfit 测试

确认字段结构后，手动挑选 10～20 个材质保存到 `data/raw/matsynth/`，
用于跑通 `build_manifest → dataset → trainer 10-sample overfit` 整条链。
挑选建议：覆盖 2～3 种类别（如 concrete、wood、stone），包含 CC0 和 CC-BY 各几个。

### Step 0-C：流程验证通过后，再按类别批量下载正式训练数据

```bash
huggingface-cli download gvecchio/MatSynth --repo-type dataset --local-dir ./data/raw/matsynth
```

或在 Python 里按条件过滤后批量保存：

```python
ds = load_dataset("gvecchio/MatSynth", split="train", streaming=True)
filtered = ds.filter(
    lambda x: x["license"] == "CC0" and x["category"] in ["concrete", "wood", "stone"]
)
```

正式大规模训练在 Step 0-C 完成后才开始。

---

## Step 1

先写 `build_manifest.py`，能产出：

```
data/manifests/materials.jsonl
```

## Step 2

手动准备：

```
data/splits/train.txt
data/splits/val.txt
```

哪怕先只写几十个 material_id 做 debug 也行。

## Step 3

实现 `RGB2PBRDataset`，跑一下：

- `len(dataset)`
- `dataset[0].keys()`
- tensor shape 是否对

## Step 4

实现 `RGB2PBRUNet`，用随机输入做 forward：

- 输出 shape 对不对
- 数值范围对不对

## Step 5

实现 `Trainer`，先拿 10 个样本 overfit
 这是特别重要的一步。
 如果 10 个样本都拟合不了，不要进入大训练。

## Step 6

实现 `infer_rgb2pbr.py`
 对一张训练图推理，看看结果文件有没有正确吐出来。

## Step 7

实现 `export_to_ue.py`
 生成 UE Python 脚本，进 UE 手动执行，验证：

- 贴图能导入
- normal 不发紫异常
- ORM 通道没有接错
- 材质实例能显示

------

# 九、第一版你暂时不要做的东西

这些都很重要，但不是现在。

先不要碰：

- differentiable render loss
- chain network
- LEGO-conditioning
- text-to-texture generator
- physical size conditioning
- caption pipeline
- distributed training
- mixed precision 优化
- license filter 全功能版
- 自动 benchmark report

这些都属于 **Phase 1.5 / Phase 2**。

你现在最重要的是：
 **先证明“一个干净的 RGB2PBR baseline 工程闭环”是真的能跑起来。**

------

# 十、第一版完成后的验收标准

你可以用下面这几个问题验收自己：

### 数据侧

- manifest 能不能稳定扫描生成
- dataset 读出来的 5 张图是否严格对齐

### 模型侧

- baseline 是否能在小样本上明显 overfit
- normal 输出是否不是纯灰/纯噪声

### 推理侧

- 是否能导出 5 张图：basecolor / normal / roughness / metallic / orm

### UE 侧

- 是否能自动生成 UE 导入脚本
- UE 中是否能正常挂到材质实例上预览

只要这四项都通了，你这个项目就已经从“想法”进入“工程实现阶段”了。