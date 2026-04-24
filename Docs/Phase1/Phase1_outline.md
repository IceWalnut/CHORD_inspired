**Phase 1 = 先做一个“可训练、可推理、可导入 UE、可评估”的 CHORD-inspired 最小闭环**
 先不追求把论文所有花活一次做满，也不追求一开始就商用品质。

------

# Phase 1 的目标边界

Phase 1 建议先只做这条闭环：

**输入：** 文本 / 参考图 / 草图中的一种
 **中间：** 生成一张受控光照、可平铺的 texture RGB
 **输出：** BaseColor / Normal / Roughness / Metallic 4 张图
 **落地：** 自动打包导入 UE，能挂到材质球上预览
 **评测：** 有离线指标 + UE 中的固定灯光预览

这样做的原因是：CHORD 的核心就是两阶段 **generate-and-estimate**，前半段生成 texture image，后半段链式估计 SVBRDF；而 MatSynth 本身提供了完整的 PBR maps、metadata、physical size 和大规模 renderings，足够支撑你先搭一个公开数据闭环。

------

# Phase 1 模块清单

## 1. 数据治理层

这层别省。很多项目不是死在模型，而是死在脏数据和表示不统一。

### 1.1 数据清单与 license 索引

你需要先做一个 `materials_manifest.parquet/jsonl`，每条 material 至少记录：

- material_id
- source
- license
- author
- category
- tags
- physical_size
- available_maps
- split(train/val/test)

因为 MatSynth 明确包含 metadata，且数据来源覆盖 CC0 和 CC-BY，不是“整个数据集都一个 license”。如果你未来想做商用路线，这一步必须从第一天就做。

### 1.2 贴图表示统一

先定死你的内部标准：

- BaseColor：sRGB
- Normal：OpenGL 还是 DirectX，只能选一个
- Roughness：linear
- Metallic：linear
- AO：Phase 1 可先不学
- Height：Phase 1 可先不学
- ORM packing：先训练时拆开，导出时再打包

MatSynth 提供的 normal 使用 OpenGL convention，height 是 16-bit 单通道；如果你 UE 侧要 DirectX normal，就要么训练前统一，要么导入时翻 G。这个不统一，最后一定炸。

### 1.3 数据清洗

至少做三类检查：

- 分辨率和 map 完整性检查
- 值域检查（roughness/metallic 是否在合理范围）
- 重复/近重复检查（hash + perceptual hash）

### 1.4 数据切分

不要随机瞎切。建议：

- 按 material_id 切分，而不是按 patch 切分
- 同一材质的不同增强版本不能跨 train/val/test
- 某些高频类别单独做平衡采样

------

## 2. 数据预处理层

### 2.1 Patch 生成器

做一个离线或半离线 patch pipeline：

- 输入 4K 原图
- 输出 512 或 1024 patch
- 支持 random crop / sliding crop
- 所有 maps 必须严格同位置裁切

### 2.2 几何增强

只做安全增强：

- HFlip / VFlip
- 90/180/270 旋转

不要乱做 color jitter，尤其不能直接对 roughness / metallic 做视觉增强。这个你前面已经意识到了，是对的。

### 2.3 Tile-aware 预处理

CHORD 明确依赖 tileable texture，并在卷积里用了 circular padding 来保持平铺一致性。Phase 1 里你至少要做两件事：

- 数据侧检查材质是否真可平铺
- 训练侧提供 circular padding 开关

论文也提到 circular padding 会导致某些 glossy 高光 wrap-around 伪影，所以这一项要做成可配置，不要写死。

### 2.4 Caption / 条件文本规范

如果你要做 text-to-material，这个模块必须单列出来。先定义 caption schema，例如：

- material category
- surface state（clean / dusty / worn / scratched）
- scale cue（fine / medium / large pattern）
- wetness / glossiness
- structure regularity（uniform / patterned / cracked）

CHORD 的 texture generation 阶段基于微调的 SDXL，并依赖 descriptive captions。没有统一 caption 体系，controllability 会很差。

------

## 3. 训练数据访问层

这个模块很工程，但能极大提升后续效率。

### 3.1 Dataset / DataModule

输出统一 sample dict：

```
{
  "material_id": str,
  "rgb": Tensor,
  "basecolor": Tensor,
  "normal": Tensor,
  "roughness": Tensor,
  "metallic": Tensor,
  "caption": str,
  "category": str,
  "physical_size": float | tuple | None,
  "lighting_meta": dict | None
}
```

### 3.2 Cache 机制

建议至少缓存：

- 预裁切 patch
- 文本 embedding
- render condition
- 训练时常用 mask / validity map

### 3.3 可视化抽样器

每个 epoch 前固定抽样一批 train/val 样本，自动输出 contact sheet。这个特别值，能极大减少“loss 在降但图越来越怪”的时间浪费。

------

## 4. 模型层：先做一个最小可行版本

这里不要一开始就 full CHORD。

## 4.1 Stage A：Texture RGB 生成器

Phase 1 有三种做法，按难度从低到高：

### 路线 A：先不训练生成器

直接用 MatSynth renderings 或现有 texture RGB 作为输入，跳过生成阶段，只做 estimation。
 这是**最快的 Phase 1**。

### 路线 B：微调一个受控 texture generator

基于 SDXL / SD1.5 / FLUX-like image model，输出单张 tileable texture RGB。
 这更接近 CHORD。论文里 generation stage 是 fine-tuned diffusion model，用来生成带一致光照的 tileable texture。

### 路线 C：结构条件生成

加 sketch / mask / edge / layout conditioning。
 这个建议放 Phase 2。

------

## 4.2 Stage B：PBR estimation 模块

先做最小版本：

**输入：** texture RGB
 **输出：** basecolor / normal / roughness / metallic

### v1 建议

做一个共享 backbone + 多输出头的 baseline：

- Encoder / UNet backbone
- 4 个输出 heads
- normal head 单独归一化

### v2 再靠近 CHORD

引入链式顺序：

- head1: basecolor
- head2: normal，条件包含 rgb + basecolor
- head3: roughness/metallic，条件包含 rgb + basecolor + normal

CHORD 的关键不只是多头，而是链式估计和一定程度的参数专属化，他们还专门提出 LEGO-conditioning 来减轻 modality interference。Phase 1 不一定一步到位，但模块接口最好一开始就为链式设计。

### 4.3 物理辅助分支

先预留，不一定第一周就做完：

- irradiance estimation branch
- light direction estimation branch
- roughness/metalness coarse proposal branch

因为 CHORD 在 normal 和 roughness/metalness 估计时，并不是完全端到端黑盒，而是显式用了 irradiance / 光照估计这类中间物理量。

------

## 5. Loss 层

你前面提到的 loss 方向是对的，但工程上最好拆成独立模块。

### 5.1 Map reconstruction loss

- basecolor: L1
- roughness: L1
- metallic: BCE 或 L1 + sparsity/binarization prior
- normal: cosine + L1

### 5.2 Render loss

做一个简单 differentiable renderer 或 relighting module：

- 输入预测 PBR maps
- 在 N 个固定光照条件下渲染
- 与 GT maps 渲染结果比较

CHORD 的 image-space combined loss 和随机光照 render supervision 是核心之一；你不做 render-level loss，map-level 看起来像，渲染经常不对。

### 5.3 Consistency / validity loss

建议补两个轻量约束：

- normal 单位向量约束
- metallic 稀疏/二值倾向约束

------

## 6. 训练控制层

这层很重要，因为你后面会频繁炼丹。

### 6.1 配置系统

建议所有实验配置 YAML 化，至少包括：

- dataset version
- map convention
- patch size
- model variant
- loss weights
- learning rate / batch size
- circular padding on/off
- render loss on/off

### 6.2 实验追踪

至少记录：

- train/val loss
- 每个 map 的 loss
- render loss
- 导出样例图
- checkpoint metadata

### 6.3 可恢复训练

必须有：

- checkpoint
- EMA
- best-by-render-loss
- last checkpoint

### 6.4 Ablation 开关

一开始就给这几个开关留接口：

- chain on/off
- shared backbone vs separated heads
- circular padding on/off
- render loss on/off
- scale metadata on/off

------

## 7. 推理层

### 7.1 统一推理 API

定义一个清晰接口：

```
predict_material(
    text=None,
    ref_image=None,
    output_size=1024,
    tileable=True,
    maps=["basecolor", "normal", "roughness", "metallic"]
)
```

### 7.2 后处理

至少做这些：

- clamp 到合法值域
- normal renormalization
- metallic threshold 或 soft binarize
- roughness smooth / denoise
- 导出前 ORM packing

### 7.3 Tileability QA

推理后自动做：

- 左右边缘差
- 上下边缘差
- 平铺 3x3 预览图

------

## 8. 评测层

这一层建议你从 Phase 1 就做，不然后面全靠眼睛看会很痛苦。

### 8.1 离线指标

- L1 / PSNR
- LPIPS
- normal cosine error
- metallic accuracy / histogram distance
- relight render error

### 8.2 主观评测集

固定一小批 benchmark prompts / benchmark materials：

- wood
- brushed metal
- painted wall
- old concrete
- ceramic tile
- fabric

每次实验都跑同一套对比图。

### 8.3 UE 实机预览集

固定：

- 一个球
- 一个平面
- 一个墙角场景
- 一个旋转方向光
- 一个 HDRI

然后自动截图。
 这个模块对游戏方向特别关键，因为最终不是论文图，而是“进引擎看起来对不对”。

------

## 9. UE 集成层

这个是你的项目亮点之一。

### 9.1 导出规范

模型输出目录统一：

```
/output/material_x/
  basecolor.png
  normal.png
  roughness.png
  metallic.png
  orm.png
  preview.json
  meta.json
```

### 9.2 UE 自动导入脚本

用 UE Python 或 Editor Utility：

- 导入贴图
- 设置 sRGB / Compression / normal map 类型
- 生成 Material Instance
- 自动接线到标准 master material

### 9.3 预览材质球

先做一个标准 `M_MasterPBR_AIGen`：

- BaseColor
- Normal
- ORM
- 可选 UV scale
- 可选 detail normal

------

## 10. 合规与可审计层

这部分最容易被忽略，但如果你说自己是做“可商用管线”，这一层反而最加分。

### 10.1 数据来源追踪

每个训练样本都能追溯到：

- 原始来源
- license
- 作者
- 是否允许商业使用
- 是否需要 attribution

### 10.2 训练集过滤器

至少支持：

- 只用 CC0
- CC0 + CC-BY
- 排除未知来源
- 按类别过滤

MatSynth 明确带有 license metadata，这个模块很好做，而且非常值。

### 10.3 输出审计

推理产物旁边自动生成 `meta.json`：

- model version
- dataset filter policy
- inference config
- date
- source prompt / source image hash

------

# 我认为你前面方案里还没显式考虑到的点

这几个是最容易漏的：

**1. 尺度信息。**
 MatSynth 有 physical size metadata。砖、织物、石材的“纹理频率”其实是物理尺度问题，不只是视觉问题。Phase 1 可以先不喂给模型，但 manifest 里必须保留。

**2. 颜色空间与引擎导入一致性。**
 训练里 sRGB / linear，导出到 UE 后 texture import setting 也必须一致，否则模型明明没错，看起来却错。

**3. 数据 split 泄漏。**
 尤其 patch-based 训练时最容易犯。按 patch 随机切分几乎等于作弊。

**4. glossy/highlight 偏差。**
 如果输入 texture RGB 的光照不够一致，roughness 会最先崩。这个是 CHORD 路线里特别关键的暗坑。论文方法本身就对一致光照先验比较依赖。

**5. 商业化不等于“数据能商用”就完了。**
 Ubisoft 官方 CHORD 仓库是 research-only 许可证，所以你可以参考论文和思路，但不要把官方实现/权重直接拿来做商业产品。

------

# 我建议的 Phase 1 实施顺序

按性价比最高的路线，我会这样排：

### 第 1 周

- 搭 manifest + dataset loader
- 做 map convention 统一
- 做 patch pipeline
- 做 UE 导入脚本原型

### 第 2 周

- 先跳过生成器
- 直接做 `RGB -> PBR maps` estimation baseline
- 跑通训练、验证、导出

### 第 3 周

- 加 render loss
- 加 normal cosine
- 加 metallic validity prior
- 建立 benchmark 套件

### 第 4 周

- 把 baseline 改成 chain version
- 做 tileability QA
- 跑 UE 自动截图评测

### 第 5 周以后

- 再补 text-to-texture 生成器
- 再补 sketch/control conditioning
- 再补更接近 CHORD 的中间物理分支

------

# 一个更现实的 Phase 1 交付物定义

到 Phase 1 结束时，你应该至少能演示这 5 个东西：

1. 给一张 texture RGB，自动输出 4 张 PBR maps
2. 输出结果能自动导入 UE 并挂到材质球
3. 有固定 benchmark 和自动截图
4. 有 manifest / license filter / metadata 审计
5. 有一版 baseline 和一版 chain 版对比

这就已经很像一个**工业原型**了，而不只是“复现论文”。