# SUPIR 源码需要打的两个补丁

本项目的 `worker.py` / `upscale.py` 直接跑官方 SUPIR 源码，但官方代码在两处会崩，
下面是我们实际修的位置（上游未合并，需自行打补丁）。

## 1. `SUPIR/utils/tilevae.py` — xformers 判断写错

原代码：

```python
from diffusers.utils.import_utils import is_xformers_available
...
if is_xformers_available:                      # ← 这里是函数对象，恒为真
    task_queue.append(('attn', lambda x, net=net: xformer_attn_forward(net, x)))
```

在没装 xformers 的机器上会走到 `xformers.ops...` 然后 `NameError`。改成真实检测：

```python
try:
    import xformers, xformers.ops  # noqa
    is_xformers_available = True
except Exception:
    is_xformers_available = False
```

## 2. 同一个文件 — SDPA 回退分支调用了不存在的属性

`attn_forward_new_pt2_0()` 用的是 diffusers 的 `Attention` 接口（`self.group_norm` / `self.to_q`），
而本仓库的 VAE 块是 `MemoryEfficientAttnBlock`（`self.norm` / `self.q/k/v/proj_out`），
会报 `AttributeError: 'MemoryEfficientAttnBlock' object has no attribute 'group_norm'`。

改成调用文件里自带的 vanilla 实现：

```python
elif hasattr(F, "scaled_dot_product_attention"):
    task_queue.append(('attn', lambda x, net=net: attn_forward(net, x)))
```

## 3. `open_clip/factory.py` — 不认 safetensors

open-clip-torch 2.24 的 `load_state_dict()` 只会 `torch.load`，遇到 `.safetensors` 直接抛
`UnpicklingError`（torch≥2.6 默认 `weights_only=True`）。给 `load_state_dict()` 加一个分支：

```python
def load_state_dict(checkpoint_path: str, map_location='cpu'):
    if str(checkpoint_path).endswith('.safetensors'):
        from safetensors.torch import load_file
        checkpoint = load_file(str(checkpoint_path), device=str(map_location))
    else:
        checkpoint = torch.load(checkpoint_path, map_location=map_location, weights_only=False)
```

## 4. 15GB 内存机器上要改的两处（可选）

- 建模型前 `torch.set_default_dtype(torch.float16)`：否则默认 fp32 要 ~16 GB 内存，直接爆。
- 把 `SUPIR-v0Q.ckpt`（fp32，4.96 GB）转成本地 fp16 safetensors（2.48 GB）再加载，
  避免 `torch.load` 一次性 5 GB 峰值。转换脚本只在本机跑，不要提交到仓库。
