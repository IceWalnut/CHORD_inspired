# Project Rules

## Language
Always respond in Simplified Chinese unless explicitly asked otherwise.

## Project overview
CHORD-inspired PBR material estimation pipeline.
Input: diffuse/rendered RGB image → Output: BaseColor, Normal, Roughness, Metallic maps.
Stack: Python 3.11, PyTorch, uv, MatSynth dataset (parquet → local folder).

## Working root
`.` — all changes happen here.

## Critical working rules
- Search before reading or editing. Prefer `rg` / `rg --files`.
- Do NOT read entire large files unless necessary. Read small relevant sections first.
- Make minimal, localized changes. Avoid unrelated refactors.
- After changes, always explain: what changed / why / how to verify.

## Key directories
- `src/matpipe/` — core library (model, loss, data, training)
- `scripts/` — data processing, training entry points, analysis scripts
- `configs/` — train / dataset / model YAML configs
- `data/raw/matsynth/` — locally converted MatSynth (not committed)
- `outputs/runs/` — training artifacts: checkpoints, metrics.csv (not committed)

## Venv
`.venv/Scripts/python.exe` — Python 3.11 venv managed by uv.
Run scripts as: `.venv/Scripts/python.exe scripts/<name>.py`

## Data pipeline order
1. `scripts/download_dataset/convert_matsynth_parquet.py` — parquet → folder dataset
2. `scripts/build_manifest.py --make-splits` — generate manifest + train/val split
3. `scripts/train_baseline.py --config configs/train/baseline_debug.yaml` — train

## Config files
- `configs/dataset/matsynth_rgb2pbr.yaml` — manifest path, image size, augmentation
- `configs/model/baseline_unet.yaml` — UNet architecture (in_channels, base_channels)
- `configs/train/baseline_debug.yaml` — quick smoke-test (20 epochs, small run)
- `configs/train/baseline_full.yaml` — full training run (100 epochs)

## Loss weights (current)
basecolor_l1: 1.0 | normal_l1: 0.5 | normal_cosine: 1.0
roughness_l1: 1.0 | metallic_l1: 0.5 | metallic_bce: 0.4
metallic_bce weight derived from MatSynth distribution analysis (97.9% bimodal).
