"""
把一个 output bundle 转成一个 `.py` UE 导入脚本，或者直接吐到某个目录供你在 UE 内执行。

第一版不需要直接 remote 控 UE，只需要：

- 生成 `import_material_x.py`
- 指向 basecolor / normal / orm
- 生成材质实例接线代码

用法：
    python scripts/export_to_ue.py --bundle outputs/predictions/test_concrete_010 \
                                   --out outputs/ue_scripts/import_concrete_010.py \
                                   --dest /Game/AI_Materials/MI_concrete_010 \
                                   --master-mat /Game/Materials/M_MasterPBR_AIGen.M_MasterPBR_AIGen

"""
from __future__ import annotations
import argparse
from pathlib import Path

from matpipe.ue_bridge.ue_python_writer import build_ue_import_script


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate UE Python import script from a material bundle")
    parser.add_argument("--bundle", required=True, help="Material bundle directory")
    parser.add_argument("--out",    required=True, help="Output .py script path")
    parser.add_argument("--dest",       default="/Game/AI_Materials/MI_AIGen_001",
                        help="UE destination asset path")
    parser.add_argument("--master-mat", default="/Game/Materials/M_MasterPBR_AIGen.M_MasterPBR_AIGen",
                        help="UE content path to the master material")
    args = parser.parse_args()

    script_text = build_ue_import_script(
        bundle_dir=args.bundle,
        destination_path=args.dest,
        master_material_path=args.master_mat,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(script_text, encoding="utf-8")
    print(f"UE import script written to: {out_path}")


if __name__ == "__main__":
    main()
