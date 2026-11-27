#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SUPIR 后台 worker：给 GUI 用，stdout 输出 @@PROG / @@DONE / @@ERR 协议行。"""
import argparse
import json
import os
import sys
import threading
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUPIR_DIR = os.path.join(ROOT, 'SUPIR')
sys.path.insert(0, SUPIR_DIR)
os.environ.setdefault('TQDM_DISABLE', '1')   # 别把进度条刷进日志
# GUI 端按 UTF-8 解析，强制一下，避免中文变乱码
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import torch  # noqa: E402
from PIL import Image  # noqa: E402


def emit(tag, **kw):
    try:
        sys.stdout.write('@@' + tag + ' ' + json.dumps(kw, ensure_ascii=False) + '\n')
        sys.stdout.flush()
    except Exception:
        pass


class Reporter(threading.Thread):
    """后台线程：按 state 里的进度值定期上报，保证采样阶段进度条也能动。"""

    def __init__(self):
        super().__init__(daemon=True)
        self.state = {'p': 0.02, 'msg': '准备中…', 'stop': False}
        self.last = -1

    def run(self):
        while not self.state['stop']:
            p = round(float(self.state['p']), 4)
            if p != self.last:
                emit('PROG', p=p, msg=self.state['msg'])
                self.last = p
            time.sleep(0.25)

    def set(self, p, msg=None):
        self.state['p'] = max(0.0, min(1.0, p))
        if msg:
            self.state['msg'] = msg

    def stop(self):
        self.state['stop'] = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input', required=True)
    ap.add_argument('--output', required=True)
    ap.add_argument('--scale', type=int, default=2)
    ap.add_argument('--preset', default='quality')
    ap.add_argument('--caption', default='')
    ap.add_argument('--steps', type=int, default=50)
    ap.add_argument('--seed', type=int, default=1234)
    ap.add_argument('--min_size', type=int, default=1024)
    ap.add_argument('--color_fix', default='Wavelet')
    args = ap.parse_args()

    rep = Reporter()
    rep.start()
    try:
        os.chdir(SUPIR_DIR)
        from upscale import (PRESETS, A_PROMPT, N_PROMPT, collect_inputs,  # noqa: E402
                             read_caption, to_rgb, patch_condition_device)
        from SUPIR.util import create_SUPIR_model, PIL2Tensor, Tensor2PIL, convert_dtype  # noqa: E402

        imgs = collect_inputs(args.input)
        if not imgs:
            emit('ERR', msg='没找到图片文件')
            return 1

        p = dict(PRESETS[args.preset])
        p['edm_steps'] = args.steps
        os.makedirs(args.output, exist_ok=True)

        rep.set(0.05, '正在加载模型（约 1~2 分钟，只加载一次）…')
        t0 = time.time()
        torch.set_default_dtype(torch.float16)
        model = create_SUPIR_model(os.path.join('options', 'SUPIR_v0.yaml'), SUPIR_sign='Q')
        model = model.half()
        model.init_tile_vae(encoder_tile_size=512, decoder_tile_size=64)
        model.ae_dtype = convert_dtype('bf16')
        model.model.dtype = convert_dtype('fp16')
        patch_condition_device()
        for _, child in model.named_children():
            child.to('cuda:0')
        torch.cuda.empty_cache()
        vram = torch.cuda.memory_allocated() / 1024 ** 3
        rep.set(0.30, f'模型就绪（{time.time()-t0:.0f}s / 显存 {vram:.1f} GB）')

        # 采样进度：直接给采样器的 denoise 打点（每步调用一次，最可靠）
        shared = {'n': 0, 'total': max(args.steps, 1)}
        import sgm.modules.diffusionmodules.sampling as samp_mod  # noqa: E402

        cls = samp_mod.RestoreEDMSampler
        orig_denoise = cls.denoise

        def counting_denoise(self, *a, **kw):
            shared['n'] += 1
            return orig_denoise(self, *a, **kw)

        cls.denoise = counting_denoise

        n = len(imgs)
        done_files = []
        for i, path in enumerate(imgs):
            base = os.path.splitext(os.path.basename(path))[0]
            block = 0.70 / n                     # 每张图占总进度的份额
            floor = 0.30 + i * block

            pil = to_rgb(Image.open(path))
            w, h = pil.size
            scale = args.scale
            while scale > 1 and max(w, h) * scale > 2560:
                scale -= 1
            caption = read_caption(path, args.caption)

            rep.set(floor, f'[{i+1}/{n}] {base}  {w}x{h} → {scale}x  预处理…')
            LQ, h0, w0 = PIL2Tensor(pil, upsacle=scale, min_size=args.min_size)
            LQ = LQ.unsqueeze(0).to('cuda:0')[:, :3, :, :]

            # 采样阶段占这一块的 12% ~ 92%
            shared['n'] = 0
            base_p = floor + block * 0.12
            span_p = block * 0.80

            def poll_sampling(i=i, n=n, base=base_p, span=span_p, base_name=base):
                while shared['n'] < shared['total']:
                    frac = min(shared['n'] / shared['total'], 1.0)
                    rep.set(base + span * frac,
                            f'[{i+1}/{n}] {base_name}  采样 {min(shared["n"], args.steps)}/{args.steps} 步')
                    time.sleep(0.2)

            th = threading.Thread(target=poll_sampling, daemon=True)
            th.start()
            with torch.no_grad():
                samples = model.batchify_sample(
                    LQ, [caption], num_steps=p['edm_steps'], restoration_scale=-1,
                    s_churn=5, s_noise=p['s_noise'], cfg_scale=p['s_cfg'],
                    control_scale=p['s_stage2'], seed=args.seed, num_samples=1,
                    p_p=A_PROMPT, n_p=N_PROMPT, color_fix_type=args.color_fix,
                    use_linear_CFG=True, use_linear_control_scale=False,
                    cfg_scale_start=p['spt_linear_CFG'], control_scale_start=0.0)
            shared['n'] = shared['total']

            rep.set(floor + block * 0.94, f'[{i+1}/{n}] {base}  写出 PNG…')
            dst = os.path.join(args.output, f'{base}_supir_x{scale}.png')
            Tensor2PIL(samples[0], h0, w0).save(dst)
            done_files.append(dst)
            del LQ, samples
            torch.cuda.empty_cache()
            rep.set(floor + block, f'[{i+1}/{n}] 完成 → {os.path.basename(dst)}')

        rep.set(1.0, '全部完成')
        time.sleep(0.3)
        emit('DONE', files=done_files, output=args.output,
             seconds=round(time.time() - t0, 1))
        return 0
    except torch.cuda.OutOfMemoryError:
        emit('ERR', msg='显存不够：把倍数调小（4x→2x），或关掉其它占显存的程序')
        return 1
    except Exception as e:
        emit('ERR', msg=f'{type(e).__name__}: {e}', trace=traceback.format_exc()[-1200:])
        return 1
    finally:
        rep.stop()


if __name__ == '__main__':
    sys.exit(main())
