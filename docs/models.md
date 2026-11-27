# 模型权重的获取、放置与校验

本仓库**不包含**任何模型权重。运行需要下面 4 个文件（合计约 **20.0 GB**）。
三种获取方式任选其一，**推荐用方式一（客户端向导）**。

---

## 一、需要的文件

| # | 文件 | 来源仓库（HuggingFace） | 字节数 | 落地路径（相对项目根） | SHA-256 |
|---|---|---|---|---|---|
| 1 | `sd_xl_base_1.0_0.9vae.safetensors` | `stabilityai/stable-diffusion-xl-base-1.0` | 6,938,078,334 | `SUPIR/weights/sd_xl_base_1.0_0.9vae.safetensors` | `e6bb9ea85bbf7bf6478a7c6d18b71246f22e95d41bcdd80ed40aa212c33cfeff` |
| 2 | `SUPIR-v0Q.ckpt` | `camenduru/SUPIR`（或上游官方网盘） | 5,329,810,432 | `SUPIR/weights/SUPIR-v0Q.ckpt` | 未记录（下载后会被转 fp16，用第 3 行校验） |
| 3 | `SUPIR-v0Q_fp16.safetensors` | **由 2 自动转换生成** | 2,664,858,360 | `SUPIR/weights/SUPIR-v0Q_fp16.safetensors` | `fba0cbe8355f555fb1802bcb4d1fd56c683386e81508cf90bfcc7e3857ba7faf` |
| 4 | `open_clip_model.safetensors` | `laion/CLIP-ViT-bigG-14-laion2B-39B-b160k` | 10,158,382,892 | `SUPIR/weights/bigG/open_clip_model.safetensors` | `db71bd27925917762c506c1b8a08e191d236e5586b5cd99f77d11aced578ec34` |
| 5 | `model.safetensors`（CLIP-L） | `openai/clip-vit-large-patch14` | 1,710,540,580 | `SUPIR/weights/clip1/model.safetensors` | `a2bf730a0c7debf160f7a6b50b3aaf3703e7e88ac73de7a314903141db026dcb` |

还要 CLIP-L 的 7 个配置/分词文件（几十 MB），全部放进 `SUPIR/weights/clip1/`：

```
config.json  preprocessor_config.json  tokenizer.json
tokenizer_config.json  vocab.json  merges.txt  special_tokens_map.json
```

---

## 二、方式一：客户端向导（推荐）

1. 启动 `图片超分.exe`（或 `python app/gui.py`）
2. 自动弹出「准备模型 · 首次使用」，列表会显示每项状态（未下载 / 已就绪 / 未下完）
3. 下载源选 **国内加速 hf-mirror（推荐）**
4. 点 **开始下载**，等进度条走完
   - 20.9 GB，视网速 40 分钟 ~ 2 小时
   - 支持断点续传：随时关掉，下次点「继续下载」接着来
   - 个别字节区间卡住时，程序会自动改用系统 `curl.exe` 重试
5. `SUPIR-v0Q.ckpt` 下完后自动转 fp16、删掉 ckpt（省 5 GB）
6. 提示「模型已就绪」即可

命令行等价操作：

```bash
python app/downloader.py --mirror hf          # 国内镜像
python app/downloader.py --mirror official    # 官方（可能连不上）
python app/downloader.py --only clip1         # 只补某一个
python app/downloader.py --keep-ckpt          # 转换后保留原始 ckpt
```

---

## 三、方式二：浏览器手动下载

把 `hf-mirror.com` 当成 `huggingface.co` 用即可（国内可用），链接形如：

```
https://hf-mirror.com/<repo>/resolve/main/<file>
```

直接点下面这些就能下（建议用支持断点续传的下载器，如 IDM / Motrix / aria2）：

| 文件 | 链接 |
|---|---|
| SDXL 底座 | `https://hf-mirror.com/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0_0.9vae.safetensors` |
| SUPIR v0Q | `https://hf-mirror.com/camenduru/SUPIR/resolve/main/SUPIR-v0Q.ckpt` |
| CLIP-G | `https://hf-mirror.com/laion/CLIP-ViT-bigG-14-laion2B-39B-b160k/resolve/main/open_clip_model.safetensors` |
| CLIP-L 权重 | `https://hf-mirror.com/openai/clip-vit-large-patch14/resolve/main/model.safetensors` |
| CLIP-L 配置 | `https://hf-mirror.com/openai/clip-vit-large-patch14/resolve/main/config.json`（其余 6 个同理替换文件名） |

> `camenduru/SUPIR` 是社区镜像。上游官方权重在 [SUPIR README](https://github.com/Fanghua-Yu/SUPIR#3-download-checkpoints) 里的 Google Drive / 百度网盘链接，二者等价。

下完按第一节的表格放到对应路径。**没有转 fp16 的那一步会失败** —— 见第四节。

---

## 四、手动转换（只放了 .ckpt 时）

客户端检测到「只有 ckpt、没有 fp16」时，会显示「需要转换」，点「模型状态 → 开始下载」即可（只会做转换，不会重下）。
也可以命令行：

```bash
python app/convert_ckpt.py SUPIR/weights/SUPIR-v0Q.ckpt SUPIR/weights/SUPIR-v0Q_fp16.safetensors
```

转换后 `SUPIR/weights/SUPIR-v0Q_fp16.safetensors` 应该是 **2,664,858,360 字节**。

> 为什么要转：官方 ckpt 是 fp32（4.96 GB），15~16 GB 内存的机器加载时会爆；
> 转成 fp16 后 2.48 GB，加载峰值降到 ~8 GB。

---

## 五、校验

Windows 自带：

```cmd
certutil -hashfile "SUPIR\weights\sd_xl_base_1.0_0.9vae.safetensors" SHA256
```

PowerShell：

```powershell
Get-FileHash "SUPIR\weights\bigG\open_clip_model.safetensors" -Algorithm SHA256
```

对比第一节表格里的 SHA-256。**字节数对不上就是没下完**，别急着跑，先续传。

---

## 六、常见失败原因

| 现象 | 原因 | 处理 |
|---|---|---|
| 「模型缺失」，但文件明明在 | 放错层级（少一层 `weights\` 或多一层文件夹） | 严格对照第一节「落地路径」 |
| 「未下完」 | 字节数不符（下载中断） | 重新下载或续传 |
| 能进主界面，一跑就报 `No such file` | 放了 `SUPIR-v0Q.ckpt` 但没生成 `_fp16.safetensors` | 做第四节的转换 |
| 报 `CUDA out of memory` | 输入太大 / 倍数太高 | 降到 2×，或加 `--encoder_tile_size 384` |
| 界面文字乱码 | 系统区域设置非中文 | 不影响功能，或用命令行版 |

---

## 七、下载太慢怎么办

按效果从大到小排：

| 手段 | 效果（本机实测） | 怎么做 |
|---|---|---|
| **提高并发** | 6 线程 ~3 MB/s → **12 线程 ~17 MB/s**（5 倍） | 向导里选「极速 24 线程」，或命令行 --workers 24 |
| 换时段 | 晚间 hf-mirror 拥堵，白天快一截 | 隔几小时再点，**支持续传，不重下** |
| 用代理直连官方 | 有梯子时 cdn-lfs.huggingface.co 往往更快 | 设 HTTPS_PROXY=... 后 --mirror official |
| 让别人拷给你 | 最快的"下载"是不下载 | 有完整包的人 U 盘/局域网 SMB 拷过来，跳过下载 |
| 网盘中转 | 会员 10~20 MB/s，且能断点 | 上传完整包到网盘，对方下载后摆进 SUPIR/weights/ |

并发不是越高越好：实测 28 线程约 20 MB/s，但容易触发限流；**12~24 是甜点区**，被限流就降到 6。

> 进度条上的「剩余 X 分钟」是按**当前平均值**算的。刚启动的 1~2 分钟要建 20 多条连接 + 扫描分片，
> 平均速度会偏低，属于正常现象，等一会儿就会收敛到真实速度。