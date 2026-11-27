#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""图片超分 · SUPIR 客户端（PySide6）

首次运行会检测模型权重，缺失时弹出下载向导（约 20 GB）。
本仓库不含权重；权重许可见 NOTICE。
"""
import json
import os
import sys

from PySide6.QtCore import Qt, QProcess
from PySide6.QtGui import QFont, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog, QFrame,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(APP_DIR)
sys.path.insert(0, APP_DIR)

import manifest  # noqa: E402

PY = os.path.join(ROOT, 'runtime', 'python311', 'pythonw.exe')
WORKER = os.path.join(APP_DIR, 'worker.py')
DOWNLOADER = os.path.join(APP_DIR, 'downloader.py')
GB = 1024 ** 3
IMG_EXT = ('.png', '.jpg', '.jpeg', '.bmp', '.webp', '.tif', '.tiff')

QSS = """
QWidget { background: #1b1d22; color: #e6e8ee; font-family: "Microsoft YaHei UI", "Segoe UI"; font-size: 13px; }
QLabel#title { font-size: 19px; font-weight: 600; }
QLabel#sub { color: #8b93a7; font-size: 12px; }
QLabel#big { font-size: 16px; font-weight: 600; }
QFrame#card { background: #232730; border-radius: 10px; }
QPushButton { background: #2f3644; border: none; border-radius: 8px; padding: 9px 16px; }
QPushButton:hover { background: #3a4355; }
QPushButton:disabled { background: #262a33; color: #5b6273; }
QPushButton#go { background: #2f7cf6; font-weight: 600; }
QPushButton#go:hover { background: #4a8dfa; }
QPushButton#go:disabled { background: #2a3a55; color: #7d8798; }
QComboBox, QSpinBox, QLineEdit { background: #2a2f3a; border: 1px solid #3a4252;
    border-radius: 7px; padding: 6px 8px; }
QComboBox:focus, QSpinBox:focus, QLineEdit:focus { border: 1px solid #2f7cf6; }
QProgressBar { background: #2a2f3a; border: none; border-radius: 7px; height: 14px; text-align: center; }
QProgressBar::chunk { background: #2f7cf6; border-radius: 7px; }
QListWidget { background: #232730; border: none; border-radius: 8px; padding: 4px; }
QPlainTextEdit { background: #16181d; border: none; border-radius: 8px; color: #9aa3b5; font-size: 12px; }
QScrollBar:vertical { background: transparent; width: 10px; }
QScrollBar::handle:vertical { background: #3a4355; border-radius: 5px; }
"""


def fmt_size(n):
    if n >= GB:
        return '%.2f GB' % (n / GB)
    return '%.0f MB' % (n / 1024 / 1024)


class ModelSetupDialog(QDialog):
    """首次运行/缺模型时的下载向导。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle('准备模型 · 首次使用')
        self.setStyleSheet(QSS)
        self.resize(720, 520)
        self.proc = None
        self.ok = manifest.is_ready()

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)

        t = QLabel('第一次使用需要下载模型文件')
        t.setObjectName('big')
        lay.addWidget(t)
        need, have = manifest.total_download_bytes()
        hint = QLabel('本程序不含模型权重（体积原因 + 许可原因）。'
                      '需要下载约 %s，国内镜像速度一般 3~6 MB/s，全程约 1 小时。' % fmt_size(need))
        hint.setObjectName('sub')
        hint.setWordWrap(True)
        lay.addWidget(hint)

        card = QFrame()
        card.setObjectName('card')
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 10, 14, 10)
        self.listw = QListWidget()
        self.listw.setMaximumHeight(150)
        cl.addWidget(self.listw)
        lay.addWidget(card)
        self.refresh_list()

        row = QHBoxLayout()
        row.addWidget(QLabel('下载源'))
        self.mirror = QComboBox()
        self.mirror.addItems(['国内加速 hf-mirror（推荐）', '官方 huggingface.co（可能连不上）'])
        row.addWidget(self.mirror, 1)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel('下载并发'))
        self.workers = QComboBox()
        self.workers.addItems(['平衡 12 线程（推荐）', '极速 24 线程（网络好时更快）', '省流 6 线程（被限流时用）'])
        row2.addWidget(self.workers, 1)
        self.hint_thread = QLabel('')
        self.hint_thread.setObjectName('sub')
        row2.addWidget(self.hint_thread)
        lay.addLayout(row2)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setFormat('')
        lay.addWidget(self.bar)

        self.status = QLabel('等待开始')
        self.status.setObjectName('sub')
        lay.addWidget(self.status)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(96)
        lay.addWidget(self.log)

        btns = QHBoxLayout()
        self.btn_start = QPushButton('开始下载')
        self.btn_start.setObjectName('go')
        self.btn_start.setMinimumHeight(40)
        self.btn_start.clicked.connect(self.start)
        self.btn_later = QPushButton('稍后再说')
        self.btn_later.clicked.connect(self.reject)
        btns.addWidget(self.btn_start, 3)
        btns.addWidget(self.btn_later, 1)
        lay.addLayout(btns)

    def refresh_list(self):
        self.listw.clear()
        for it, st in manifest.status():
            mark = {'ready': '✓', 'missing': '✗', 'partial': '…'}[st]
            text = '%s  %-18s %8s   %s' % (mark, it['label'], fmt_size(it['size']),
                                           {'ready': '已就绪', 'missing': '未下载', 'partial': '未下完'}[st])
            self.listw.addItem(text)

    def start(self):
        if not os.path.isfile(PY):
            QMessageBox.critical(self, '缺少运行时', '找不到：\n%s' % PY)
            return
        self.btn_start.setEnabled(False)
        self.btn_later.setEnabled(False)
        self.log.appendPlainText('开始下载，请保持网络…')
        workers = [12, 24, 6][self.workers.currentIndex()]
        args = [DOWNLOADER, '--mirror', 'hf' if self.mirror.currentIndex() == 0 else 'official',
                '--workers', str(workers)]
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self.on_out)
        self.proc.readyReadStandardError.connect(lambda: self.proc.readAllStandardError())
        self.proc.finished.connect(self.on_finished)
        self.proc.start(PY, args)

    def on_out(self):
        raw = bytes(self.proc.readAllStandardOutput()).decode('utf-8', 'ignore')
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith('@@PROG '):
                try:
                    d = json.loads(line[7:])
                except Exception:
                    continue
                self.bar.setValue(int(float(d.get('p', 0)) * 1000))
                parts = [d.get('msg', ''), d.get('speed', ''), d.get('eta', '')]
                self.status.setText('   '.join([p for p in parts if p]))
            elif line.startswith('@@DONE'):
                self.bar.setValue(1000)
                self.status.setText('模型已就绪')
            elif line.startswith('@@ERR '):
                try:
                    msg = json.loads(line[6:]).get('msg', '')
                except Exception:
                    msg = line
                self.status.setText('出错：%s' % msg)
                self.log.appendPlainText(msg)
            elif line:
                self.log.appendPlainText(line[-200:])

    def on_finished(self, code, _st):
        self.proc = None
        self.refresh_list()
        if manifest.is_ready():
            self.ok = True
            QMessageBox.information(self, '完成', '模型已就绪，可以开始超分了。')
            self.accept()
            return
        self.btn_start.setEnabled(True)
        self.btn_later.setEnabled(True)
        self.btn_start.setText('继续下载（可续传）')
        self.status.setText('还没下完，可以再点一次继续（支持断点续传）')

    def closeEvent(self, e):
        if self.proc is not None:
            r = QMessageBox.question(self, '正在下载', '下载还没完成，确定要关闭吗？')
            if r != QMessageBox.Yes:
                e.ignore()
                return
            self.proc.kill()
        e.accept()


class DropFrame(QFrame):
    def __init__(self, on_drop):
        super().__init__()
        self.on_drop = on_drop
        self.setAcceptDrops(True)
        self.setObjectName('card')
        self.setMinimumHeight(96)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        self.hint = QLabel('把图片或文件夹拖到这里')
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setStyleSheet('color:#9aa3b5; font-size:15px;')
        self.hint2 = QLabel('支持 png / jpg / webp / bmp / tif，也可点下面「选择图片」')
        self.hint2.setAlignment(Qt.AlignCenter)
        self.hint2.setStyleSheet('color:#6d7488; font-size:12px;')
        lay.addWidget(self.hint)
        lay.addWidget(self.hint2)

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.setStyleSheet('QFrame#card { background:#2b3446; border:1px solid #2f7cf6; border-radius:10px; }')

    def dragLeaveEvent(self, e):
        self.setStyleSheet('')

    def dropEvent(self, e: QDropEvent):
        self.setStyleSheet('')
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile()]
        if paths:
            self.on_drop(paths)


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图片超分 · SUPIR v0Q')
        self.resize(940, 700)
        self.setStyleSheet(QSS)

        self.queue = []
        self.cur = 0
        self.out_dir = ''
        self.proc = None
        self.last_files = []
        self.last_stderr = ''

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        t = QLabel('图片超分')
        t.setObjectName('title')
        sub = QLabel('SUPIR v0Q · 本地 GPU 推理 · 画质优先')
        sub.setObjectName('sub')
        self.btn_model = QPushButton('模型状态')
        self.btn_model.clicked.connect(self.open_model_dialog)
        head.addWidget(t)
        head.addSpacing(10)
        head.addWidget(sub)
        head.addStretch(1)
        head.addWidget(self.btn_model)
        root.addLayout(head)

        self.drop = DropFrame(self.add_paths)
        root.addWidget(self.drop)

        self.listw = QListWidget()
        self.listw.setMaximumHeight(104)
        root.addWidget(self.listw)

        row = QHBoxLayout()
        row.setSpacing(8)
        btn_pick = QPushButton('选择图片 / 文件夹')
        btn_pick.clicked.connect(self.pick)
        btn_clear = QPushButton('清空')
        btn_clear.clicked.connect(self.clear_list)
        self.scale = QComboBox()
        self.scale.addItems(['2x（推荐）', '3x', '4x（更慢，图别太大）', '1x（只修细节）'])
        self.preset = QComboBox()
        self.preset.addItems(['质量优先', '折中', '保守（贴原图）'])
        row.addWidget(btn_pick)
        row.addWidget(btn_clear)
        row.addSpacing(6)
        row.addWidget(QLabel('倍数'))
        row.addWidget(self.scale, 1)
        row.addWidget(QLabel('预设'))
        row.addWidget(self.preset, 1)
        row.addWidget(QLabel('步数'))
        self.steps = QSpinBox()
        self.steps.setRange(10, 90)
        self.steps.setValue(50)
        self.steps.setFixedWidth(92)
        row.addWidget(self.steps)
        root.addLayout(row)

        cap_row = QHBoxLayout()
        cap_row.addWidget(QLabel('画面描述'))
        self.caption = QLineEdit()
        self.caption.setPlaceholderText('英文，可留空。例：an old man portrait, detailed skin pores, soft window light')
        cap_row.addWidget(self.caption, 1)
        root.addLayout(cap_row)

        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setValue(0)
        self.bar.setFormat('')
        root.addWidget(self.bar)

        st_row = QHBoxLayout()
        self.status = QLabel('等待添加图片')
        self.status.setObjectName('sub')
        self.pct = QLabel('0%')
        self.pct.setObjectName('sub')
        st_row.addWidget(self.status, 1)
        st_row.addWidget(self.pct)
        root.addLayout(st_row)

        act = QHBoxLayout()
        self.btn_go = QPushButton('开始超分')
        self.btn_go.setObjectName('go')
        self.btn_go.setMinimumHeight(42)
        self.btn_go.clicked.connect(self.start)
        self.btn_cancel = QPushButton('取消')
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self.cancel)
        self.btn_open = QPushButton('打开输出目录')
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self.open_out)
        act.addWidget(self.btn_go, 3)
        act.addWidget(self.btn_cancel, 1)
        act.addWidget(self.btn_open, 1)
        root.addLayout(act)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(110)
        self.log.setPlaceholderText('运行日志…')
        root.addWidget(self.log)

        self.check_models(initial=True)

    # ---------- 模型 ----------
    def check_models(self, initial=False):
        if manifest.is_ready():
            self.btn_model.setText('模型状态：已就绪')
            self.btn_go.setEnabled(True)
            return True
        self.btn_model.setText('模型状态：缺失（点这里下载）')
        self.btn_go.setEnabled(False)
        self.status.setText('模型还没下载，先点右上角「模型状态」下载')
        if initial:
            QTimer_single(self.open_model_dialog)
        return False

    def open_model_dialog(self):
        dlg = ModelSetupDialog(self)
        dlg.exec()
        self.check_models()

    # ---------- 文件 ----------
    def add_paths(self, paths):
        added = 0
        for p in paths:
            p = os.path.abspath(p)
            if os.path.isdir(p):
                self.queue.append(p)
                self.listw.addItem('📁 %s' % p)
                added += 1
            elif p.lower().endswith(IMG_EXT):
                self.queue.append(p)
                self.listw.addItem('🖼 %s' % p)
                added += 1
        if added:
            self.status.setText('已选 %d 项，点「开始超分」' % len(self.queue))

    def pick(self):
        f, _ = QFileDialog.getOpenFileNames(
            self, '选择图片', '', '图片 (*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff)')
        if f:
            self.add_paths(f)

    def clear_list(self):
        self.queue.clear()
        self.listw.clear()
        self.bar.setValue(0)
        self.pct.setText('0%')
        self.status.setText('等待添加图片')

    # ---------- 运行 ----------
    def start(self):
        if not self.queue:
            QMessageBox.information(self, '提示', '先拖一张图进来，或点「选择图片」')
            return
        if not manifest.is_ready():
            self.open_model_dialog()
            return
        if not os.path.isfile(PY):
            QMessageBox.critical(self, '缺少运行环境', '找不到 Python 运行时：\n%s' % PY)
            return
        self.cur = 0
        self.last_files = []
        self.btn_go.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.btn_open.setEnabled(False)
        self.log.clear()
        self.run_one()

    def run_one(self):
        if self.cur >= len(self.queue):
            self.finish_all()
            return
        src = self.queue[self.cur]
        base = os.path.dirname(src) if os.path.isfile(src) else src
        self.out_dir = os.path.join(base, 'supir_out')
        scale = [2, 3, 4, 1][self.scale.currentIndex()]
        preset = ['quality', 'balanced', 'faithful'][self.preset.currentIndex()]
        min_size = 1024 if scale >= 2 else 0

        args = [WORKER, '--input', src, '--output', self.out_dir,
                '--scale', str(scale), '--preset', preset,
                '--steps', str(self.steps.value()), '--min_size', str(min_size)]
        cap = self.caption.text().strip()
        if cap:
            args += ['--caption', cap]

        self.log.appendPlainText('▶ %s  %dx  %s' % (os.path.basename(src), scale, preset))
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self.on_out)
        self.proc.readyReadStandardError.connect(self.on_err)
        self.proc.finished.connect(self.on_finished)
        self.proc.start(PY, args)

    def on_out(self):
        if self.proc is None:
            return
        raw = bytes(self.proc.readAllStandardOutput()).decode('utf-8', 'ignore')
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith('@@PROG '):
                try:
                    d = json.loads(line[7:])
                except Exception:
                    continue
                pi = float(d.get('p', 0))
                overall = (self.cur + pi) / max(len(self.queue), 1)
                self.bar.setValue(int(overall * 1000))
                self.pct.setText('%.0f%%' % (overall * 100))
                if d.get('msg'):
                    self.status.setText(str(d['msg']))
            elif line.startswith('@@DONE '):
                try:
                    d = json.loads(line[7:])
                    self.last_files += d.get('files', [])
                    self.log.appendPlainText('✓ %d 张完成，用时 %ss' % (len(d.get('files', [])), d.get('seconds')))
                except Exception:
                    pass
            elif line.startswith('@@ERR '):
                try:
                    msg = json.loads(line[6:]).get('msg', '未知错误')
                except Exception:
                    msg = line
                self.log.appendPlainText('✗ ' + msg)
                self.status.setText(msg)
            else:
                keep = ('Loaded', 'loading', 'Error', 'error:', 'Traceback', 'File "', 'out of memory', 'OOM')
                if not any(k in line for k in keep) or len(line) > 220:
                    continue
                self.log.appendPlainText(line[-220:])

    def on_err(self):
        if self.proc is None:
            return
        raw = bytes(self.proc.readAllStandardError()).decode('utf-8', 'ignore').replace('\r', '\n')
        for line in raw.split('\n'):
            line = line.strip()
            if line and 'Traceback' in line:
                self.log.appendPlainText(line[-220:])

    def on_finished(self, code, _st):
        if code not in (0, None) and self.btn_cancel.isEnabled():
            self.log.appendPlainText('进程退出码 %s' % code)
        self.cur += 1
        if self.cur < len(self.queue):
            self.run_one()
        else:
            self.finish_all()

    def finish_all(self):
        self.btn_go.setEnabled(True)
        self.btn_cancel.setEnabled(False)
        self.btn_open.setEnabled(bool(self.out_dir))
        if self.bar.value() >= 990:
            self.bar.setValue(1000)
            self.pct.setText('100%')
            self.status.setText('完成，共 %d 张 → %s' % (len(self.last_files), self.out_dir))
        self.proc = None

    def cancel(self):
        if self.proc is not None:
            self.proc.kill()
            self.log.appendPlainText('已取消')
            self.status.setText('已取消')
        self.btn_cancel.setEnabled(False)

    def open_out(self):
        if self.out_dir and os.path.isdir(self.out_dir):
            os.startfile(self.out_dir)

    def closeEvent(self, e):
        if self.proc is not None:
            self.proc.kill()
        e.accept()


def QTimer_single(fn):
    from PySide6.QtCore import QTimer
    QTimer.singleShot(300, fn)


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont('Microsoft YaHei UI', 9))
    w = Main()
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
