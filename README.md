# matpipe

CHORD-inspired PBR 材质估计管线。

输入一张 diffuse/rendered RGB 图，自动预测 BaseColor / Normal / Roughness / Metallic 四张 PBR 贴图。

## 目录结构

```
configs/         实验配置（dataset / model / train）
data/            数据（raw / manifests / splits）
scripts/         入口脚本
src/matpipe/     核心 Python 包
outputs/         训练产物、推理结果、分析图表
```

## 环境安装

需要 Python 3.11 + [uv](https://github.com/astral-sh/uv)。

```bash
uv venv
uv pip install -e .
```

## 数据准备

### 1. 下载 MatSynth parquet

```bash
.venv/Scripts/python.exe scripts/download_dataset/download_matsynth_parquet.py \
    --out-dir E:/Data/MatSynth
```

### 2. 转换为本地目录格式

```bash
.venv/Scripts/python.exe scripts/download_dataset/convert_matsynth_parquet.py \
    --parquet-dir E:/Data/MatSynth \
    --out-dir data/raw/matsynth \
    --categories concrete stone metal wood ground \
    --limit 200 \
    --skip-existing
```

输出结构：`data/raw/matsynth/<split>/<category>/<name>/{diffuse,basecolor,normal,roughness,metallic}.png`

### 3. 生成 manifest 和 split

```bash
.venv/Scripts/python.exe scripts/build_manifest.py --make-splits
```

生成 `data/manifests/materials.jsonl`、`data/splits/train.txt`、`data/splits/val.txt`。

## 训练

```bash
# 快速验证管线（20 epoch）
.venv/Scripts/python.exe scripts/train_baseline.py --config configs/train/baseline_debug.yaml

# 完整训练（100 epoch）
.venv/Scripts/python.exe scripts/train_baseline.py --config configs/train/baseline_full.yaml
```

训练产物输出到 `outputs/runs/<run_name>/`，包含 `checkpoints/best.pt`、`metrics.csv`。

## 分析工具

```bash
# 绘制训练曲线
.venv/Scripts/python.exe scripts/plot_training_curves.py --csv outputs/runs/baseline_debug/metrics.csv

# 分析 metallic 贴图分布（用于调整 metallic_bce 权重）
.venv/Scripts/python.exe scripts/analyze_metallic_distribution.py --data-dir data/raw/matsynth --plot
```

## 模型结构

3 层 UNet，`base_channels=64`，约 8.5M 参数（~30MB checkpoint）。

输出头：
- `basecolor` — sigmoid，[0, 1]，3 通道
- `normal` — tanh，[-1, 1]，3 通道
- `roughness` — sigmoid，[0, 1]，1 通道
- `metallic` — sigmoid，[0, 1]，1 通道
