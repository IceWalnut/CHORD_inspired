**生成式模型现在已经可以在一部分贴图生产线上当主干，但还不能在“所有游戏贴图资产”上无差别地当主干。**
 它更像是：**某些品类可以 AI-first，另一些品类仍然得 rule-first / procedural-first。** 现在公开能看到的官方趋势也很说明问题：NVIDIA 已经把生成式纹理工具直接做到 RTX Remix 里，用来分析低清纹理、生成 normal/roughness 等 PBR 材质图并放大分辨率；Ubisoft La Forge 也公开了从 prompt 到完整 PBR 材质集的三阶段原型；但 Ubisoft 自己对这个原型的描述仍然是“生成完整贴图集后，再由材质艺术家 fine-tune”。

我把结论先摆前面：

## 现在能不能让生成式模型当主干？

### 能，当主干的场景

这些类型，我认为你完全可以把生成式模型放到主路径里：

- **环境类 tileable 材质**：地面、墙面、混凝土、石头、泥土、木板、锈蚀金属。
- **低风险辅助贴图**：污渍、decal、grunge、surface breakup、damage mask。
- **旧资产翻新**：从已有低清纹理恢复到更高分辨率，并自动补 normal / roughness。NVIDIA 官方对 RTX Remix 的表述，已经是把这件事作为内建生成式纹理能力来卖点化。
- **大批量风格变体**：同一类材质出几十个 variations，再筛选、再质检。
- **“先有 RGB，再重建 PBR” 的工作流**：Ubisoft 的公开原型就是这一路，先生成纹理图，再通过扩散式 material estimation 产出 base color、normal、height、roughness、metalness。

在这些场景里，生成式模型已经不是“点缀”，而是可以作为**第一生产工位**。

------

### 还不太适合当主干的场景

这些类型，2026 年看仍然不适合完全 AI-first：

- **角色皮肤、脸部、唇部、眼周这类高审美高一致性表面**
- **强叙事、强设定、手绘风格非常明确的贴图**
- **必须和模型 UV、缝线、特定局部结构强绑定的 hero asset**
- **对材质物理属性极其敏感的资产**，比如要非常稳定地控制 roughness/metalness 的工业产品
- **需要跨整套资产长期风格一致** 的主美术库

原因不是“模型不会画”，而是它在这几类里还比较容易出现：

- 局部幻觉
- 结构重复
- 不稳定的材质分解
- PBR 通道统计不够稳
- 同项目长期一致性较差

这一点其实也能从官方生态侧面看出来：Adobe 在 2026 年 GDC 的重点，仍然是在 **Painter / Designer / OpenPBR / 自定义工具能力** 上继续增强，而不是宣称“生成式已经取代材质作者主流程”。这说明主流生产实践仍然很重视**结构化材质 authoring**。

------

## 真正的问题不是“能不能当主干”，而是“主干指哪一段”

你刚才抓得很对。
 我前一版方案里，生成式模型更多是辅助，因为那是**最稳的通用解**。

但如果你现在问：

> 生成式模型能不能作为主干？

那答案其实取决于你把主干定义成哪一段。

我建议把“主干”分成三种。

### 1. 生成主干

也就是最核心的一步是 AI 产图，后面只是纠偏和导入。

这个今天**已经可行**，尤其对环境 tileable 材质。
 典型流程就是：

```
prompt/reference -> 生成 RGB/材质候选 -> AI or rule-based PBR reconstruction -> QC -> 入库
```

Ubisoft 的公开原型基本就是这个思路。

------

### 2. authoring 主干

也就是 AI 负责“多数内容创作”，人工只做筛选和修正。

这个今天也**部分可行**，但只适合低到中风险资产。
 比如：

- 混凝土地面
- 破损墙体
- 锈 metal panel
- dirt overlay

这时 AI 已经不只是灵感工具，而是主要内容来源。

------

### 3. validation-free 主干

也就是 AI 直接生成，几乎不做规则校验、不做人工看样，直接进项目。

这个我认为**现在还不成立**。
 尤其你是做游戏生产，不是做 demo。只要要进入正式资产库，就最好仍然有：

- PBR 质检
- tile 检查
- 命名与通道检查
- 最后一层人审

------

## 所以更实际的回答是：

**生成式模型可以做“内容生成主干”，但还不能完全做“质量保证主干”。**

也就是说：

- 在“画内容”这件事上，它已经能当主工位。
- 在“保证它长期稳定可上线”这件事上，还得靠规则、统计、重建、QC 和少量人工。

------

## 如果你真想做一条“生成式为主”的 pipeline，应该怎么改

如果你要的是 AI-first，而不是 Substance-first，那架构要改成下面这样。

## A. 让生成式模型成为入口，而不是补丁

原来是：

```
Substance graph -> AI 做辅助
```

你要改成：

```
Prompt / reference / style constraints -> 生成式材质候选 -> 材质分解 / PBR 重建 -> 质检 -> UE
```

也就是第一步不再是 Designer graph，而是**material generation service**。

------

## B. 把“重建层”做强，而不是把“生成层”想得过强

因为现在真正的短板，不是 AI 出不出图，而是：

- 这张图是不是 tileable
- roughness 合不合法
- base color 有没有 baked lighting
- normal 有没有乱
- 同项目风格是否稳定

所以如果你走 AI-first，重点投资的其实应该是：

- material decomposition
- delight / de-shadow
- seamless repair
- PBR map estimation
- histogram / frequency / style QC

这一点也和 Ubisoft 的三阶段原型一致：它不是一步直接出最终可交付材质，而是拆成“生成 → 材质估计 → upscale”三个模型。

------

## C. 资产类型要分级，不要一条路打天下

我会把贴图类型分成三档：

### 一级：AI 主干

- 地面
- 墙面
- 混凝土
- 石材
- 泥地
- grunge
- decal

### 二级：AI 主干 + 强 QC + 人审

- 金属表面
- 木材
- 布料类环境物件
- stylized 环境贴图

### 三级：AI 辅助，不做主干

- 角色皮肤
- 脸
- hero prop 关键表面
- 强 IP 设定资产

这样才现实。

------

## D. 输出不要只是一张图，而是一个“材质包”

你的生成式主干系统，最终输出不该是 PNG，而应该是：

```
{
  "material_id": "...",
  "preview": "...",
  "basecolor": "...",
  "normal": "...",
  "roughness": "...",
  "ao": "...",
  "height": "...",
  "metallic": "...",
  "tileable_score": 0.93,
  "pbr_score": 0.88,
  "style_score": 0.91,
  "prompt": "...",
  "seed": 12345,
  "model_version": "..."
}
```

这时候它才配叫“主干”。

------

## 我个人的判断

如果你的问题是：

> 现在生成式模型是否已经强到可以取代 Substance，成为整个贴图 pipeline 的核心？

我的判断是：

**对“环境类、可平铺、批量化”的贴图，已经可以。**
 **对“高价值、强控制、强一致性”的贴图，还不够。**

换句话说：

- **AI-first 已经成立**
- **AI-only 还没有成立**

这也是为什么今天官方公开案例里，最像“生成式主干”的，往往出现在：

- 旧游戏纹理翻新
- PBR 材质估计
- 大批量环境材质
- modding / remaster / world-building

而不是角色 hero asset 的最终材质 authoring。

------

## 你如果要真做，我建议的方向会变成这样

不是：

```
Substance 为主，AI 为辅
```

而是：

```
生成式材质服务 为主，Substance/规则引擎 负责纠偏和修料
```

也就是：

- AI 出 8 个候选材质包
- reconstruction service 重建 PBR
- QC service 筛掉 5 个
- 余下 3 个导入 UE
- 美术只在这 3 个里选和微调

这时候，**生成式模型就是主干**了。



下面是 **生成式模型为主干的贴图生产 pipeline**





# 生成式模型为主干的贴图生产 pipeline

- **模型与生成链路**：SDXL / LoRA / ControlNet / IP-Adapter / ComfyUI / FastAPI
- **从白模或参考图做受控生成**

我前面的方案更强在：

- **生产线工程化**
- **PBR 重建**
- **QC 质检**
- **UE 入库与审核闭环**

把两者合在一起，比较合理的路线不是“先做全自动工业平台”，而是分三阶段推进：

> **Phase 1 证明 AI-first 能生成可用候选**
>  **Phase 2 把候选变成稳定可交付材质包**
>  **Phase 3 把材质包变成团队可规模化使用的生产系统**

这个分法的好处是：第一阶段先验证“生成质量有没有戏”，第二阶段解决“能不能稳定进项目”，第三阶段再解决“能不能多人、多任务、长期跑”。ComfyUI 本身就适合做这种从本地工作流起步、再逐步服务化的路线，因为它既有本地 API，也有明确的服务器执行/队列模型；UE 的 Interchange 也天然适合放到第二或第三阶段做自定义导入流程。

------

## Phase 1：可行性验证期

目标只有一个：

**证明“生成式模型 + 结构控制”能稳定产出你们项目能接受的贴图候选。**

这阶段不要急着做 UE 插件，也不要急着做完整 PBR 全自动。你原文里“先在本地搭好 ComfyUI，先跑白模截图 + 参考图 = 目标贴图”的思路，我认为是对的，而且应该更收敛一点：先只做 1~2 类环境材质，比如混凝土墙、泥地、木板，不碰角色皮肤和 hero asset。ComfyUI 官方文档明确支持本地 API 集成，工作流可以作为图执行；服务器也有明确的 `/prompt` 入队执行模式，这很适合先做一个本地 MVP。

### Phase 1 要做什么

### 1. 先确定资产边界

只做：

- tileable 环境材质
- 输出先只保底 `BaseColor + Normal + Roughness`
- 分辨率固定 2K
- 风格固定一种，比如 realistic semi-grounded

不要一开始就同时做：

- stylized
- 角色贴图
- 多平台压缩
- 自动导入引擎

因为这阶段要验证的是“**AI 生成质量**”，不是“整条产线全都能跑”。这个阶段如果范围太大，你最后根本不知道失败是失败在模型、结构控制、还是工程接入。

### 2. 本地生成核心

你这部分的技术选型基本可保留：

- **ComfyUI** 作为工作流编排
- **SDXL** 作为基础生成模型
- **LoRA** 做项目风格微调
- **ControlNet** 做结构约束
- **IP-Adapter** 做风格/参考一致性

但我建议你在 Phase 1 里把 ControlNet 目标定得更明确：

- 对环境 tileable 材质：优先用 **depth / normal / canny**
- 不要一上来追求“严格 UV 对齐”
- 更现实的是追求“表面结构可控”和“可平铺性还不错”

因为很多纯贴图生成其实不一定是从精确 UV baking 逆推出贴图，而更像是“以白模 render / height hint / edge hint 作为结构控制条件生成材质候选”。

### 3. 先只做“候选图”而不是最终资产

也就是说 Phase 1 的输出应是：

```
{
  "candidate_set": [
    {"id": "c1", "basecolor_preview": "...", "seed": 123},
    {"id": "c2", "basecolor_preview": "...", "seed": 456}
  ]
}
```

先不要要求“一步直接出完整 final PBR pack”。

### 4. 评估标准

Phase 1 不看“是不是完美”，只看这 4 件事：

- 结构是否受控
- 风格是否接近项目参考
- 候选之间是否有可选性
- 是否至少有一部分结果值得进入下一阶段

### Phase 1 的交付物

到阶段结束时，你最好拿到这些东西：

- 1 套固定的 ComfyUI JSON workflow
- 1 个小数据集和对应 LoRA
- 2 类材质的 20~50 个生成样本
- 1 份人工评审表：哪些结果“可继续”，哪些“不行”
- 1 套最初版 prompt 模板

### Phase 1 成功标准

如果满足下面任意两条，就可以进 Phase 2：

- 生成的 4~8 个候选里，**至少 1~2 个会被美术认为值得继续修**
- ControlNet / IP-Adapter 明显提升了结构与风格稳定性
- LoRA 对项目风格的收敛是可见的

------

## Phase 2：资产化与可交付期

目标变成：

**把“生成候选图”变成“合格的 PBR 材质包”，并能半自动进 UE。**

这一阶段，就是把你方案里的生成部分，和我前面方案里的 reconstruction / QC / import 合到一起。原因很简单：AI 生成最容易出的问题，不是“不会出图”，而是“出的是好看的图，但不是合格贴图资产”。所以 Phase 2 的核心不是再堆更多生成模型，而是补齐 **PBR 重建、质检、导入**。这也是为什么 Substance Automation Toolkit 仍然很有价值：它支持脚本化创建/修改 graph 和自动化 Substance 任务，适合承接 AI 生成后的材质处理与重建。

### Phase 2 要做什么

### 1. 增加中间服务层

这时再引入你说的 **FastAPI** 很合适，但我建议 Phase 2 里先别上过重的分布式集群，先做一个清晰的中间件：

- 收参数
- 收参考图
- 调用 ComfyUI workflow
- 把输出送到 reconstruction
- 记录任务状态

任务状态可以先简化成：

```
queued -> generating -> reconstructing -> qc -> ready_for_import
```

Celery + Redis 可以在 Phase 2 后半段引入，但不是最先的阻塞项。

### 2. 做 Reconstruction Service

这是 AI-first 能不能“生产可用”的分水岭。

主要做 4 件事：

- **去光照 / delight**
- **无缝化 / seamless**
- **PBR 通道补齐**
- **物理纠偏**

你原文里提到 Materialize / Substance Designer headless，我赞同方向，但建议表述成更通用一点：

- 有条件就用 **Substance Automation Toolkit + 预设 Graph**
- 没条件也可以先用 Python + OpenCV + 若干启发式算法起一个初版

最终目标是从候选图得到：

- BaseColor
- Normal
- Roughness
- AO
- Height（可选）
- Metallic（按类别规则生成或估计）

### 3. 做第一版 QC

这一层必须上，不然你永远无法判断系统有没有稳定性。

第一版 QC 不用太复杂，但必须至少有：

- 分辨率、格式、命名检查
- tile 边缘差异检查
- normal 合法性检查
- roughness / metallic 分布检查
- 是否存在明显 baked lighting

### 4. 接 UE，但先轻量接

到 Phase 2，才开始做 UE 接入。Epic 官方文档说明 Interchange 是可自定义、异步、可扩展的导入框架，而且可以用 pipeline stack 自定义导入流程。

但我建议这里分两层：

- **Phase 2A**：先用 Unreal Python / Editor Utility 完成导入
- **Phase 2B**：再考虑 Interchange pipeline 自定义

也就是先实现：

- 自动导入贴图
- 自动设 sRGB / compression
- 自动创建 Material Instance
- 自动绑定 Master Material

而不是一上来就写很重的 C++ 导入管线。

### Phase 2 的交付物

这阶段结束，你应该拿到：

- 一个可调用的 FastAPI 服务
- 一套可重跑的 ComfyUI workflow + 参数模板
- 一个 reconstruction 流程
- 一套基础 QC report
- 一个 UE 一键导入脚本
- 至少 1 类材质能从任务创建走到 UE 中的 MI 自动生成

### Phase 2 成功标准

满足这些，才算过关：

- 对单一材质类，AI 生成结果能稳定转成完整 PBR 包
- 通过 QC 的结果能自动导入 UE
- 美术不需要手工从头做，只需要“选 + 微调”
- 失败样本能被 QC 拦住，而不是混进资产库

------

## Phase 3：生产化与规模化期

目标变成：

**从“单机可跑通”变成“团队多任务、长期可维护地跑”。**

这一阶段已经不是单纯模型问题，而是产线问题。你前面的模型方案在这里会退居“生成工位”，而我前面强调的任务编排、版本管理、审核流、元数据追踪，会变成主角。

### Phase 3 要做什么

### 1. 服务化与队列化

这时再把中间件真正扩成生产服务：

- FastAPI 负责入口
- Celery / Redis 或等价队列负责调度
- ComfyUI worker 池负责生成
- Reconstruction worker 池负责材质重建
- QC worker 负责评分
- Import worker 负责 UE staging

### 2. 元数据与版本管理

每个材质任务都要有完整留痕：

- prompt
- negative prompt
- reference images
- workflow version
- LoRA version
- ControlNet 配置
- seed
- reconstruction graph version
- QC 结果
- reviewer 决策

这一步是生产化最容易被忽略、但长期最值钱的部分。没有它，你以后没法：

- 复现一个成功结果
- 查某类失败是不是某个 LoRA 引起
- 对同类材质做经验复用

### 3. 风格与标准层

这时才值得引入更系统的“项目材质标准”。

这里我建议你把中间表示尽量往 **OpenPBR / MaterialX 思路** 靠，因为 OpenPBR 是 ASWF 托管、MaterialX 子项目下的开放标准，适合做跨工具材质表述的统一参考。

这不一定意味着你马上把 UE 材质全转 MaterialX，而是说：

- 你的任务 schema
- 你的材质属性命名
- 你的 PBR 校验逻辑

最好不要完全是临时拍脑袋字段，而是尽量接近标准表述。

### 4. 审核与回流

第三阶段一定要有 reviewer UI 或最小化审核页面。

核心动作就三个：

- Approve
- Reject
- Regenerate

然后把结果回写到数据层，形成你的“数据飞轮”：

- 哪类 prompt 更稳定
- 哪个 LoRA 更容易过审
- 哪类材质总是在 roughness 上翻车
- 哪类资产 AI-first 不适合，应该退回 procedural-first

### 5. 分类分层策略

到 Phase 3 时，不要还想着“一条 AI-first 流程吃掉所有资产”。

应该做分层：

- 一级：AI-first
    - 墙面、地面、混凝土、石头、泥地、污渍、decal
- 二级：AI-first + 强 QC + 人审
    - 金属、木头、布料类环境资产
- 三级：AI-assisted only
    - 角色皮肤、脸、hero asset 关键表面

### Phase 3 的交付物

你应该拿到：

- 一个可多人使用的任务系统
- 版本化的 workflow / LoRA / QC 规则
- 基础审核界面
- UE 中的 staging / approved 资产路径规范
- 一套明确的资产分级策略

### Phase 3 成功标准

满足这些，才算真的“生产可用”：

- 同一类材质可持续批量产出
- 失败任务能定位原因并复现
- 多人能同时提任务，不靠单机手工盯流程
- 上线资产都带有来源、版本、QC 与审核记录

------

## 我帮你收束成一版最实际的路线

如果按“先小后大”的真实工程顺序，我会这样排：

### Phase 1：模型验证

**ComfyUI + SDXL + LoRA + ControlNet + IP-Adapter，本地跑通单类材质候选生成。**
 先证明 AI-first 的视觉结果真的够格。

### Phase 2：资产化

**FastAPI 包装任务，Substance/算法做 PBR 重建，做基础 QC，并自动导入 UE。**
 先证明结果不只是“好看”，而是“能作为资产进入项目”。

### Phase 3：生产化

**服务化、队列化、版本化、审核化、标准化。**
 先证明这不是你电脑上的 demo，而是团队能长期使用的系统。

------

## 我对你这套方案的一个关键修正

你原方案里有一句隐含前提是：

> 白模截图 + 参考图 = 目标 PBR 贴图

这句话适合当 Phase 1 的验证口号，但放到生产期需要改成：

> 白模/结构条件 + 风格参考 + 生成式候选
>  **再经过 PBR 重建、QC、导入与审核**
>  才能变成目标 PBR 贴图资产。

也就是说，**生成模型负责主干的“内容生成”**，但 **reconstruction + QC + import 才负责“把内容变成资产”**。

这个改动很关键，因为它决定了你不会把难题全压到模型上。



# 基于 Ubisoft Chord 思路及 MatSynth 数据集的实现细节

这是一个非常有野心且含金量极高的实战方向！作为向 AI 算法工程师转型的核心项目，复现顶会/大厂的优秀论文是非常完美的练手过程。

**答案是：你可以“大致”复现它的核心逻辑，但必定会遇到“论文没有写的工程暗坑”。**

学术论文为了篇幅和展示创新点，通常只讲核心网络（Architecture）和理想的实验结果，而真正让模型达到“工业可用”状态的预处理、数据清洗和超参数（即算法工程师常说的“炼丹手感”），往往是被一笔带过的。

基于 Ubisoft CHORD 的思路以及 PBR 材质生成的通用深度学习范式，以下是你复现时需要构建的核心模块和实现细节思路：

### 1. 数据预处理 (Data Preprocessing)

虽然 MatSynth 是现成的，但你不能直接把整个数据集塞进模型。

- **对齐与裁切 (Alignment & Cropping):** 必须确保 Base Color、Normal、Roughness、Metallic 严格像素级对齐。通常需要将高分辨率图像随机或滑动裁切成 $512 \times 512$ 或 $1024 \times 1024$ 的 Patch 以适应显存。
- **数据增强 (Data Augmentation):** 仅做几何变换（如旋转、翻转）。**千万不要**对 PBR 贴图做随意的色彩抖动（Color Jitter），因为这会破坏物理准确性（例如 Metallic 的值域被改变后就不再是纯金属或非金属了）。
- **通道打包 (Channel Packing):** 工业界通常将 Roughness、Metallic 和 AO 打包进一张图的 RGB 通道（即 ORM 贴图），这在预处理时需要提前转换好，能有效减少模型的输出通道数，降低拟合难度。

### 2. 网络框架设计 (Network Architecture)

CHORD (Chain of Rendering Decomposition) 的核心思想是**“链式/级联”**。你不需要从零手写卷积网络，直接站在巨人的肩膀上：

- **Base Architecture:** 建议采用基于 **Stable Diffusion (SD)** 的 Latent Diffusion Model (LDM) 架构，或者更轻量级的 **Pix2PixHD / ControlNet** 架构。
- **Conditioning (条件注入):** 输入的 Base Color 就是你的“条件（Condition）”。
- **输出分支 (Multi-head Output):** 你可以设计一个主干网络提取特征（Encoder），然后接多个独立的解码器（Decoder Heads），分别负责吐出 Normal、Roughness 和 Metallic。

### 3. 训练策略与损失函数 (Training Strategy & Losses)

这是复现中最考验算法功底的部分。

- **基础重构损失 (Pixel-level Loss):** 对每一种贴图计算 $L_1$ 或 $L_2$ 损失，确保生成的贴图逼近 Ground Truth。
- **法线特定损失 (Normal Loss):** 法线贴图非常特殊，微小的像素误差在光照下会被无限放大。需要引入余弦相似度损失（Cosine Similarity Loss）来约束法线向量的方向。
- **可微渲染损失 (Differentiable Rendering Loss) [核心亮点]:** 既然最终目标是在引擎中渲染，最好的约束就是“渲染结果”。引入一个可微的 BRDF 渲染层（如 PyTorch3D 中自带的），用生成的 PBR 贴图结合环境光（HDRI）计算出一张渲染图，再与用 Ground Truth 贴图算出的渲染图计算 $L_1$ 损失。这能倒逼模型去理解物理光影，而不是死记硬背像素。

### 4. 推理与后处理 (Inference & Post-processing)

AI 生成的图在引擎里往往还差最后一口气，需要写一些后处理脚本。

- **无缝平铺 (Seamless Tiling):** 游戏引擎要求材质是可平铺的（Tileable）。推理时，可以通过在网络的卷积层中采用循环填充（Circular Padding），或者在后处理时将边缘混合，强制消除接缝。
- **值域截断 (Value Clamping):** 深度学习输出的是浮点数，但物理规则是死板的。例如 Metallic 通常应该趋近于 0（绝缘体）或 1（纯金属）。后处理需要根据阈值对这些通道进行 Binarize（二值化）或严格的 Clamp，防止引擎中出现奇怪的高光。

------

**论文不会告诉你的“暗坑”：**

多任务学习（同时预测多种贴图）极易发生**梯度冲突（Gradient Interference）**。可能你的 Normal 越练越好，但 Roughness 突然崩了。这需要你花费大量时间去调整各个 Loss 之间的权重比例（Weight Balancing），甚至使用动态权重调整策略。



## 其他细节

CHORD 的论文已经公开了它的核心方法：这是一个 **generate-and-estimate** 框架，前半段用文本到图像模型生成带一致光照的 texture RGB，后半段再用一个链式的 SVBRDF 估计流程，按 **basecolor → normal → roughness/metalness** 顺序预测；并且论文明确写了它用了 **SDXL** 做 texture RGB 生成，material estimation 训练用了 **两阶段训练**、**LEGO-conditioning**、**image-space combined loss**、**normal 的 cosine loss**，以及多次随机光照下的 render loss。

但你要有一个现实预期：**你大概率能复现方法，不太可能精确复现 Ubisoft 的最终质量曲线。** 论文自己写了，material estimation 训练集不是只有 MatSynth，而是 **MatSynth + private data**，总计增广后 **28,344 materials**；这意味着只靠公开数据，你最多做到“同路线、同范式、近似实现”，而不是完全同分布复现。

还有一个很关键的法律点，你现在的判断需要再修正一下：**CHORD 官方代码/权重后来已经开源了，但许可证是 Ubisoft Machine Learning License，明确是 Research-Only，禁止商用。** 另一方面，**MatSynth 不是 100% 纯 CC0**：论文和数据卡都写了它主要来自 CC0 与 CC-BY 来源，且包含一部分 **CC-BY** 材质，并且保留了每个材质的 license / author / source metadata。也就是说，你如果是为了未来商业落地，**可以参考 CHORD 思路自己重做，但不能直接把 Ubisoft 的代码/权重拿去商用；同时你用 MatSynth 训练时也要做 license provenance 管理，不能简单地把整个数据集当成“全 CC0 随便用”。** 

你前面那份总结已经覆盖了很多主干，但还**漏了几个非常工程化、而且很影响成败的点**：

**第一，数据规范化不只是裁切和增强，还包括“材质语义与物理约定统一”。**
 MatSynth 同时提供 basecolor、diffuse、normal、height、roughness、metallic、specular 等图，并明确 normal 采用 **OpenGL convention（Y+）**，height 是 **16-bit 单通道**。这意味着你在训练前必须先统一自己的目标表示：到底学 metal/rough 还是 spec/gloss，normal 是 OpenGL 还是 DirectX，height 是否参与，以及引擎侧导入时是否要翻转 G 通道。这个如果不统一，训练能收敛，但进 UE/Unity 后会“看起来不对”。

**第二，论文默认了一个很强的前提：输入 texture RGB 必须满足一致的、可解释的光照。**
 CHORD 的 normal 预测不是直接吃 RGB，而是先从 RGB 和 basecolor 计算近似 irradiance，再预测 normal；roughness / metalness 还要先估计光照方向，再做一个离散网格搜索得到近似最优组合图，再把它作为条件输入后续预测。也就是说，这不是“任意贴图 → PBR”的纯黑盒，它很依赖前面生成的 RGB 符合那个受控的光照假设。你的工程实现里如果把第一阶段换成更自由的图像生成器，却不维持这套光照先验，后面 estimation 的效果会明显掉。

**第三，你前面提到 multi-head decoder，但 CHORD 的关键不只是多头，而是“共享 + 模态专属”的权重切分。**
 论文明确说，直接 chained pipeline 会有 shared weights 的 modality interference，于是他们引入 LEGO-conditioning：共享中间 U-Net block，但对不同 target channel 使用独立的 first down-block、last up-block 和 conv-out。这个设计比“一个 encoder + 多 decoder head”更像是扩散 U-Net 里的**局部参数隔离**，本质是在抑制多任务梯度冲突。你如果只做普通 multi-head，能跑，但未必能复现它解决冲突的效果。

**第四，tileability 不是后处理小问题，而是训练时就写进了网络归纳偏置。**
 论文明确写了：为了可平铺，他们对所有卷积层使用 **circular padding**。同时他们也承认这会在 glossy surface 上带来一个副作用：边缘高光会 wrap-around，导致整张图出现不自然的边缘泄漏。这个点非常重要，因为它意味着你的“无缝平铺”方案不能只靠最后做一层边缘融合；你需要在训练、损失、甚至 glossy 类材质筛选上联动处理。

**第五，你还没显式考虑“尺度信息”。**
 MatSynth 附带 material physical size metadata。对材质生成来说，砖缝多宽、织物纹理多密、木纹周期多长，本质上都和物理尺度有关。如果不把 scale 纳入训练或检索条件，你训练出来的模型很容易生成“看起来像，但密度不对”的材质，这在游戏里一旦铺到大面积墙地面上会很假。这个在 demo 里不一定暴露，但在生产里很要命。

**第六，你漏了“数据筛选与 caption 体系”的重要性。**
 CHORD 的第一阶段不是拿海量随便的图片训练，而是基于 SDXL，微调在 **1,000 张高质量 texture rendering images + descriptive captions** 上。也就是说，文本条件质量和渲染图质量非常重要。你如果 Phase 1 想工程化，不能只想网络，还要单独做一套材质 caption schema：材质类别、表面状态、尺度词、湿度、磨损、规则性、是否有明显结构线、是否有金属感等。否则 text-to-material 的 controllability 会差很多。

**第七，评测体系不能只看像素误差。**
 CHORD 论文里除了 PSNR / LPIPS 这类指标，还专门强调 render loss，多次随机光照渲染后再比较，因为最终目标是“渲染正确”，不是“贴图像素最像”。所以你自己的复现项目里，最好一开始就定义三层评估：

1. map-level：L1 / cosine / LPIPS；
2. render-level：多光照、多视角 relight 误差；
3. engine-level：在 UE/Unity 中固定 HDRI + rotating directional light 的主观和自动化评估。
     否则你很容易把模型练成“看图不错，上引擎发飘”。

**第八，商业化真正缺的不是“能不能复现”，而是“可审计性”。**
 如果你的目标是商用管线，那除了模型本体，还需要补这几个系统模块：

- 数据来源追踪与 license 过滤
- 训练样本 blacklist / dedup / near-duplicate 检测
- 材质类别不平衡采样
- 推理结果 QC：tileability、值域、法线合法性、roughness 分布、metalness 二值化倾向
- 引擎导入校验：ORM packing、normal convention、sRGB/linear 设置
     这些东西论文里通常不会展开，但在生产里比模型本身还更像“工程含量”。这点从 MatSynth 自带 per-material metadata 其实也能看出，数据治理本来就是这个方向的一部分。

所以我的结论是：

**你现在这套思路是对的，但还少了 4 个维度：**

1. **表示统一**：normal/spec-metal/height/ORM/颜色空间
2. **先验约束**：受控光照、tileability、尺度
3. **训练架构细节**：LEGO-conditioning，而不只是普通 multi-head
4. **生产治理**：license、QC、引擎导入一致性

如果你是要把这个做成一个**可落地的个人转型项目**，我建议目标不要定成“复现 Ubisoft CHORD full”，而是定成：

**“基于 MatSynth，做一个可商用数据闭环下的 CHORD-inspired PBR material pipeline”**

这个目标更强，也更现实。因为：

- 算法上，你有论文路线可依；
- 法律上，你避开了 Ubisoft research-only 权重/代码；
- 工程上，你能把真正有价值的部分做出来；
- 面试上，这比“我复现了一篇论文”更像工业级项目。