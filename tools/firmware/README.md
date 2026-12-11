# 固件研究工具

这些工具用于复现本文档中的跨固件比较与移植步骤：

- `extract_nflasha3.py`：从 Sony `nflasha3` FAT 启动分区镜像提取 8.3 文件
- `compare_files.py`：比较两个二进制文件，输出 SHA-256、大小和差异区间
- `scan_signatures.py`：按 JSON 签名表扫描固件，输出文件偏移和运行时 VA
- `relocate_payload.py`：重定位 Thumb payload 中的 `movw/movt` 绝对地址，并重建 4 字节 Thumb BL hook
- `a7c-fw202-hook-signatures.json`：本次 A7C FW2.02 分析使用的钩子签名表

研究脚本依赖 Capstone：

```powershell
python -m pip install -r .\requirements-research.txt
```

## 典型用法

```powershell
python .\tools\firmware\extract_nflasha3.py .\nflasha3-202.img AV-CAM.BIN --output .\avcam-202.bin
python .\tools\firmware\compare_files.py .\avcam-202.bin .\avcam-203.bin
python .\tools\firmware\scan_signatures.py .\avcam-202.bin .\tools\firmware\a7c-fw202-hook-signatures.json
```

`relocate_payload.py` 只适用于本项目验证过的 Thumb `movw/movt + BL` 模式，不是通用 ELF 重定位器。使用时必须先用源固件验证原始 hook 能被逐字节重建，否则不要继续。
