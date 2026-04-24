from __future__ import annotations
import json
from pathlib import Path
from typing import Dict

import torch
import torchvision.transforms.functional as TF


def _save_tensor(tensor: torch.Tensor, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    TF.to_pil_image(tensor).save(path)


def export_material_bundle(
    pred: Dict[str, torch.Tensor],
    output_dir: str | Path,
    meta: Dict | None = None,
) -> None:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _save_tensor(pred["basecolor"], output_dir / "basecolor.png")
    _save_tensor(pred["normal"],    output_dir / "normal.png")
    _save_tensor(pred["roughness"], output_dir / "roughness.png")
    _save_tensor(pred["metallic"],  output_dir / "metallic.png")
    _save_tensor(pred["orm"],       output_dir / "orm.png")

    with open(output_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta or {}, f, ensure_ascii=False, indent=2)
