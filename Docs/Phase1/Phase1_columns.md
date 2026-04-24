我直接给你一份 **Phase 1 可落成仓库的目录结构 + Python 包划分**，目标是围绕一个 **CHORD-inspired 的最小工程闭环**：先支持 `texture RGB -> PBR maps`，并为后续扩展到 `text -> texture RGB -> PBR maps` 留好接口。这个拆法是基于 CHORD 的两阶段 generate-and-estimate 思路，以及 MatSynth 提供的 PBR maps、metadata、physical size 和大量 renderings 来设计的。

------

# 一、推荐仓库结构

```
material-pipeline/
├─ README.md
├─ pyproject.toml
├─ requirements/
│  ├─ base.txt
│  ├─ train.txt
│  ├─ infer.txt
│  └─ ue.txt
├─ configs/
│  ├─ dataset/
│  │  ├─ matsynth_rgb2pbr.yaml
│  │  ├─ matsynth_chain.yaml
│  │  └─ matsynth_text2tex.yaml
│  ├─ model/
│  │  ├─ baseline_unet.yaml
│  │  ├─ chain_unet.yaml
│  │  └─ generator_sdxl_lora.yaml
│  ├─ train/
│  │  ├─ baseline_debug.yaml
│  │  ├─ baseline_512.yaml
│  │  ├─ chain_512.yaml
│  │  └─ chain_renderloss.yaml
│  ├─ infer/
│  │  ├─ rgb2pbr.yaml
│  │  └─ text2material.yaml
│  └─ export/
│     ├─ ue_export.yaml
│     └─ orm_pack.yaml
├─ data/
│  ├─ raw/
│  ├─ manifests/
│  ├─ processed/
│  ├─ cache/
│  └─ splits/
├─ outputs/
│  ├─ runs/
│  ├─ previews/
│  ├─ checkpoints/
│  ├─ predictions/
│  └─ reports/
├─ scripts/
│  ├─ build_manifest.py
│  ├─ check_licenses.py
│  ├─ prepare_patches.py
│  ├─ train_baseline.py
│  ├─ train_chain.py
│  ├─ infer_rgb2pbr.py
│  ├─ infer_text2material.py
│  ├─ export_to_ue.py
│  ├─ eval_offline.py
│  ├─ eval_ue_batch.py
│  └─ make_benchmark_sheet.py
├─ src/
│  └─ matpipe/
│     ├─ __init__.py
│     ├─ api/
│     ├─ config/
│     ├─ data/
│     ├─ models/
│     ├─ losses/
│     ├─ render/
│     ├─ training/
│     ├─ inference/
│     ├─ postprocess/
│     ├─ evaluation/
│     ├─ exporters/
│     ├─ ue_bridge/
│     ├─ compliance/
│     ├─ utils/
│     └─ viz/
├─ tests/
│  ├─ test_dataset.py
│  ├─ test_normal_convention.py
│  ├─ test_orm_pack.py
│  ├─ test_tiling_metrics.py
│  └─ test_export_manifest.py
└─ docs/
   ├─ architecture.md
   ├─ data_contract.md
   ├─ training_playbook.md
   ├─ ue_integration.md
   └─ experiment_log_template.md
```

------

# 二、每个顶层目录负责什么

## 1) `configs/`

这里放**所有可配置实验**，不要把训练参数写死在 Python 代码里。

你后面一定会频繁切这些维度：

- baseline vs chain
- 512 vs 1024 patch
- circular padding on/off
- render loss on/off
- 是否使用 physical size
- 是否只用 CC0，还是 CC0+CC-BY

MatSynth 自带每个 material 的 origin、license、category、tags、creation method、physical size 等 metadata，所以把这些变成 config 中可控过滤条件非常自然。

------

## 2) `data/`

建议分 5 层：

### `data/raw/`

原始下载的数据，不改。

### `data/manifests/`

核心索引层，建议至少有：

- `materials.parquet`
- `renders.parquet`
- `licenses.parquet`
- `splits.parquet`

### `data/processed/`

统一格式后的图，例如：

- basecolor 转成统一命名
- normal convention 统一
- roughness / metallic 转 float png / exr 或标准 png
- patch 切块结果

### `data/cache/`

存加速缓存：

- 文本 embedding
- patch 索引
- 渲染条件
- 评测中间结果

### `data/splits/`

训练/验证/测试 material_id 列表。

------

# 三、`src/matpipe/` 的包划分

这里才是主工程。

------

## 1. `api/`

对外统一入口，未来不管是 CLI、Web UI、ComfyUI、还是 UE 调 Python，都走这里。

建议有两个核心接口：

```
predict_from_rgb(...)
predict_from_text(...)
```

后面你甚至可以再加：

```
predict_from_sketch(...)
predict_from_refimage(...)
```

这样做的原因是 CHORD 本身就是两阶段：生成 texture image，再估计 PBR maps。API 层要从一开始就允许这两段解耦。

------

## 2. `config/`

负责：

- 读取 YAML
- 合并覆盖项
- 生成实验签名
- 导出完整运行配置快照

建议做成：

```
load_config(path)
resolve_config(cfg, overrides)
freeze_config(cfg, output_dir)
```

------

## 3. `data/`

这是最重要的包之一。

建议继续拆：

```
data/
├─ manifest.py
├─ filters.py
├─ conventions.py
├─ dataset_rgb2pbr.py
├─ dataset_chain.py
├─ dataset_text2tex.py
├─ transforms.py
├─ patching.py
├─ samplers.py
└─ collate.py
```

### `manifest.py`

负责读写 material manifest。

### `filters.py`

按这些条件过滤：

- license
- category
- resolution
- available maps
- tileable
- physical size 是否存在

### `conventions.py`

专门处理 map 表示统一，比如：

- normal OpenGL <-> DirectX
- sRGB / linear 标记
- ORM packing order

MatSynth 提供现代 PBR maps 和 metadata，但你自己的训练与 UE 导入必须统一表示，否则结果会“数值没错、引擎里看错”。

### `dataset_rgb2pbr.py`

给 baseline 用：

- 输入：texture RGB
- 输出：basecolor / normal / roughness / metallic

### `dataset_chain.py`

给链式模型用：

- 输入：rgb
- target1: basecolor
- target2: normal
- target3: roughness + metallic

### `patching.py`

统一裁切逻辑：

- random crop
- sliding crop
- 多图对齐裁切

------

## 4. `models/`

建议拆成：

```
models/
├─ backbones/
│  ├─ unet.py
│  ├─ residual_unet.py
│  └─ diffusion_unet_adapter.py
├─ heads/
│  ├─ basecolor_head.py
│  ├─ normal_head.py
│  ├─ roughness_head.py
│  └─ metallic_head.py
├─ baseline/
│  └─ rgb2pbr_unet.py
├─ chain/
│  ├─ chain_rgb2pbr.py
│  ├─ conditioning.py
│  └─ lego_conditioning.py
├─ generator/
│  ├─ text2tex_wrapper.py
│  ├─ tileable_diffusion.py
│  └─ prompt_encoder.py
└─ common.py
```

### baseline 路径

先做最简单可训练版：

- shared encoder/backbone
- multi-head outputs

### chain 路径

后面升级为接近 CHORD 的顺序：

- stage1: basecolor
- stage2: normal conditioned on rgb + basecolor
- stage3: roughness/metallic conditioned on前序结果

CHORD 的论文核心就是这种 chained dense prediction，并且明确引入了 LEGO-conditioning 去缓解 shared weights 的 modality interference。你 Phase 1 可以先把 `lego_conditioning.py` 留空实现或简化实现，但目录层面最好一开始就预留。

------

## 5. `losses/`

建议单独拆，不要写在 trainer 里。

```
losses/
├─ reconstruction.py
├─ normal.py
├─ render_loss.py
├─ validity.py
├─ tiling.py
└─ weights.py
```

### `reconstruction.py`

- L1
- Charbonnier
- perceptual loss（basecolor 可选）

### `normal.py`

- cosine loss
- normal renorm penalty

CHORD 对 normal 专门强调 cosine-based supervision；这不是普通 RGB 图像任务，normal 方向正确性比单纯像素接近更重要。

### `render_loss.py`

做一个轻量可微渲染/relight 模块。

论文里 material estimation 阶段明确用了 image-space combined loss，并结合多随机光照下的 render supervision，所以这个模块在你工程里应该是一级公民，而不是“以后再说”。

### `validity.py`

做物理合法性约束：

- metallic 稀疏/接近二值
- roughness clamp
- normal unit length

------

## 6. `render/`

这个包是你工程从“普通图像模型”变成“材质模型”的关键。

```
render/
├─ brdf.py
├─ relight.py
├─ envlights.py
├─ camera.py
├─ shading_utils.py
└─ random_lighting.py
```

### 作用

- 用预测 maps 渲染球/平面
- 生成训练中的 render supervision
- 生成评测中的 relight 可视化

CHORD 方法之所以强，不只是输出贴图，而是显式把渲染链纳入了学习与估计。

------

## 7. `training/`

建议拆成：

```
training/
├─ trainer.py
├─ loops.py
├─ callbacks.py
├─ checkpointing.py
├─ ema.py
├─ logging.py
└─ schedulers.py
```

### `trainer.py`

负责：

- train step
- val step
- loss 汇总
- metric 记录

### `callbacks.py`

做几个固定 callback：

- sample preview callback
- benchmark callback
- UE export callback
- best-by-render-loss callback

### `checkpointing.py`

至少要有：

- last.ckpt
- best_map.ckpt
- best_render.ckpt

------

## 8. `inference/`

建议拆：

```
inference/
├─ rgb2pbr.py
├─ text2material.py
├─ batch_runner.py
├─ tiling_mode.py
└─ pipeline.py
```

### `pipeline.py`

把多阶段串起来：

- 如果给 text：先走 generator
- 然后走 estimator
- 再走 postprocess
- 最后 export

------

## 9. `postprocess/`

这个模块你一定会反复用到。

```
postprocess/
├─ clamp.py
├─ normal_fix.py
├─ metallic_binarize.py
├─ orm_pack.py
├─ seamless_check.py
└─ upscale.py
```

### 主要处理

- 值域裁剪
- normal 重新归一化
- metallic 阈值化
- ORM 打包
- 平铺接缝检查

CHORD 强调 tileable texture，并在卷积中使用 circular padding；你这边即使不完全照搬，也至少该有一个后处理与 QA 层专门管 tileability。

------

## 10. `evaluation/`

建议拆：

```
evaluation/
├─ metrics_maps.py
├─ metrics_render.py
├─ metrics_tiling.py
├─ benchmark_sets.py
├─ report_builder.py
└─ compare_runs.py
```

### `metrics_maps.py`

- L1
- PSNR
- LPIPS
- normal angular error

### `metrics_render.py`

- relight PSNR
- relight LPIPS
- 多光照平均误差

### `benchmark_sets.py`

固定一组材质类别和 prompt 集。

MatSynth 有 3M+ renderings，这对你做 render-level evaluation 和 benchmark 非常合适。

------

## 11. `exporters/`

导出给外部系统。

```
exporters/
├─ image_exporter.py
├─ material_bundle.py
├─ metadata_exporter.py
└─ report_exporter.py
```

建议导出格式固定成：

```
prediction_x/
├─ basecolor.png
├─ normal.png
├─ roughness.png
├─ metallic.png
├─ orm.png
├─ preview_grid.png
├─ meta.json
└─ report.json
```

------

## 12. `ue_bridge/`

这块会是你项目很亮眼的部分。

```
ue_bridge/
├─ export_contract.py
├─ ue_python_writer.py
├─ ue_import_template.py
├─ material_instance_builder.py
└─ screenshot_runner.py
```

### 功能

- 把推理结果转成 UE 可消费格式
- 自动生成 UE Python 脚本
- 导入纹理
- 设置 Compression / sRGB / NormalMap
- 创建 Material Instance
- 批量截图

------

## 13. `compliance/`

这是“研究原型”和“准生产项目”的分水岭。

```
compliance/
├─ license_policy.py
├─ attribution.py
├─ provenance.py
├─ sample_filter.py
└─ audit_report.py
```

为什么一定要有这层：

- MatSynth 带每个 material 的 origin / license metadata，需要可追溯。
- Ubisoft 公开的 CHORD 代码和相关开源发布使用的是 **Ubisoft Machine Learning License (Research-Only - Copyleft)**，不能直接拿去商业落地。

所以你自己的工程里最好从一开始就把：

- 训练数据许可过滤
- 来源追踪
- 输出审计

作为正式模块，而不是 README 里一句话带过。

------

## 14. `viz/`

建议做：

```
viz/
├─ grids.py
├─ tensor_preview.py
├─ relight_sheet.py
└─ html_report.py
```

作用就是快速看：

- 输入 RGB
- 预测 4 maps
- GT 4 maps
- relight 对比
- 3x3 tiling 预览

------

# 四、建议的核心数据契约

你项目里最重要的不是模型类，而是 **sample contract** 和 **prediction contract**。

## sample contract

训练时每个 sample 统一为：

```
{
    "material_id": str,
    "rgb": Tensor,          # [3,H,W]
    "basecolor": Tensor,    # [3,H,W]
    "normal": Tensor,       # [3,H,W]
    "roughness": Tensor,    # [1,H,W]
    "metallic": Tensor,     # [1,H,W]
    "caption": str,
    "category": str,
    "license": str,
    "physical_size": dict | None,
}
```

## prediction contract

推理输出统一为：

```
{
    "basecolor": np.ndarray,
    "normal": np.ndarray,
    "roughness": np.ndarray,
    "metallic": np.ndarray,
    "orm": np.ndarray | None,
    "meta": {
        "model_version": str,
        "input_mode": str,
        "normal_convention": str,
        "tileable": bool,
    }
}
```

这样你后面换模型、换训练框架、换导出器，都不会牵一发动全身。

------

# 五、最小可行版本的开发顺序

我建议你不要一开始就把整个目录全写满，而是按这个顺序“长骨架”：

## 第一批先建这些包

```
src/matpipe/
  data/
  models/
  losses/
  training/
  inference/
  postprocess/
  exporters/
  ue_bridge/
  compliance/
```

## 第一批必须先实现的文件

- `data/manifest.py`
- `data/dataset_rgb2pbr.py`
- `models/baseline/rgb2pbr_unet.py`
- `losses/reconstruction.py`
- `losses/normal.py`
- `training/trainer.py`
- `inference/rgb2pbr.py`
- `postprocess/orm_pack.py`
- `exporters/material_bundle.py`
- `ue_bridge/ue_python_writer.py`

这样你最快可以先跑通：

**MatSynth sample -> baseline model -> predicted maps -> export bundle -> UE import**

------

# 六、我建议你现在就定下来的命名规范

这个很小，但后面会非常救命。

## map 文件名统一

- `basecolor`
- `normal`
- `roughness`
- `metallic`
- `ao`
- `height`
- `orm`

不要混用：

- albedo / basecolor
- gloss / roughness
- bump / height
- nrm / normal

## convention 统一字段

- `normal_convention`: `opengl` / `directx`
- `color_space`: `srgb` / `linear`
- `tileable`: `true/false`

------

# 七、这个仓库结构为什么适合你

因为它同时兼顾了 4 件事：

**1. 论文路线对齐**
 CHORD 是两阶段 generate-and-estimate，你这个结构天然支持分阶段演进。

**2. 公开数据可做**
 MatSynth 提供足够丰富的 maps、metadata 和 renderings，适合做 baseline、chain、render-loss 和合规层。

**3. 工程闭环完整**
 不是只训练一个网络，而是从数据、训练、评测、UE 导入到审计都打通。

**4. 商业路线不踩坑**
 你是在“参考 CHORD 思路自建实现”，而不是直接把 Ubisoft research-only 许可证下的实现塞进商用链路。