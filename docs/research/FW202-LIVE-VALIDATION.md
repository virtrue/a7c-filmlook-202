# FW2.02 实机验证摘要

设备：Sony ILCE-7C 一代  
固件：FW2.02 `39119_07.2025061901`  
验证时间：2026-12-10 至 2026-12-12

## 分级注入结果

| 阶段 | 验证内容 | 结果 |
|---|---|---|
| preflight | 固件、root、tmpfs、hook 原字节、cave 全零 | 通过 |
| ko | 模块加载、补丁回读、采样计数器进入真实成像管线 | 通过 |
| load | 滤镜包 CRC、记录 CRC、目录指纹、manifest | 通过 |
| ui | payload 完整回读哈希、hook 写入、`im.elf` 存活 | 通过 |
| reset | 拔电池约 30 秒后模块消失、hook 恢复、cave 全零 | 通过 |

## 两套数据

### 原版 18 档

- 文件：`data/options/upstream-original-18.bin`
- SHA-256：`151f7143fbdfa461c1d44d4b365f7a66b76c9670f519521359969fd054129150`
- 目录指纹：`45f384b9`

### 作者重调 18 档（本地验证，不随仓库分发）

- SHA-256：`c338035acffabb090085b0926d05f592b66653fbd320239e99f6f74874c64a4f`
- 目录指纹：`29a589ca`
- 内核包到 v1 记录的往返重排：18/18 槽零字节差异
- 受上游许可限制，不提交到公开仓库

## 运行时证据

- `FD_STAT` 显示 `catalog=18`，sampled 计数器随取景和拍摄递增。
- 浮层挂载后 `/tmp/u.log` 持续出现完整的 attach 序列。
- 换包后 manifest 第一行为 `ZV3 1 18 29a589ca`，与新包内容指纹一致。
- 普通关机后状态保留，符合 suspend-to-RAM 行为；拔电池约 30 秒后功能状态完全清除。

## 持久化副作用

功能注入在 RAM 中，但会留下少量文本文件：

- `/tmp/u.log`
- `/setting/zvc/load.log`
- `/setting/zvc/look-manifest.txt`
- `/setting/zvc/look-strength.txt`
- `/setting/zvc/v3/touch.log`

这些文件不参与开机自启。

## 未覆盖

- RAW 文件效果
- 视频效果
- 其他固件版本
- 其他相机型号
