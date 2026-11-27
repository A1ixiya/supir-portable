# -*- coding: utf-8 -*-
"""把 SUPIR-v0Q.ckpt（fp32 torch checkpoint）转成 fp16 safetensors。

只在本地跑：SUPIR 权重是专有资产，转换后的文件同样不得再分发。
"""
import gc
import os
import sys

import torch
from safetensors.torch import save_file


def convert(src, dst, progress=None):
    obj = torch.load(src, map_location='cpu', weights_only=False)
    if isinstance(obj, dict) and 'state_dict' in obj:
        obj = obj['state_dict']
    total = len(obj)
    for i, k in enumerate(list(obj.keys())):
        v = obj[k]
        if torch.is_floating_point(v) and v.dtype != torch.float16:
            obj[k] = v.half().contiguous()
            del v
        if progress and i % max(total // 40, 1) == 0:
            progress(i / max(total, 1))
    gc.collect()
    save_file(obj, dst)
    del obj
    gc.collect()
    if progress:
        progress(1.0)
    return dst


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print('usage: convert_ckpt.py <src.ckpt> <dst.safetensors>')
        sys.exit(1)
    print(convert(sys.argv[1], sys.argv[2], progress=lambda r: print('%.0f%%' % (r * 100), flush=True)))
