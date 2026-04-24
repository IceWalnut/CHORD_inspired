# Phase 1 当前进展与 TODO

## 当前结论

- 核心链路已经跑通：数据获取 -> manifest -> Dataset -> 训练 -> 推理 -> UE 导入。
- 当前 20 条样本的完整训练已经完成，`metrics.csv` 和曲线图也已经产出，可以用来观察收敛和过拟合。
- 现在最重要的工作不是继续调小模型，而是把数据源从“少量抽样”推进到“较大规模本地可用子集”，优先继续扩充到 200+ 样本。
- 由于 MatSynth 体量很大，当前更稳的路线是：先把 parquet 下载到本地，再转换成目录化 PNG + JSON 数据集，训练阶段只读本地数据。

## 已完成

### 数据链路
- [x] 探查 MatSynth HuggingFace 数据集字段结构（features schema）
- [x] 编写 `download_samples.py`，支持 streaming 下载、类别/license 过滤
- [x] 下载 20 个本地样本（`data/raw/matsynth/`）
- [x] 编写 `build_manifest.py`，生成 `data/manifests/materials.jsonl`
- [x] 修复 metadata 中 NaN → null、category 整数 → 名称字符串的问题
- [x] 划分 train（16条）/ val（4条）splits
- [x] 编写 `download_matsynth_parquet.py`，支持本地批量下载 MatSynth parquet 分片
- [x] 编写 `convert_matsynth_parquet.py`，支持把 parquet 转成目录化 PNG + JSON 数据集

### 模型与训练链路
- [x] 实现 `RGB2PBRUNet`（3层 Encoder-Decoder + 4输出头）
- [x] 实现 `RGB2PBRDataset`（manifest 读取、联合几何增强、tensor 转换）
- [x] 实现 `Trainer`（train/val loop、best/last checkpoint）
- [x] 实现 loss 层：`l1_loss`、`normal_cosine_loss`
- [x] Step 3：Dataset 加载验证通过（shape、key 正确）
- [x] Step 4：Model forward 验证通过（输出 shape 和值域正确）
- [x] Step 5：10 样本 overfit 验证通过（loss 从 2.06 降至 0.41，趋势持续下降）
- [x] 完成 20 条数据的完整训练，产出 `metrics.csv`
- [x] 完成训练曲线输出（`loss_total.png`、`loss_per_map_val.png`）

### 推理与导出链路
- [x] 实现推理入口 `infer_rgb2pbr.py`（加载 checkpoint、后处理、导出 bundle）
- [x] 实现 `orm_pack.py`（R=AO 全 1，G=Roughness，B=Metallic）
- [x] 实现 `material_bundle.py`（导出 5 张 PNG + meta.json）
- [x] Step 6：单张图推理验证通过（`verify_bundle.py` 全部 OK）
- [x] 实现 `ue_python_writer.py`（生成 UE 导入脚本）
- [x] UE 侧验证 normal 需要翻 G 通道（OpenGL -> DirectX）
- [x] UE 侧验证 ORM 通道接线正确

### 工程基础
- [x] 仓库目录结构搭建完成（`src/matpipe/` 14 个子包）
- [x] `pyproject.toml` 配置 uv + PyTorch CUDA 12.4 index
- [x] 虚拟环境（uv + Python 3.11）配置完成，GPU 验证通过（RTX 4090）

---

## 待完成

### Step 7：UE 集成验证
- [x] 运行 `export_to_ue.py` 生成 UE 导入脚本
- [x] 在 UE 中执行脚本，验证贴图能正确导入
- [x] 验证 normal 通道方向（结论：需要翻 G 通道，OpenGL → DirectX）
- [x] 验证 ORM 通道接线正确（R→AO、G→Roughness、B→Metallic）
- [x] 验证材质实例可挂载到场景模型预览（roughness 合理性专项暂缓）

### 正式训练
- [x] 用全部 20 条数据跑完整训练（`train_baseline.py`）
- [x] 观察 train/val loss 曲线，确认各 map 的收敛情况
- [ ] 下载更多样本（建议 200+ 条，CC0 优先）做第一次真正的训练

### 数据扩充
- [ ] 继续下载 MatSynth parquet 分片，优先完成可用的本地原始库
- [ ] 将下载好的 parquet 转换成目录化数据集后，再重新生成 manifest 和 splits
- [ ] 优先扩充到 200+ 样本，再重新评估当前 loss 配比和模型效果

### Loss 升级（第一阶段，训练稳定后）
- [ ] 调整 loss 权重，消除 normal 被双重计数问题
  ```
  normal_l1: 1.0 → 0.5
  metallic_l1: 1.0 → 0.5
  ```
- [ ] 为 metallic 添加 BCE loss（鼓励二值化，替代纯 L1）
- [ ] 验证调整后各 map 的 val loss 是否更均衡

### Loss 升级（第二阶段，Phase 2 前）
- [ ] 实现轻量可微 BRDF 渲染器（`render/brdf.py`、`render/relight.py`）
- [ ] 接入 Render Loss：多随机光照下渲染误差作为额外监督
- [ ] 这是 CHORD 最核心的设计，对"渲染正确"至关重要

### 评测体系
- [ ] 实现离线指标：L1 / PSNR / LPIPS / normal angular error
- [ ] 固定 benchmark 材质集（wood / concrete / stone 各若干）
- [ ] 每次实验自动输出对比图（input diffuse + 预测 4 maps + GT 4 maps）

### 合规层（Phase 3 前）
- [ ] 实现 license 过滤器（只用 CC0 / CC0+CC-BY 训练）
- [ ] 当前 20 条样本中，11 条是 CC BY-NC-ND（禁商用），商用路线需剔除

---

## 已知问题与注意事项

| 问题 | 说明 | 影响 |
|---|---|---|
| 训练数据量仍然很少 | 当前完整训练只覆盖 20 条样本，不代表泛化能力 | 需要扩充到 200+ 再评估质量 |
| HuggingFace streaming 不稳定 | 断线、EOF、Windows 文件锁冲突都比较常见 | 现在优先用 parquet 直下 + 本地转换，不再依赖 streaming |
| `physical_size` 大部分为 null | MatSynth 中该字段覆盖率低 | 暂时不用，Phase 2 再补 |
| Roughness 合理性仍待专项评估 | 当前只能凭可视化判断，尚未做标准球 + 固定光照的定量/对照验证 | 暂不阻塞 Phase 1 收尾，后续在评测体系中补齐 |
| `diffuse` 作为 RGB 输入的局限 | MatSynth 无独立 rgb/rendered 字段，用 diffuse 替代；diffuse 本身不含受控光照信息 | Phase 2 考虑生成受控光照的 texture RGB |
| Loss 权重仍需要后续再看 | 当前已经能输出 `metrics.csv` 和曲线，roughness 在总损失中占比较大 | 数据扩充后再决定是否调整权重 |
