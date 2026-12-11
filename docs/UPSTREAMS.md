# 上游项目对比

本项目位于一条社区相机逆向与机内滤镜生态中。各项目使用相似的内核钩子、控制协议和滤镜包格式，但在目标固件、产品形态和数据策略上不同。

## 总览

| 项目 | 目标平台 | 主要形态 | 滤镜数据 | 与本项目的关系 |
|---|---|---|---|---|
| [a7c-look-picker](https://github.com/harrisonzhenghanyu-web/a7c-look-picker) | ILCE-7C FW2.00 | 手动注入 + v3 loader + 浮层 | 原版 18 档及多套上游转换包 | 直接基础 |
| [a7c-203-look-kit](https://github.com/huannanfeng/a7c-203-look-kit) | ILCE-7C FW2.03 | 二进制工具链 + 注入脚本 | 18 档中文名包 | 内核模块与注入基础 |
| [sony-a7c-open-plugin](https://github.com/waisiwei17/sony-a7c-open-plugin) | ILCE-7C FW2.00 | SD 启动壳 + 插件平台 + 浮层 | 重调 18 档 + 扩展 11 档 | 重调数据与插件化体验参考 |
| [ZV-E10-Custom-LUT](https://github.com/dino2048/ZV-E10-Custom-LUT) | ZV-E10 FW2.02 / 2.03 | 原生菜单 + SD 热导入 + 完整训练流水线 | 索尼、富士、理光、柯达、徕卡等 | 协议、内核与数据上游 |

## 一致点

- 使用 `zvc_fl4` 系列内核模块接管成像管线中的矩阵、Gamma 和 3D 网格。
- 使用 `FD_*` 特殊文件描述符协议装载和选择滤镜。
- 使用 `ZVLOOK01` 格式描述滤镜记录。
- 使用 Sony widget 机制在拍摄界面显示浮层。
- 都以非官方、非商业社区项目形式维护。

## 不同点

### 1. 目标固件不同

- `a7c-look-picker`：FW2.00
- `a7c-203-look-kit`：FW2.03
- `sony-a7c-open-plugin`：FW2.00
- 本项目：**FW2.02**

2.02 不是 2.00 和 2.03 的简单中间态。它的 `AV-CAM.BIN` 与 2.03 逐字节相同，但用户态 `libObj` 的布局不同，因此需要独立移植 payload。相关证据见 [`research/FIRMWARE-DIFF-AUDIT.md`](research/FIRMWARE-DIFF-AUDIT.md)。

### 2. 持久化模型不同

- 本项目：手动分级注入，功能状态在 RAM，不开机自启。
- `sony-a7c-open-plugin`：通过 `/etc/ld.so.preload` 和 `/setting/a7c_boot/` 建立持久启动链，再用 SD 卡 `/mods/` 扩展插件。
- `ZV-E10-Custom-LUT`：原生菜单集成，支持 SD 卡热切换和机内多包管理。

本项目借鉴了前者的功能体验，但没有继承其持久化启动面。

### 3. 数据策略不同

- 原版 18 档：来自 `a7c-look-picker`，保留上游拟合结果。
- 重调 18 档：来自 `sony-a7c-open-plugin`，作者针对 A7C 实拍重新调整了矩阵、Gamma 和 3D 网格。
- 本项目允许用户二选一，但重调数据受上游再分发限制，因此不随仓库公开托管。

### 4. 研究开放程度不同

`ZV-E10-Custom-LUT` 提供完整的 v2 内核源码、24 项动态色度和训练流水线；`a7c-look-picker` 提供 v3 loader 和浮层源码；`a7c-203-look-kit` 主要发布二进制；`sony-a7c-open-plugin` 的部署工具开源，但核心插件二进制闭源。

本项目把 **FW2.02 的兼容性结论、二进制证据和未来 v2 内核移植评估** 整理成研究文档，供后续维护和跨版本移植参考。

## 为什么保留独立仓库

如果直接把代码提交给面向 2.00 或 2.03 的项目，2.02 的固件锁、payload 偏移和验证流程很容易被淹没。独立仓库可以：

- 明确锁定 FW2.02，避免误装到其他固件；
- 保留两套数据选择，而不改变上游项目的数据策略；
- 公开跨版本研究证据；
- 提供一条不依赖持久化启动壳的使用路径。
