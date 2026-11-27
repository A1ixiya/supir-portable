# SUPIR 便携客户端 · Windows 一键 AI 超分

> 本地图片清晰工具，使用 **rtx超分**，支持 **1~4 倍超分**，让图片更加清晰。

**这个项目是干什么的**

把模糊、低分辨率、被压缩坏的图片**放大 2~4 倍并重建细节**——老照片修复、AI 生成图放大、截图/表情包抢救、素材出图。

- **双击即用**：原生 Windows 窗口（PySide6），不依赖 ComfyUI / WebUI / 浏览器，不需要装 Python / CUDA
- **拖图 + 一键超分 + 实时进度条**：进度按采样步数推进，不是假动画
- **12 GB 显存可跑**：fp16 + 分块 VAE + 自动降倍率，5070 / 4070 这类卡不 OOM
- **不吃环境**：内置 Python + torch cu128 运行时（Release 包），不污染系统

**不含模型权重**：权重共 20.9 GB，且 SUPIR 权重为 SupPixel 专有资产，故本仓库只提供客户端；
首次启动会弹出下载向导自动拉取（分段并发 + 断点续传 + 自动转 fp16）。

![界面](docs/screenshot.png)

**它和别的 SUPIR 方案有什么不同**（完整对比见 [docs/compare.md](docs/compare.md)）

| | 本项目 | ComfyUI-SUPIR | 官方 Gradio | suppixel.ai |
|---|---|---|---|---|
| 双击即用 | ✅ | ❌ 先装 ComfyUI | ❌ 要配 Python | ✅ |
| 数据不上传 | ✅ | ✅ | ✅ | ❌ 要上传 |
| 中文界面 / 拖拽 / 真进度条 | ✅ | 部分 | ❌ | ❌ |
| 免费 | ✅ | ✅ | ✅ | 💰 付费 |

**文档**

| 文档 | 内容 |
|---|---|
| [docs/architecture.md](docs/architecture.md) | 架构、11 步推理流程、模型构成与参数量、采样参数、进度条实现 |
| [docs/models.md](docs/models.md) | 权重从哪来、放到哪、怎么校验、怎么转 fp16 |
| [docs/patches.md](docs/patches.md) | 上游 SUPIR 需要打的三个补丁 |
| [docs/compare.md](docs/compare.md) | 与其它方案的对比、已知不足 |
| [CHANGELOG.md](CHANGELOG.md) | 更新记录 |

**状态**：核心链路（客户端 + 推理 + 出图）已在 RTX 5070 12 GB 上实测通过；
首次全量下载 22.48 GB 的端到端流程正在做完整验证，遇到问题请开 Issue。

---

> ### ⚠️ 本仓库不含任何模型权重
> 权重有 20 GB，且 SUPIR 权重是 SupPixel Pty Ltd 的**专有资产**（不能随仓库分发）。
> 首次启动客户端会弹出**下载向导**自动拉取；也可以手动下载后放进 `SUPIR/weights/`。
> 详见 **[docs/models.md](docs/models.md)**。

---

## 一、第一次使用（只需做一次）

**前提**

| 项 | 要求 |
|---|---|
| 系统 | Windows 10 / 11 64 位 |
| 显卡 | **NVIDIA**，显存 ≥ 8 GB（12 GB 最舒服）；A 卡 / 核显不支持 |
| 环境 | 装好显卡驱动即可，**不用装 Python / CUDA** |
| 磁盘 | 预留 35 GB |

**步骤**

1. 到 [Releases](../../releases) 下载 `图片超分-B.zip`（约 3.5 GB，含运行时、**不含权重**）
2. 解压到一个**有写权限**的目录（别放 `C:\Program Files\`，否则下载写不进去）
3. 双击 `图片超分.exe`
4. 自动弹出「准备模型 · 首次使用」：4 个待下载项，下载源保持「国内加速 hf-mirror」
5. 点 **开始下载** → 等 20.9 GB 下完
   - 视网速 40 分钟 ~ 2 小时，**支持断点续传**
   - `SUPIR-v0Q.ckpt` 下完自动转 fp16、删中间文件（省 5 GB）
6. 提示「模型已就绪」→ 右上角显示「模型状态：已就绪」→ 可以用了

> 下载是**全自动**的：文件直接落进本目录的 `SUPIR\weights\`，不用手动新建目录或拷文件。

---

## 二、日常使用

1. 双击 `图片超分.exe`（已就绪时不再弹下载窗口）
2. 把图片（或整个文件夹）拖进窗口；也可点「选择图片 / 文件夹」
3. 选倍数：`2x` 最稳，`4x` 更清晰但更慢（图宽 > 700px 建议 2x）
4. 选预设：`质量优先` / `折中` / `保守（贴原图）`
5. **画面描述**（可选但很关键）：写一句英文，模型顺着它补细节
   - 人像：`an old man portrait, detailed skin pores, soft window light`
   - 街景：`european street at dusk, wet cobblestone, detailed brick wall`
   - 不要写指令（如 "make it sharp"），那是参数管的
6. 点「开始超分」，进度条按采样步数实时推进
7. 完成后点「打开输出目录」，结果在图片同级的 `supir_out\`，命名 `原名_supir_x倍数.png`

---

## 三、目录结构（手动放权重时才需要看）

```
图片超分.exe                 ← 双击这个（Release 包内）
app\
    gui.py  worker.py  launcher.cs
    manifest.py  downloader.py  convert_ckpt.py
runtime\                     ← Release 包内：Python + torch + Qt（约 7.6 GB）
SUPIR\                       ← 上游源码（+ 本项目补丁）
    options\SUPIR_v0.yaml
    weights\                 ← 权重放这里
        sd_xl_base_1.0_0.9vae.safetensors      6.46 GB
        SUPIR-v0Q_fp16.safetensors             2.48 GB
        bigG\open_clip_model.safetensors       9.46 GB
        clip1\model.safetensors                1.59 GB
        clip1\config.json  tokenizer.json  tokenizer_config.json
        clip1\vocab.json  merges.txt  preprocessor_config.json  special_tokens_map.json
```

放错的典型症状：双击没反应 / 提示「缺少运行时」/ 右上角一直「模型缺失」。

---

## 四、从源码运行（开发用）

```powershell
git clone https://github.com/A1ixiya/supir-portable.git
cd supir-portable

# 1) 拉上游 SUPIR 源码（本仓库只放客户端）
git clone https://github.com/Fanghua-Yu/SUPIR.git SUPIR

# 2) 给上游打补丁（否则无 xformers 的机器会崩）→ 见 docs/patches.md

# 3) 环境：Python 3.11 + torch cu128（Blackwell 显卡必须 cu128）
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt

# 4) 模型：启动 GUI 会走下载向导；也可命令行
python app/downloader.py --mirror hf

# 5) 启动
python app/gui.py
```

---

## 五、实测（RTX 5070 12GB）

| 场景 | 耗时 |
|---|---|
| 首次加载模型 | 78 s（每次启动都要，一次） |
| 2× / 50 步 / 350×233 | +13 s |
| 4× / 50 步 → 1400×932 | +73 s |
| 显存峰值 | 9.5 GB（分块 VAE 瞬时 10.8 GB） |

---

## 六、命令行

```bat
:: Release 包内
超分.cmd  图片或文件夹  [倍数]  [预设]  ["英文描述"]
超分.cmd D:\照片\a.jpg 4 quality "an old man portrait, detailed skin pores"

:: 源码方式
python SUPIR/upscale.py -i in.jpg -s 4 -p quality -c "a street at dusk"
```

把图拖到 `一键超分（拖图到这里）.cmd` 上也可以（固定 2×，质量优先）。

---

## 七、常见问题

| 现象 | 处理 |
|---|---|
| 双击没反应 | 检查 `runtime\`、`SUPIR\` 是否与 exe 同级；是否被杀软隔离 |
| 一直提示「模型缺失」 | 对照第三节逐项核对；点「模型状态」看具体哪项 |
| 提示「需要转换」 | 只放了 `SUPIR-v0Q.ckpt`，点「模型状态 → 开始下载」只做转换 |
| 下载报错写不进文件 | 客户端放在无写权限目录（如 Program Files），换个位置 |
| 下载卡住 | 关掉向导再开（续传）；或手动下（见 docs/models.md） |
| `CUDA out of memory` | 倍数降到 2×；关别的高显存程序；或 `--encoder_tile_size 384` |
| 结果偏灰 / 偏绿 | 命令行加 `--color_fix AdaIn` |
| 图里文字被改烂 | 扩散模型固有问题，文字类图请用 Real-ESRGAN |
| 人脸不够清晰 | 出图后接 GFPGAN / CodeFormer（未内置） |

---

## 八、许可与免责

| 组件 | 来源 | 许可 |
|---|---|---|
| 本项目代码（app/、脚本、文档） | 本仓库 | MIT（见 [LICENSE](LICENSE)） |
| SUPIR 源码 | [Fanghua-Yu/SUPIR](https://github.com/Fanghua-Yu/SUPIR) | 源码开源，**权重为 SupPixel Pty Ltd 专有** |
| SUPIR-v0Q 权重 | 同上 | 专有；`LICENSE` 2(b) 保留权重分发权，README 另声明仅限非商业 |
| SDXL base 1.0 | Stability AI | CreativeML OpenRAIL++-M（有使用限制） |
| CLIP ViT-L/14 | OpenAI | MIT |
| OpenCLIP ViT-bigG/14 | LAION | MIT |

- 本仓库**不分发权重**，权重由用户自行下载，遵守各自许可。
- 本项目**与 SupPixel / SUPIR 官方无关联**，未获其授权或背书。
- SUPIR 权重**仅限非商业使用**；商用需自行联系 `jinjin.gu@suppixel.ai`。
- 使用本项目产生的任何后果由使用者自行承担。

---

## 九、致谢

- [Fanghua-Yu/SUPIR](https://github.com/Fanghua-Yu/SUPIR) — 模型与算法
- [kijai/ComfyUI-SUPIR](https://github.com/kijai/ComfyUI-SUPIR) — 低显存实践参考
- Stability AI（SDXL）、OpenAI / LAION（CLIP）
