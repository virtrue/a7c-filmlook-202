# 滤镜数据选项

本仓库支持两套滤镜数据。部署工具默认使用 A；B 由用户自行提供。

## A. 原版 18 档（随仓库分发）

文件：`upstream-original-18.bin`

- 来源：`harrisonzhenghanyu-web/a7c-look-picker`
- 特点：忠实保留上游拟合结果，风格相对克制
- 许可：PolyForm Noncommercial 1.0.0；完整声明见仓库 `LICENSE`、`NOTICE` 和 `THIRD_PARTY_NOTICES.md`
- SHA-256：`151f7143fbdfa461c1d44d4b365f7a66b76c9670f519521359969fd054129150`

## B. 作者重调 18 档（本地自备，不在仓库分发）

期望文件名：`w17-retuned-18.bin`

- 来源：[`waisiwei17/sony-a7c-open-plugin`](https://github.com/waisiwei17/sony-a7c-open-plugin)
- 特点：针对 A7C 实拍重调，饱和度、对比度和 3D 网格更强烈
- 本仓库**不附带该文件，也不提供提取或重打包工具**
- 原因：上游 `NOTICE` 明确禁止未经书面许可再分发其预编译二进制。请从上游项目获取官方说明；如需使用重调版，请自行在符合上游条款的前提下准备文件。
- 已验证的本地重调包 SHA-256：`c338035acffabb090085b0926d05f592b66653fbd320239e99f6f74874c64a4f`

将文件放到本目录后，设置环境变量：

```powershell
$env:V3_PKG_PATH = "$PWD\data\options\w17-retuned-18.bin"
```

不设置该变量时，工具使用 A。
