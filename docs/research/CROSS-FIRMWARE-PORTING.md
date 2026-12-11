# 跨固件版本兼容怎么做

这份文档把“从 FW2.03 工具移植到 FW2.02”的过程整理成可复现方法。它既适用于 A7C 的后续固件研究，也适用于其他使用相同 `zvc_fl4` / `ZVLOOK01` 架构的机型。

核心原则：**不要按版本号猜兼容性，要按文件、按段、按钩子逐层分类。** 相邻版本可能内核侧完全相同、用户态完全不同；也可能反过来。

## 1. 先定义兼容矩阵

开始前明确：

| 维度 | 源版本 | 目标版本 |
|---|---|---|
| 机型 | ILCE-7C | ILCE-7C |
| 固件 | 2.03 | 2.02 |
| 内核模块 | `zvc_fl4_203.ko` | 待验证 |
| 用户态 payload | `payload_ui14.bin` | 待移植 |
| 浮层 | `a7c-look-v3.so` | 待验证 |
| 滤镜包 | `ZVLOOK01 v1` | 待验证 |

把每一项标记为：`可复用`、`需重定位`、`需重新逆向`、`不适用`。不要在没有证据时把整条链标成“兼容”。

## 2. 获取并验证原始材料

需要两类材料：

1. 目标固件的完整 NAND 备份或分区镜像
2. 源固件的官方镜像或已知可用备份

对每个关键文件记录：

- 文件名
- 字节数
- SHA-256
- 所在分区
- 提取方式

本项目的备份目录是证据快照，**不等同于经过恢复验证的救援镜像**。实际研究中应额外保留至少两份独立备份。

## 3. 提取关键文件

A7C 的启动分区是 Sony `nflasha3` FAT 镜像。`AV-CAM.BIN`、`VMLINUX.BIN` 等文件位于根目录。

使用仓库工具：

```powershell
python .\tools\firmware\extract_nflasha3.py .\nflasha3-202.img AV-CAM.BIN --output .\avcam-202.bin
python .\tools\firmware\extract_nflasha3.py .\nflasha3-203.img AV-CAM.BIN --output .\avcam-203.bin
```

提取后必须核对大小和 SHA-256。不要只比较文件头或前几个扇区。

## 4. 做字节级分类比较

```powershell
python .\tools\firmware\compare_files.py .\avcam-202.bin .\avcam-203.bin
```

根据结果分类：

### A. 完全相同的文件

如果 `AV-CAM.BIN` 逐字节相同，内核侧补丁地址和原始字节可以直接复用。本例中：

- 大小：17,398,676 字节
- 差异：0
- SHA-256：`0c77df5708ce672306a431ec26f4bce41765598b487402fe32eb887f3169c3b9`

### B. 只有元数据不同的文件

例如内核版本字符串、initramfs 时间戳。需要确认差异不落在可执行指令或关键数据结构上。

### C. 可执行代码不同的文件

不能直接复用地址。需要重新定位 hook、cave、数据表和 continuation。

### D. 用户态库不同的文件

通常需要重新移植 payload，即使函数相对偏移相同，运行时基址也可能变化。

## 5. 内核模块移植

### 5.1 建立 VA 映射

本例使用：

```text
运行时 VA = 0x635C6000 + AV-CAM.BIN 文件偏移
```

映射必须用已知站点交叉验证，不能只凭单个地址猜测。

### 5.2 用原始字节签名扫描目标固件

签名来自模块源码中的 `*_orig` 数组。仓库提供了本例使用的签名表：

```powershell
python .\tools\firmware\scan_signatures.py .\avcam-202.bin .\tools\firmware\a7c-fw202-hook-signatures.json
```

输出示例：

```text
coord_v1                  file=0x837206 va=0x63dfd206
grid_adapter              file=0x83ae84 va=0x63e00e84
ec_gamma_v2               file=0x62e90a va=0x63bf490a
ec_return_v2              file=0x62ed20 va=0x63bf4d20
fl24_reader_v2            file=0x550026 va=0x63b16026
```

### 5.3 验证 continuation，而不只是验证前 12 字节

hook 覆盖的指令可能包含：

- `bl` 目标
- 寄存器搬运
- `pop` 恢复现场
- 尾部 `bx`

必须反汇编目标站点前后各 16-32 字节，确认 stub 的 continuation 假设仍成立。只匹配前 12 字节不够。

### 5.4 处理数据地址

PP/PE 模式变量、结构体指针等可能位于数据段，其 VA 不一定能通过文件偏移直接推出。找不到时只能降级功能，不能猜地址写入。

### 5.5 重新构建或修改 vermagic

如果目标内核版本不同，需要修改 `meta_fl4.S` 的 vermagic，并确认 `struct module` 布局兼容。本例两台设备内核版本一致，因此无需改动。

## 6. 用户态 payload 移植

### 6.1 确认映射基址和 hook/cave

对每个目标记录：

- 库基址
- hook VA
- hook 原始字节
- cave VA
- cave 大小
- cave 是否全零

### 6.2 判断是“基址平移”还是“结构变化”

比较源和目标中关键函数的字节。如果相对偏移一致，只是整体基址变化，可以按常量平移重定位。

本例中 FW2.02 与 FW2.03 的 `libObj` 关键站点文件偏移相同，运行时基址变化：

```text
FW2.03 base = 0x063BD000
FW2.02 base = 0x063DA000
shift     = +0x1D000
```

### 6.3 重定位 Thumb 绝对地址

本项目的 payload 使用 `movw/movt` 嵌入绝对地址。通用脚本：

```powershell
python .\tools\firmware\relocate_payload.py `
  --source .\payload_ui14.bin `
  --source-base 0x754e9d4 `
  --target-base 0x756b9d4 `
  --output .\payload_ui14_202.bin `
  --hook-source .\hook4.bin `
  --hook-from 0x69d551c `
  --hook-to 0x69f251c `
  --hook-output .\hook4_202.bin
```

脚本会：

1. 用源 hook 验证 Thumb BL 编码器可逐字节重建原文件
2. 找出 payload 中的 `movw/movt` 常量
3. 对固件地址范围常量统一加上 shift
4. 重建目标 hook

如果源 hook 无法重建，说明编码假设不成立，必须停止并重新分析。

### 6.4 全量扫描残留旧地址

重定位后再次反汇编，并扫描整个 payload 中是否还存在旧固件范围的 u32 常量。任何残留都视为失败。

## 7. 验证 loader 和浮层

### loader

检查：

- 包格式版本是否兼容
- 记录大小是否兼容
- CRC 和范围校验是否通过
- `FD_*` 协议是否一致
- catalog 是否可提交

### 浮层

优先确认是否通过 `dlsym(..., RTLD_DEFAULT)` 解析符号。如果是，浮层通常与固件版本无关；真正需要移植的是注入 payload，而不是 UI 本身。

## 8. 离线验证

### 8.1 主机回归

运行现有离线测试，确认部署门禁、失败即停、回读校验没有被破坏。

### 8.2 仿真验证

上游 `ZV-E10-Custom-LUT` 的 `test_fl4_arm.py` 使用 Unicorn 和真实 `AV-CAM.BIN` 夹具逐指令执行补丁。移植时应优先复用这种设施：

- 替换目标 VA
- 替换原始字节
- 替换 continuation
- 运行相同测试

仿真通过不代表实机一定成功，但能提前排除大多数编码和栈帧错误。

## 9. 分级实机验证

严格遵守：

```text
preflight → ko → load → ui
```

每一级都要有明确的失败即停条件：

| 阶段 | 必须检查 |
|---|---|
| preflight | 固件、root、tmpfs、hook 原字节、cave 全零 |
| ko | insmod、补丁回读、采样计数器进入成像管线 |
| load | 包 CRC、记录 CRC、manifest、目录指纹 |
| ui | payload 全量回读哈希、hook 回读、`im.elf` 存活 |

任何一步状态不确定：停止，拔电池约 30 秒，不要自动重试。

## 10. 复位与回退

- 普通关机是 suspend-to-RAM，不是重置。
- 拔电池约 30 秒可清除模块、补丁、payload、hook 和 catalog。
- 回退验证必须检查：模块消失、hook 恢复原始字节、cave 全零。
- 不要使用 `rmmod` 作为常规回退手段。

## 11. 本次 FW2.02 案例结果

| 项目 | 结果 |
|---|---|
| `AV-CAM.BIN` 2.02 vs 2.03 | 逐字节相同 |
| 内核 ko | 原样复用 |
| `libObj` 关键站点 | 文件偏移相同，基址 +0x1D000 |
| payload | 8 字节立即数重定位 |
| loader | 固件无关，直接复用 |
| 浮层 | 固件无关，直接复用 |
| 分级实机验证 | 全部通过 |

## 12. 工具复现结果

本仓库中的工具已用真实材料复跑：

- `extract_nflasha3.py` 提取的 `AV-CAM.BIN`：17,398,676 字节，SHA-256 与审计记录完全一致
- `scan_signatures.py` 复现了全部已知站点的文件偏移和 VA
- `relocate_payload.py` 只修改 4 个 `movw/movt` 常量，生成的 payload 与已验证文件逐字节一致
- 重建的 hook 为 `79 f3 5a da`，与实机验证文件逐字节一致

## 13. 常见错误

- 只看版本号，没有逐文件比较
- 只匹配 hook 前几个字节，没有验证 continuation
- 把数据段地址当成代码段地址推算
- 重定位后没有扫描残留旧 VA
- 没有验证源 hook 的 BL 编码就批量修改
- 跳过 `ko` 或 `load`，直接跑 `full`
- 把普通关机当成复位
- 在状态不确定时重复写入 hook
