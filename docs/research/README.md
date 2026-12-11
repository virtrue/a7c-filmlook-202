# 研究资料

这里保存与 A7C FW2.02 兼容性和跨版本移植相关的证据与评估。内容偏技术，面向维护者和逆向研究者；普通使用请先看根目录 README。

- [`CROSS-FIRMWARE-PORTING.md`](CROSS-FIRMWARE-PORTING.md)：跨固件移植的完整可复现流程，含提取、比较、签名扫描、payload 重定位和分级验证
- [`FW202-PORT-NOTES.md`](FW202-PORT-NOTES.md)：FW2.02 为什么需要独立移植，以及可复用的方法
- [`FIRMWARE-DIFF-AUDIT.md`](FIRMWARE-DIFF-AUDIT.md)：FW2.02 与 FW2.03 关键固件文件的字节级比较
- [`FW202-LIVE-VALIDATION.md`](FW202-LIVE-VALIDATION.md)：分级实机验证、数据指纹和复位证据
- [`V2-KERNEL-PORT-EVALUATION.md`](V2-KERNEL-PORT-EVALUATION.md)：动态色度 v2 内核移植到 A7C 的可行性评估

## 结论摘要

- FW2.02 的 `AV-CAM.BIN` 与 FW2.03 相同，内核侧补丁可复用。
- FW2.02 的用户态 `libObj` 布局不同，浮层 payload 需要独立移植。
- 2.02 的移植不是理论推断，已在实机完成 `ko → load → ui` 分级验证。
- v2 静态内核具备移植可行性；24 项动态色度依赖更深，暂不建议优先投入。
