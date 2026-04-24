from __future__ import annotations
import argparse
import torch

from matpipe.config.load import load_yaml
from matpipe.exporters.material_bundle import export_material_bundle
from matpipe.inference.rgb2pbr import predict_from_rgb
from matpipe.models.baseline.rgb2pbr_unet import RGB2PBRUNet


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RGB → PBR inference")
    parser.add_argument("--input",  required=True, help="Input RGB image path")
    parser.add_argument("--output", required=True, help="Output bundle directory")
    args = parser.parse_args()

    infer_cfg = load_yaml("configs/infer/rgb2pbr.yaml")
    model_cfg = load_yaml("configs/model/baseline_unet.yaml")
    mc = model_cfg["model"]

    model = RGB2PBRUNet(in_channels=mc["in_channels"], base_channels=mc["base_channels"])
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
            "model":      mc["name"],
            "checkpoint": infer_cfg["infer"]["checkpoint"],
            "input":      args.input,
        },
    )
    print(f"Exported to: {args.output}")


if __name__ == "__main__":
    main()
