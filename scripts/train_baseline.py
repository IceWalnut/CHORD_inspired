from __future__ import annotations
import argparse
import torch
from torch.utils.data import DataLoader

from matpipe.config.load import load_yaml
from matpipe.data.dataset_rgb2pbr import RGB2PBRDataset
from matpipe.models.baseline.rgb2pbr_unet import RGB2PBRUNet
from matpipe.training.trainer import Trainer


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="configs/train/baseline_debug.yaml")
    args = parser.parse_args()

    dataset_cfg = load_yaml("configs/dataset/matsynth_rgb2pbr.yaml")
    model_cfg   = load_yaml("configs/model/baseline_unet.yaml")
    train_cfg   = load_yaml(args.config)

    ds_cfg = dataset_cfg["dataset"]

    train_ds = RGB2PBRDataset(
        manifest_path=ds_cfg["manifest_path"],
        split_ids_path=ds_cfg["split"]["train"],
        image_size=ds_cfg["image_size"],
        random_flip=ds_cfg["random_flip"],
        random_rotate_90=ds_cfg["random_rotate_90"],
    )
    val_ds = RGB2PBRDataset(
        manifest_path=ds_cfg["manifest_path"],
        split_ids_path=ds_cfg["split"]["val"],
        image_size=ds_cfg["image_size"],
        random_flip=False,
        random_rotate_90=False,
    )

    tc = train_cfg["train"]
    train_loader = DataLoader(train_ds, batch_size=tc["batch_size"], shuffle=True,  num_workers=tc["num_workers"])
    val_loader   = DataLoader(val_ds,   batch_size=tc["batch_size"], shuffle=False, num_workers=tc["num_workers"])

    mc = model_cfg["model"]
    model = RGB2PBRUNet(in_channels=mc["in_channels"], base_channels=mc["base_channels"])
    optimizer = torch.optim.Adam(model.parameters(), lr=tc["lr"])

    trainer = Trainer(
        model=model,
        optimizer=optimizer,
        device=tc["device"],
        output_dir=tc["output_dir"],
        loss_weights=train_cfg["loss"]["weights"],
    )
    trainer.fit(train_loader, val_loader, tc["epochs"])


if __name__ == "__main__":
    main()
