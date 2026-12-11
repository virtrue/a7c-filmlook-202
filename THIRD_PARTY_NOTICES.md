# 第三方来源与许可说明

本仓库的原创脚本和文档采用 **PolyForm Noncommercial License 1.0.0**。但仓库内不同文件来自不同上游，必须同时遵守对应许可。使用本项目即表示你接受这些条款。

## 组件清单

| 组件 | 上游 | 许可 | 本仓库中的处理 |
|---|---|---|---|
| v3 loader、浮层、原版 18 档数据 | `harrisonzhenghanyu-web/a7c-look-picker` | PolyForm Noncommercial 1.0.0 | 按原许可随仓库分发，保留 Required Notice |
| RAM loader / payload 机制 | `PCIEARIA/A6400-Extra-Menu` | PolyForm Noncommercial 1.0.0 | 经 a7c-look-picker 间接使用，保留 Required Notice |
| `zvc_fl4_203.ko`、FW 2.02 payload/hook | `huannanfeng/a7c-203-look-kit` | MIT（原创代码）；索尼固件衍生物另有风险声明 | 按上游声明随仓库分发 |
| FD_* 协议、ZVLOOK01 格式、滤镜数据来源 | `dino2048/ZV-E10-Custom-LUT` | 项目代码 GPL-3.0；早期 zvc_fl4 组件 MIT；第三方数据各自条款 | 仅使用格式、协议和数据，不并入 GPL 源码 |
| USB Service Mode 依赖 | `dino2048/zv-e10-toolkit` | MIT | `setup.ps1` 单独克隆，不提交到本仓库 |
| Sony USB 协议依赖 | `ma1co/Sony-PMCA-RE` | MIT | 作为 zv-e10-toolkit 子模块安装 |
| 作者重调 18 档 | [`waisiwei17/sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin) | PolyForm Noncommercial 1.0.0，另有禁止未经许可再分发预编译二进制的 NOTICE | **不随仓库分发**；仅提供选项说明和官方入口 |

## Required Notice

- Copyright 2026 a7c-look-v3 contributors.
- Copyright 2026 A6400 Extra-Menu contributors.
- Copyright (c) 2026 dino2048.
- Copyright 2026 Sony a7C (ILCE-7C) Open Plugin Project Contributors.

## 滤镜数据来源

原版 18 档来自 `a7c-look-picker` 的 `looks-v3-cn.bin`。其上游数据来源包括：

- 柯达部分与 CineStill 800T：改编自 GlassMeter by Glass Works，**CC BY 4.0**。署名：`Film looks by Glass Works, used under CC BY 4.0`
- Kodak 2383：以 Luttie Kodak 2383 Print 为拟合参考
- Leica M9 Standard / M9 Embedded / M10-R Standard：拟合参考来自 Erlla 的 Sony A7 IV 滤镜库
- 理光 GR III 与部分徕卡风格：以 Adobe Camera Matching 配置文件为拟合参考

这些数据是独立数据文件，不与本仓库的二进制链接或混编。

## 关于 waisiwei17 重调版

`waisiwei17/sony-a7c-open-plugin` 的上游 NOTICE 明确限制未经书面许可反编译移植、去署名重打包或二次再分发其预编译二进制。

因此本仓库：

- 不包含重调版 `.bin`
- 不包含从 `LookPicker.mod` 提取数据的工具
- 不提供重打包脚本
- 只在 `data/options/README.md` 说明官方入口和本地自备方式

如果用户自行准备重调版文件，必须自行遵守上游条款；不得把该文件提交回本仓库或公开分发。

## 依赖安装

`setup.ps1` 会克隆：

- `https://github.com/dino2048/zv-e10-toolkit`
- 其子模块 `https://github.com/ma1co/Sony-PMCA-RE`

这两个依赖不纳入本仓库版本控制，许可以各自仓库为准。

## 商标与免责

Sony、α7C、ILCE-7C 是 Sony Corporation 的商标。本项目与 Sony 无关，未获其授权或认可。修改相机内存可能导致设备异常或无法使用；使用者需自行承担风险。
