# A7C FilmLook FW2.02

给 **Sony ILCE-7C 一代（FW 2.02）** 使用的非官方机内胶片滤镜工具。

名字里的 `FW2.02` 不是装饰：本项目专门针对 2.02 的固件布局完成移植和实机验证。目前社区其他项目主要面向 2.00 或 2.03，2.02 是这里独立支持的一档。

它把一套社区滤镜装进相机，让你在拍摄界面里通过浮层选择不同风格。功能注入只发生在内存中，**不会开机自动启动，也不改相机系统分区**。

> 本项目与 Sony 无关，未获 Sony 授权或认可。仅限非商业使用。

## 能看到什么

- 18 档滤镜：索尼创意外观、富士胶片模拟、理光 GR 风格
- 拍摄界面内浮层选档
- 每档独立强度记忆
- 两套可选数据：保守原版、强烈重调版

### 两套滤镜怎么选

| 选项 | 风格 | 如何获得 |
|---|---|---|
| **A. 原版 18 档** | 保留上游拟合结果，相对克制、自然 | 已随仓库提供，默认使用 |
| **B. 作者重调 18 档** | 针对 A7C 实拍重调，饱和度、对比和 3D 网格更强烈 | 按上游许可要求，由用户自行准备本地文件；上游项目：[`waisiwei17/sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin) |

B 的上游项目 [`waisiwei17/sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin) 明确限制再分发其预编译二进制，因此本仓库不附带 B 的数据，也不提供提取/重打包工具。准备方法见 [`data/options/README.md`](data/options/README.md)。

## 和其他项目的关系

这条技术路线来自同一个社区生态，本项目不是另起一套格式，而是把其中适合 **A7C FW2.02** 的部分整理成一条独立、可复现的安装路径。

| 项目 | 面向固件 / 机型 | 与本项目的关系 |
|---|---|---|
| [`a7c-look-picker`](https://github.com/harrisonzhenghanyu-web/a7c-look-picker) | A7C FW2.00 | 本项目的直接基础：v3 loader、浮层和原版 18 档数据来自这里 |
| [`a7c-203-look-kit`](https://github.com/huannanfeng/a7c-203-look-kit) | A7C FW2.03 | 内核模块和注入工具的基础来源；本项目将其移植到 FW2.02 |
| [`sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin) | A7C FW2.00 | 重调滤镜和插件化体验的来源；本项目仅支持其数据选项，不复用其持久化启动框架 |
| [`ZV-E10-Custom-LUT`](https://github.com/dino2048/ZV-E10-Custom-LUT) | ZV-E10 FW2.02 / 2.03 | 滤镜数据、`zvc_fl4` 和 `ZVLOOK01` 协议的上游 |

**一致点**：大家都使用同一套 `zvc_fl4` 成像钩子、`FD_*` 控制协议、`ZVLOOK01` 滤镜包和 Sony widget 浮层。

**不同点**：

- 本项目只针对 **A7C FW2.02**，不声称兼容 2.00 或 2.03。
- 采用手动分级注入，功能留在 RAM，不开机自启。
- 保留两套可选滤镜数据，并把跨固件移植方法作为研究文档公开。
- 不把其他项目的持久化启动壳、SD 插件框架或闭源二进制打包进来。

更详细的上游对比和固件研究见 [`docs/UPSTREAMS.md`](docs/UPSTREAMS.md) 与 [`docs/research/`](docs/research/)。其中 [`CROSS-FIRMWARE-PORTING.md`](docs/research/CROSS-FIRMWARE-PORTING.md) 完整说明了跨固件版本兼容如何做，包括文件提取、字节比较、hook 签名扫描、payload 重定位和分级实机验证。

## 先知道风险

这个工具会临时修改相机内存中的成像代码。它已经在本机 FW 2.02 上完成过分级实机验证，但仍然属于社区逆向项目：

- **只适用于 ILCE-7C 一代 FW 2.02**。其他固件不要尝试。
- 操作前请先完整备份相机；备份不是可选步骤。
- 如果画面异常、相机无响应或任何一步输出不确定：**立即停止，拔电池约 30 秒**，不要盲目重试。
- 普通关机是待机，不是重置。**只有拔电池才能可靠清除注入状态。**
- 功能本身在 RAM 中；少量日志和强度设置会留在 `/tmp`、`/setting/zvc`。
- 本次实机验收覆盖取景和 JPEG。RAW、视频不作为效果承诺。

## 使用前准备

- Windows PC
- Python 3.10 或更高版本
- Git
- Sony 相机 USB 数据线
- 相机固件确认为 **2.02**
- 已做完整备份，电池电量充足

## 第一次使用

### 1. 安装电脑端环境

在仓库目录打开 PowerShell：

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
.\.venv\Scripts\Activate.ps1
```

### 2. 重置相机并连接

1. 关机，拔电池约 30 秒，装回
2. 开机，用 USB 连接电脑
3. 不要先运行其他相机工具

### 3. 按顺序执行

```powershell
python .\a7c_look.py preflight
python .\a7c_look.py ko
python .\a7c_look.py load
python .\a7c_look.py ui
```

必须按顺序执行。`preflight` 只读检查；`ko` 只验证内核模块；`load` 只装载滤镜；`ui` 最后才挂浮层。任何一步失败都停止。

### 4. 打开浮层

拔掉 USB，**半按快门一次 → 轻触屏幕一次 → 按住 MENU 约 2 秒**。半按用于激活触摸面板，轻触用于触发浮层挂载，最后再用 MENU 打开界面。

### 5. 恢复原厂状态

关机，拔电池约 30 秒，再开机。注入的模块、补丁、浮层和滤镜目录都会消失。

## 常见问题

**浮层没出来？**  
先确认前面四步全部成功；然后拔 USB，按 **半按快门 → 轻触屏幕 → 按住 MENU 约 2 秒** 的顺序操作。不要重复写 hook。

**换另一套滤镜？**  
设置 `V3_PKG_PATH` 指向对应 `.bin`，重新从拔电池开始执行四步。换包不能在同一轮注入中完成。

**可以升级固件吗？**  
不建议。本项目只验证 FW 2.02，升级后不要继续使用。

**可以商用吗？**  
不可以。详见 [`LICENSE`](LICENSE)。

## AI 参考提示词

可把下面这段直接交给 AI 助手：

> 你是我的本地安装助手。请先阅读当前仓库的 README、data/options/README.md 和 AI_PROMPT.md，再帮我操作 Sony ILCE-7C 一代 FW 2.02 的滤镜注入。必须遵守：先确认固件并提醒备份；严格按 preflight → ko → load → ui 分步执行，不跳步；任何输出不确定或失败就停止，并让我拔电池约 30 秒后再判断；普通关机不是重置；不要使用 rmmod；不要改相机系统分区；不要添加开机自启；只使用仓库内或我明确提供的文件。完成后告诉我按“半按快门 → 轻触屏幕 → 按住 MENU 约 2 秒”打开浮层，以及如何用拔电池恢复原厂状态。

完整版提示词见 [`docs/AI_PROMPT.md`](docs/AI_PROMPT.md)。

## 致谢与许可

本项目建立在多个社区项目的工作之上，包括 `a7c-look-picker`、`a7c-203-look-kit`、`ZV-E10-Custom-LUT`、`A6400-Extra-Menu`、`zv-e10-toolkit` 和 `Sony-PMCA-RE`。完整来源、Required Notice 和许可边界见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。
