from __future__ import annotations
from pathlib import Path
import re


def build_ue_import_script(
    bundle_dir: str,
    destination_path: str = "/Game/AI_Materials/MI_AIGen_001",
    master_material_path: str = "/Game/Materials/M_MasterPBR_AIGen.M_MasterPBR_AIGen",
) -> str:
    # 解析为绝对路径，UE Python 的 CWD 是 UE 项目根目录，相对路径会找不到文件
    bundle_path = Path(bundle_dir).resolve()
    bundle_abs = bundle_path.as_posix()
    bundle_name_raw = bundle_path.name
    bundle_name = re.sub(r"[^A-Za-z0-9_]", "_", bundle_name_raw)
    if not bundle_name:
        bundle_name = "material"

    base_tex_name = f"T_{bundle_name}_B"
    normal_tex_name = f"T_{bundle_name}_N"
    orm_tex_name = f"T_{bundle_name}_ORM"
    dest_dir, mi_name = destination_path.rsplit("/", 1)

    return f'''\
import unreal

bundle_dir           = r"{bundle_abs}"
dest_dir             = "{dest_dir}"
mi_name              = "{mi_name}"
master_material_path = "{master_material_path}"
base_tex_name        = "{base_tex_name}"
normal_tex_name      = "{normal_tex_name}"
orm_tex_name         = "{orm_tex_name}"

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()

# --- 检查 Master Material 是否存在，不存在则警告后跳过 MI 创建 ---
master_mat = unreal.load_asset(master_material_path)
if master_mat is None:
    print(f"[WARNING] Master material not found: {{master_material_path}}")
    print("[WARNING] Textures will be imported, but MI creation will be skipped.")
    print("[WARNING] Please create M_MasterPBR_AIGen in your UE project first.")

# --- 导入贴图（按规范重命名）---
for filename, destination_name in [
    ("basecolor.png", base_tex_name),
    ("normal.png", normal_tex_name),
    ("orm.png", orm_tex_name),
]:
    task = unreal.AssetImportTask()
    task.filename        = f"{{bundle_dir}}/{{filename}}"
    task.destination_path = dest_dir
    task.destination_name = destination_name
    task.automated       = True
    task.replace_existing = True
    task.save            = True
    asset_tools.import_asset_tasks([task])

# --- 加载导入结果，逐一做 None 检查 ---
base_tex   = unreal.load_asset(dest_dir + "/" + base_tex_name)
normal_tex = unreal.load_asset(dest_dir + "/" + normal_tex_name)
orm_tex    = unreal.load_asset(dest_dir + "/" + orm_tex_name)

for name, tex in [(base_tex_name, base_tex), (normal_tex_name, normal_tex), (orm_tex_name, orm_tex)]:
    if tex is None:
        print(f"[WARNING] {{name}} texture not found after import, check the bundle path.")

# --- 修正贴图属性（sRGB / Compression）---
# normal: 关闭 sRGB，设为 TC_Normalmap，并翻转 G 通道（OpenGL -> DirectX）
if normal_tex:
    normal_tex.compression_settings = unreal.TextureCompressionSettings.TC_NORMALMAP
    normal_tex.srgb = False
    normal_tex.flip_green_channel = True
    unreal.EditorAssetLibrary.save_loaded_asset(normal_tex)

# orm: 关闭 sRGB，设为 TC_Masks（线性多通道数据）
if orm_tex:
    orm_tex.compression_settings = unreal.TextureCompressionSettings.TC_MASKS
    orm_tex.srgb = False
    unreal.EditorAssetLibrary.save_loaded_asset(orm_tex)

# --- 创建 Material Instance ---
if master_mat is None:
    print("[SKIP] MI creation skipped.")
else:
    # 同名 MI 已存在时先删除，避免生成副本
    existing_path = f"{{dest_dir}}/{{mi_name}}"
    if unreal.EditorAssetLibrary.does_asset_exist(existing_path):
        unreal.EditorAssetLibrary.delete_asset(existing_path)
        print(f"[INFO] Deleted existing asset: {{existing_path}}")

    factory = unreal.MaterialInstanceConstantFactoryNew()
    mi = asset_tools.create_asset(mi_name, dest_dir, unreal.MaterialInstanceConstant, factory)
    unreal.MaterialEditingLibrary.set_material_instance_parent(mi, master_mat)

    if base_tex:
        unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "BaseColorTex", base_tex)
    if normal_tex:
        unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "NormalTex",    normal_tex)
    if orm_tex:
        unreal.MaterialEditingLibrary.set_material_instance_texture_parameter_value(mi, "ORMTex",       orm_tex)

    unreal.EditorAssetLibrary.save_loaded_asset(mi)
    print("Import completed:", mi.get_path_name())

print("Done.")
'''
