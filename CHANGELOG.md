# 更新记录

## 0.1.1 — 2026-11-28

**修复**

- `downloader.py`：剩余时间算错单位，向导状态栏显示「剩余 9773 万分钟」。改为 `bytes / (MB/s × 1024²) / 60`。
- `manifest.py`：只放了 `SUPIR-v0Q.ckpt`、还没转 fp16 时会被误判为「已就绪」，导致一跑就报文件不存在。
  现在新增 `convert` 状态，界面提示「需要转换」，点下载只做转换不重下。

**新增**

- `docs/architecture.md`：架构、11 步推理流程、模型构成与参数量、采样参数、进度条实现、12 GB 取舍。
- `docs/compare.md`：与 ComfyUI-SUPIR / 官方 Gradio / suppixel.ai / WebUI 扩展的对比与不足清单。

## 0.1.0 — 2026-11-27

**首发**

- PySide6 桌面客户端：拖拽、批量、倍数 1~4、三档预设、画面描述、实时进度条、取消、打开输出目录。
- 首次启动下载向导：4 个权重（22.48 GB）分段并发下载、断点续传、个别区间卡住自动改用 `curl.exe` 兜底。
- 下载后自动把 `SUPIR-v0Q.ckpt`（fp32 4.96 GB）转成 fp16 safetensors（2.48 GB）并删中间文件。
- 模型自检：按字节数校验 4 项权重，缺一项都不让开始。
- 12 GB 显存适配：fp16 建模 + 分块 VAE（512/64）+ 2560 长边上限自动降倍率 + bf16 VAE。
- 进度协议 `@@PROG / @@DONE / @@ERR`，GUI 与 worker 分进程。
- 上游 SUPIR 三个补丁记录在 `docs/patches.md`（xformers 检测、SDPA 回退、open_clip safetensors）。
- MIT 代码许可 + NOTICE + 第三方许可原文；仓库不含任何权重。
