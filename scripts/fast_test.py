import torch
from torch.utils.data import DataLoader, Subset
from matpipe.models.baseline.rgb2pbr_unet import RGB2PBRUNet
from matpipe.data.dataset_rgb2pbr import RGB2PBRDataset
from matpipe.training.trainer import Trainer

# 
# --- dataset ---
ds = RGB2PBRDataset(
    manifest_path="data/manifests/materials.jsonl",
    split_ids_path="data/splits/train.txt",
    image_size=512,
)
loader = DataLoader(ds, batch_size=2, shuffle=True)
batch = next(iter(loader))


# --- model forward ---
# 标准 U-Net
model = RGB2PBRUNet(in_channels=3, base_channels=64)
model.eval()

with torch.no_grad():
    pred = model(batch["diffuse"])

# --- 验证 是否拿到正确的 shape 和值域---
expected = {
    "basecolor": (2, 3, 512, 512),
    "normal": (2, 3, 512, 512),
    "roughness": (2, 1, 512, 512),
    "metallic": (2, 1, 512, 512),
}


print("\n=== Step 4: Model Forward ===")    # material_id, diffuse, basecolor, normal, roughness, metallic
all_ok = True
for name, exp_shape in expected.items():
    t = pred[name]
    shape_ok = tuple(t.shape) == exp_shape
    range_ok = float(t.min()) >= -1.0 and float(t.max()) <= 1.0
    status = "OK" if (shape_ok and range_ok) else "FAIL"
    if status == "FAIL":
        all_ok = False
    print(f"  {name:10s}  shape={tuple(t.shape)}  "
        f"min={t.min():.3f}  max={t.max():.3f}  [{status}]")

print(f"\n{'通过' if all_ok else '有问题，检查上面的 FAIL 项'}")


# === 5. Trainer 10-sample overfit ===
# 取极少量样本，跑很多 epoch，看 loss 能不能降到接近 0
# 这一步的目的不是验证泛化能力，而是验证训练链路本身没有 bug:
# - 如果 loss 持续下降 -> 模型、loss 函数、optimizer 都连线正确
# - 如果 loss 不降或乱跳 -> 说明某个环节有问题，比如 loss 算错了、梯度没回传、学习率太大

# 只取前 10 条做 overfit
subset = Subset(ds, list(range(min(10, len(ds)))))
train_loader = DataLoader(subset, batch_size=2, shuffle=True)

model = RGB2PBRUNet(in_channels=3, base_channels=64)
optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)

print(torch.cuda.is_available())        # 应该是 True
print(torch.cuda.get_device_name(0))    # 应该是 显卡名
trainer = Trainer(
    model=model,
    optimizer=optimizer,
    device="cuda",          # 如果用 cpu 写 "cpu"
    output_dir="outputs/runs/overfit_test",
    loss_weights={
        "basecolor_l1": 1.0,
        "normal_l1": 1.0,
        "normal_cosine": 1.0,
        "roughness_l1": 1.0,
        "metallic_l1": 1.0,
    },
)

print("\n=== Step 5: Trainer 10-sample overfit ===")
trainer.fit(train_loader, train_loader, epochs=30) # val 也用 train_loader，只看能不能拟合