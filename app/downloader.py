#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""模型下载器（给 GUI 调用，也可单独跑）。

输出协议（stdout，UTF-8）：
    @@PROG {"p":0.42,"msg":"下载 CLIP-G … 3.2/9.5 GB","speed":"5.4 MB/s"}
    @@DONE {"msg":"..."}
    @@ERR  {"msg":"..."}
"""
import argparse
import json
import os
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

import manifest  # noqa: E402

SEG = 32 * 1024 * 1024
LOCK = threading.Lock()
STATE = {'done': 0, 'total': 1, 'phase': '准备中', 'stop': False}
GB = 1024 ** 3


def emit(tag, **kw):
    try:
        sys.stdout.write('@@' + tag + ' ' + json.dumps(kw, ensure_ascii=False) + '\n')
        sys.stdout.flush()
    except Exception:
        pass


class Reporter(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.t0 = time.time()
        self.last = -1.0

    def run(self):
        while not STATE['stop']:
            frac = min(STATE['done'] / max(STATE['total'], 1), 1.0)
            p = round(frac, 4)
            if p != self.last:
                el = max(time.time() - self.t0, 0.1)
                sp = STATE['done'] / el / 1024 / 1024
                remain = (STATE['total'] - STATE['done']) / max(sp * 1024 * 1024, 1) / 60
                emit('PROG', p=p,
                     msg='%s  %.2f / %.2f GB' % (STATE['phase'], STATE['done'] / GB, STATE['total'] / GB),
                     speed='%.1f MB/s' % sp, eta='剩余 %.0f 分钟' % remain)
                self.last = p
            time.sleep(0.6)


def probe(mirror):
    url = mirror + '/openai/clip-vit-large-patch14/resolve/main/config.json'
    r = requests.get(url, headers={'Range': 'bytes=0-0'}, stream=True, timeout=45)
    r.close()
    if r.status_code >= 400:
        raise RuntimeError('HTTP %s' % r.status_code)
    return True


def head_size(url):
    r = requests.head(url, allow_redirects=True, timeout=60)
    if r.status_code < 400 and 'Content-Length' in r.headers:
        return int(r.headers['Content-Length'])
    r = requests.get(url, headers={'Range': 'bytes=0-0'}, timeout=60)
    cr = r.headers.get('Content-Range')
    if cr:
        return int(cr.split('/')[-1])
    raise RuntimeError('HTTP %s，取不到文件大小' % r.status_code)


def fetch_curl(url, a, b, path):
    '''requests 卡在某个字节区间时的兜底：换用系统 curl.exe（不同 TLS/HTTP 栈）。'''
    import subprocess
    need = b - a + 1
    tmp = path + '.curl'
    for t in range(4):
        try:
            subprocess.run(['curl.exe', '-sL', '--max-time', '300',
                            '-H', 'Accept-Encoding: identity',
                            '-r', '%d-%d' % (a, b), '-o', tmp, url], check=False)
        except Exception:
            time.sleep(2)
            continue
        if os.path.exists(tmp) and os.path.getsize(tmp) == need:
            os.replace(tmp, path)
            return True
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        time.sleep(2)
    return False


_TL = threading.local()


def _session():
    if not hasattr(_TL, 's'):
        s = requests.Session()
        s.headers.update({'Accept-Encoding': 'identity', 'Connection': 'keep-alive'})
        _TL.s = s
    return _TL.s


def fetch(url, a, b, path, tries=8, timeout=120):
    need = b - a + 1
    if os.path.exists(path) and os.path.getsize(path) == need:
        with LOCK:
            STATE['done'] += need
        return True
    for t in range(tries):
        tmp = path + '.tmp'
        got = 0
        try:
            with _session().get(url, headers={'Range': 'bytes=%d-%d' % (a, b)},
                                  stream=True, timeout=(20, timeout)) as r:
                if r.status_code not in (200, 206):
                    raise RuntimeError('HTTP %s' % r.status_code)
                with open(tmp, 'wb') as f:
                    for chunk in r.iter_content(1 << 20):
                        if chunk:
                            f.write(chunk)
                            got += len(chunk)
                if got != need:
                    raise RuntimeError('长度不符 %d/%d' % (got, need))
            os.replace(tmp, path)
            with LOCK:
                STATE['done'] += need
            return True
        except Exception:
            if t >= 4 and fetch_curl(url, a, b, path):
                with LOCK:
                    STATE['done'] += need
                return True
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
            time.sleep(1.5 + t * 1.5)
    return False


def download_item(it, mirror, workers=6):
    dest = manifest.dest_path(it)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    url = '%s/%s/resolve/main/%s' % (mirror, it['repo'], it['file'])
    STATE['phase'] = '下载 %s' % it['label']

    if manifest.size_of(dest) == it['size']:
        with LOCK:
            STATE['done'] += it['size']
        emit('PROG', p=STATE['done'] / STATE['total'], msg='%s 已存在，跳过' % it['label'])
        return True

    size = it['size']

    parts = dest + '.parts'
    os.makedirs(parts, exist_ok=True)
    count = (it['size'] + SEG - 1) // SEG
    jobs = []
    for i in range(count):
        a = i * SEG
        b = min(a + SEG - 1, it['size'] - 1)
        p = os.path.join(parts, '%05d.part' % i)
        if os.path.exists(p) and os.path.getsize(p) == b - a + 1:
            with LOCK:
                STATE['done'] += b - a + 1
            continue
        jobs.append((a, b, p))

    ok = True
    if jobs:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            res = [f.result() for f in [ex.submit(fetch, url, a, b, p) for a, b, p in jobs]]
        ok = all(res)
    if not ok:
        emit('ERR', msg='%s 有分段下载失败，重试可续传' % it['label'])
        return False

    with open(dest + '.merging', 'wb') as dst:
        for i in range(count):
            with open(os.path.join(parts, '%05d.part' % i), 'rb') as src:
                shutil.copyfileobj(src, dst, 8 << 20)
    os.replace(dest + '.merging', dest)
    if manifest.size_of(dest) != it['size']:
        emit('ERR', msg='%s 合并后大小不符' % it['label'])
        return False
    shutil.rmtree(parts, ignore_errors=True)
    return True


def download_clip1_small(mirror):
    STATE['phase'] = '下载 CLIP-L 配置'
    base = '%s/%s/resolve/main/' % (mirror, 'openai/clip-vit-large-patch14')
    for f in manifest.CLIP1_SMALL:
        dst = os.path.join(manifest.WEIGHTS_DIR, 'clip1', f)
        if os.path.exists(dst):
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            r = requests.get(base + f, timeout=120)
            if r.status_code == 200:
                open(dst, 'wb').write(r.content)
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mirror', choices=['auto', 'hf', 'official'], default='auto')
    ap.add_argument('--only', nargs='*', default=None)
    ap.add_argument('--keep-ckpt', action='store_true')
    ap.add_argument('--workers', type=int, default=12, help='并发连接数：6 省流 / 12 平衡 / 24 极速')
    args = ap.parse_args()

    rep = Reporter()
    rep.start()
    try:
        items = manifest.ITEMS
        if args.only:
            items = [i for i in items if i['key'] in args.only]

        total = sum(i['size'] for i in items)
        STATE['total'] = max(total, 1)
        STATE['done'] = 0
        need = total
        emit('PROG', p=0.001, msg='需要下载 %.1f GB' % (need / GB))

        mirrors = [manifest.MIRRORS['hf'], manifest.MIRRORS['official']]
        if args.mirror != 'auto':
            mirrors = [manifest.MIRRORS[args.mirror]]
        mirror = None
        for m in mirrors:
            try:
                probe(m)
                mirror = m
                break
            except Exception:
                emit('PROG', p=0.002, msg='镜像不可用，换下一个：%s' % m)
        if not mirror:
            emit('ERR', msg='所有镜像都连不上')
            return 1
        emit('PROG', p=0.003, msg='使用镜像 %s' % mirror)

        for it in items:
            if not download_item(it, mirror, args.workers):
                return 1
            if it['key'] == 'clip1':
                download_clip1_small(mirror)

        # SUPIR ckpt → fp16 safetensors
        supir = [i for i in manifest.ITEMS if i['key'] == 'supir'][0]
        ckpt = manifest.dest_path(supir)
        conv = os.path.join(manifest.WEIGHTS_DIR, supir['converted'])
        if manifest.size_of(ckpt) == supir['size'] and manifest.size_of(conv) < 1024 ** 3:
            STATE['phase'] = '转换 SUPIR 权重为 fp16（约 1~3 分钟）'
            emit('PROG', p=0.93, msg=STATE['phase'])
            from convert_ckpt import convert
            convert(ckpt, conv, progress=lambda r: emit('PROG', p=0.93 + 0.07 * r,
                                                        msg='转换中 %d%%' % int(r * 100)))
            if not args.keep_ckpt and manifest.size_of(conv) > 1024 ** 3:
                try:
                    os.remove(ckpt)
                    emit('PROG', p=0.995, msg='已删除中间文件 SUPIR-v0Q.ckpt（省 5 GB）')
                except OSError:
                    pass

        STATE['done'] = STATE['total']
        time.sleep(0.4)
        sel = {i['key'] for i in items}
        if all(st == 'ready' for it, st in manifest.status() if it['key'] in sel):
            emit('DONE', msg='模型已就绪')
            return 0
        emit('ERR', msg='下载完成但校验未通过，请重试')
        return 1
    except Exception as e:
        import traceback
        emit('ERR', msg='%s: %s' % (type(e).__name__, e),
             trace=traceback.format_exc()[-1000:])
        return 1
    finally:
        STATE['stop'] = True


if __name__ == '__main__':
    sys.exit(main())
