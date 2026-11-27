# -*- coding: utf-8 -*-
"""模型清单：仓库里不含权重，首次运行由 downloader.py 拉取。"""
import os

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
WEIGHTS_DIR = os.path.join(ROOT, 'SUPIR', 'weights')

GB = 1024 ** 3

# key, 说明, HF repo, 文件名, 本地相对路径, 精确字节数
ITEMS = [
    dict(key='sdxl',  label='SDXL 底座',        repo='stabilityai/stable-diffusion-xl-base-1.0',
         file='sd_xl_base_1.0_0.9vae.safetensors', dest='sd_xl_base_1.0_0.9vae.safetensors',
         size=6938078334),
    dict(key='clip1', label='CLIP-L 文本编码器', repo='openai/clip-vit-large-patch14',
         file='model.safetensors', dest='clip1/model.safetensors', size=1710540580),
    dict(key='bigg',  label='CLIP-G 文本编码器', repo='laion/CLIP-ViT-bigG-14-laion2B-39B-b160k',
         file='open_clip_model.safetensors', dest='bigG/open_clip_model.safetensors',
         size=10158382892),
    dict(key='supir', label='SUPIR v0Q 模型',   repo='camenduru/SUPIR',
         file='SUPIR-v0Q.ckpt', dest='SUPIR-v0Q.ckpt', size=5329810432,
         converted='SUPIR-v0Q_fp16.safetensors'),
]

CLIP1_SMALL = ['config.json', 'preprocessor_config.json', 'tokenizer.json',
               'tokenizer_config.json', 'vocab.json', 'merges.txt', 'special_tokens_map.json']

MIRRORS = {
    'hf': 'https://hf-mirror.com',
    'official': 'https://huggingface.co',
}


def dest_path(item):
    return os.path.join(WEIGHTS_DIR, item['dest'].replace('/', os.sep))


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def status():
    """返回 [(item, state)]，state ∈ ready / missing / partial / converted"""
    out = []
    for it in ITEMS:
        p = dest_path(it)
        conv = it.get('converted')
        if conv and size_of(os.path.join(WEIGHTS_DIR, conv)) > 1024 ** 3:
            out.append((it, 'ready'))
            continue
        s = size_of(p)
        if s == it['size']:
            # 原始 ckpt 到位但还没转 fp16 —— 需要转换，不能算 ready
            out.append((it, 'convert' if it.get('converted') else 'ready'))
        elif s <= 0:
            out.append((it, 'missing'))
        else:
            out.append((it, 'partial'))
    return out


def is_ready():
    return all(st == 'ready' for _, st in status())


def total_download_bytes():
    have = 0
    need = 0
    for it, st in status():
        if st == 'ready':
            continue
        need += it['size']
        s = size_of(dest_path(it))
        if s > 0:
            have += s
    return need, have
