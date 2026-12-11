# 固件差异证据复审 — 2026-12-09

## 旧比较工具的问题

`fwcompare.py` 用标准小端 FAT16 簇链读取 Sony 的 `nflasha3`。该机 FAT 簇链不是标准小端语义，导致大文件被截成第一个/第二个 16KiB 簇。因此旧输出中的：

- `AV-CAM.BIN = 16384B`
- `VMLINUX.BIN = 16384B`
- `INITRD.IMG = 16384B`

**不能作为有效比较证据**。

## 修正方法

根目录项给出的起始簇与文件大小在该镜像中呈连续布局；按 `data_offset + (start_cluster-2) * cluster_size` 读取完整文件长度，重新比较 FW2.02 备份与 FW2.03 官方镜像。

## 修正后的结果

| 文件 | 字节 | 差异 | 结论 |
|---|---:|---:|---|
| `AV-CAM.BIN` | 17,398,676 | 0 | **逐字节相同** |
| `BONOBO.BIN` | 172,144 | 0 | 相同 |
| `BT_FIRM.HCD` | 61,787 | 0 | 相同 |
| `DFE_APP.BIN` | 1,956 | 0 | 相同 |
| `DFE_DAT.BIN` | 65,536 | 0 | 相同 |
| `INITRD.IMG` | 2,183,168 | 5,077 | 不同 |
| `LDR_DRV.BIN` | 7,012 | 0 | 相同 |
| `LIF_APP.BIN` | 6,716 | 0 | 相同 |
| `VMLINUX.BIN` | 4,117,760 | 49 | 仅构建字符串/内嵌 initramfs 元数据 |
| `WOLE_APP.BIN` | 10,792 | 0 | 相同 |

AV-CAM.BIN SHA-256（两版相同）：

```text
0c77df5708ce672306a431ec26f4bce41765598b487402fe32eb887f3169c3b9
```

VMLINUX 的 49 字节差异包括：

- `u20-004` → `u20-016`；
- `Thu Jun 19 18:13:01 JST 2025` → `Sat Jan 31 03:18:22 JST 2026`；
- 内嵌 initramfs cpio 的 inode/mtime 元数据。

未发现可执行指令字节差异。

## 对移植的意义

- ko 的 5 个目标地址精确满足 `0x635C6000 + AV-CAM.BIN 文件偏移`，54 字节期望原字节与 FW2.02 镜像一致。
- ko vermagic `3.0.27_nl-rt106+ SMP preempt mod_unload ARMv7` 与 FW2.02 内核一致。
- 因此“补丁地址/原字节可移植”有强静态证据。
- 但运行时 VA 映射、可写性、cache 属性、未对齐访问、内核并发行为仍需实机确认；静态相同不等于零风险。

## 其他说明

`firmware-diff-report.txt` 的 ext 文件级比较只能作为线索：它还存在稀疏文件洞处理错误、fast symlink 被当文件内容、2.03 树混入 `udtrbody.bin_unpacked` 解包产物、只比较两个分区等问题。“ONLY IN 2.02” 列表包含大量符号链接，不能直接解释为文件删除。关键运行库应按实际解析后的文件复核。

此外，`libsencore.so` 体积与导出数量都发生变化，多个 libObj 直接依赖也有差异；因此“2.03 只是蓝牙增量、其余全树纯重编”没有被现有报告证明。对本次 LOOK UI 最相关的是 libObj 及其直接依赖，而不是蓝牙库。
