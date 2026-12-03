# -*- coding: utf-8 -*-
"""
desktop_gui.py —— 四层联动门禁系统 · PyQt5 桌面可视化控制台
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统设计与实现

作用：
    把 L1 感知接入 -> L2 安全传输 -> L3 分析评估 -> L4 授权决策 的一次真实刷卡，
    用桌面窗口逐层点亮展示，配合门开合、信任仪表和实时日志，便于课堂演示与答辩投屏。

设计约束：
    1. 界面使用 PyQt5（本机已装 Qt 5.15.2 / PyQt 5.15.11），业务逻辑仍复用
       visual_demo.py 中基于 main.AccessSystem 的真实计算，不造数据、不改四层源码；
    2. 单进程运行，不启动 HTTP 服务、不打开浏览器，PyCharm 里直接 Run 即可；
    3. 演示刷卡写入 logs/visual_demo_log.jsonl，不污染课程审计日志 access_log.jsonl；
    4. L2 仍是 127.0.0.1:8883 上真实的 mTLS 双向认证通道。

运行：
    python desktop_gui.py                          # 打开桌面窗口
    python desktop_gui.py --list                   # 列出 TC01~TC08 用例，不启界面
    python desktop_gui.py --verify                 # 无界面实跑 8 用例 + 信任联动序列，输出 JSON
    python desktop_gui.py --case TC01                 # 打开窗口并自动刷一次卡
    python desktop_gui.py --pre TC01,TC02,TC04 --case TC05 --shot docs/拦截态.png
        # 先真实跑 3 个用例让日志表有历史，再执行 TC05 并保存界面截图后退出
    Windows 离屏截图（无桌面会话）需指定字体目录与虚拟屏幕尺寸：
        set QT_QPA_PLATFORM=offscreen:size=1600x1000
        set QT_QPA_FONTDIR=C:/Windows/Fonts
        python desktop_gui.py --pre TC02 --case TC01 --shot docs/放行态.png

依赖：
    pip install PyQt5==5.15.11
"""
import argparse
import json
import os
import sys
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from PyQt5.QtCore import Qt, QTimer, QThread, pyqtSignal, QRectF
from PyQt5.QtGui import QFont, QColor, QPainter, QPen, QBrush
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QVBoxLayout,
    QHBoxLayout, QGridLayout, QFormLayout, QComboBox, QLineEdit, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox, QSizePolicy,
    QAbstractItemView, QMessageBox,
)

# 复用已有的真实数据装配层：导入时会将演示日志切到独立文件
import visual_demo as vd


# ---------------------------------------------------------------- 配色与样式

C_BG = "#eef2f7"
C_CARD = "#ffffff"
C_BORDER = "#d7dfea"
C_TEXT = "#1f2b3a"
C_MUTED = "#6b7c93"
C_IDLE = "#c3ccd8"
C_PASS = "#2e8b64"
C_WARN = "#d99421"
C_BLOCK = "#cf4141"
C_ACCENT = "#2b5f9e"

STATE_COLOR = {
    "idle": C_IDLE,
    "pass": C_PASS,
    "warn": C_WARN,
    "block": C_BLOCK,
}
STATE_BG = {
    "idle": "#ffffff",
    "pass": "#f1faf5",
    "warn": "#fff9ee",
    "block": "#fff4f3",
}

APP_QSS = """
QWidget { font-family: "Microsoft YaHei"; color: %s; }
QMainWindow { background: %s; }
QGroupBox {
    border: 1px solid %s; border-radius: 8px; background: #ffffff;
    margin-top: 14px; font-weight: bold; font-size: 12px;
}
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 6px; color: #3a4a60; }
QPushButton {
    border: 1px solid #c9d4e2; border-radius: 6px; background: #ffffff;
    padding: 6px 10px; font-size: 12px;
}
QPushButton:hover { background: #eaf2fb; border-color: #7aa7d9; }
QPushButton:pressed { background: #d8e8f8; }
QPushButton:disabled { color: #9aa7b6; background: #f2f4f7; }
QComboBox, QLineEdit {
    border: 1px solid #c9d4e2; border-radius: 5px; padding: 5px 8px;
    background: #ffffff; font-size: 12px;
}
QComboBox::drop-down { border: none; }
QLabel#muted { color: %s; }
QTableWidget {
    border: 1px solid %s; border-radius: 6px; background: #ffffff;
    gridline-color: #e6ebf2; font-size: 11px;
}
QHeaderView::section {
    background: #e9eff7; border: 0; border-right: 1px solid #dbe3ee;
    padding: 5px 6px; font-weight: bold; color: #3a4a60;
}
""" % (C_TEXT, C_BG, C_BORDER, C_MUTED, C_BORDER)


def cn_font(size, bold=False):
    f = QFont()
    f.setFamily("Microsoft YaHei")
    f.setPointSize(size)
    f.setBold(bold)
    return f


def badge_style(color):
    return ("QLabel{background:%s;color:#ffffff;border-radius:9px;"
            "padding:2px 9px;font-size:11px;font-weight:bold;}" % color)


# 用例按钮上的短标签，完整描述仍保留在按钮 tooltip 与 --list 输出中
CASE_SHORT = {
    "TC01": "合法学生进 D01",
    "TC02": "管理员进 D02",
    "TC03": "学生越权进 D03",
    "TC04": "重放攻击",
    "TC05": "中间人篡改载荷",
    "TC06": "已注销卡片",
    "TC07": "伪造卡号",
    "TC08": "卡片未靠近",
}
GROUP_COLOR = {
    "正常通行": C_PASS,
    "异常与越权": C_WARN,
    "攻击场景": C_BLOCK,
    "其他": C_IDLE,
}


# ---------------------------------------------------------------- 自绘控件

class DoorWidget(QWidget):
    """门禁示意图：OPEN 时门扇向两侧滑开，DENY 时红框闪烁并闭锁。"""

    def __init__(self, parent=None):
        super(DoorWidget, self).__init__(parent)
        self.setMinimumHeight(215)
        self.ratio = 0.0            # 0=关闭 1=全开
        self.state = "idle"         # idle / open / deny
        self.flash_on = False
        self._anim_left = 0
        self._flash_left = 0

    def set_result(self, decision, instant=False):
        if decision == "OPEN":
            self.state = "open"
            self.flash_on = False
            self._flash_left = 0
            if instant:
                self.ratio = 1.0
                self.update()
            else:
                self.ratio = 0.0
                self._anim_left = 12
                self._step_anim()
        else:
            self.state = "deny"
            self.ratio = 0.0
            self._anim_left = 0
            if instant:
                self.flash_on = True
                self.update()
            else:
                self.flash_on = False
                self._flash_left = 6
                self._step_flash()

    def reset(self):
        self.state = "idle"
        self.ratio = 0.0
        self.flash_on = False
        self._anim_left = 0
        self._flash_left = 0
        self.update()

    def _step_anim(self):
        if self._anim_left <= 0:
            return
        self._anim_left -= 1
        self.ratio = min(1.0, self.ratio + 1.0 / 12.0)
        self.update()
        if self._anim_left > 0:
            QTimer.singleShot(28, self._step_anim)

    def _step_flash(self):
        if self._flash_left <= 0:
            self.flash_on = True
            self.update()
            return
        self._flash_left -= 1
        self.flash_on = (self._flash_left % 2 == 0)
        self.update()
        QTimer.singleShot(90, self._step_flash)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#ffffff"))

        # 地面与墙体
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#eef2f7"))
        p.drawRect(0, h - 26, w, 26)
        p.setBrush(QColor("#dfe6ef"))
        p.drawRect(18, 18, w - 36, h - 52)

        # 门框
        frame = QRectF(50, 30, w - 100, h - 68)
        pen = QPen(QColor("#8fa1b8"), 3)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRect(frame)

        # 门框内的通道底色：放行=浅绿通道，拒绝=浅红闭锁，等待=浅蓝
        if self.state == "open":
            inner = QColor("#e8f6ee")
        elif self.state == "deny":
            inner = QColor("#fdeceb")
        else:
            inner = QColor("#eef3fa")
        p.setPen(Qt.NoPen)
        p.setBrush(inner)
        p.drawRect(frame.adjusted(2, 2, -2, -2))

        # 门扇：随 ratio 向两侧滑开，全开时仍保留一条门扇贴在两侧
        gap = (frame.width() / 2.0) * self.ratio
        left_w = frame.width() / 2.0 - gap
        min_w = frame.width() * 0.11
        if left_w < min_w:
            left_w = min_w
        # 门扇保留在门框内侧两边，打开时中间形成明显通道
        offset = 0.0
        if self.state == "deny":
            door_color = QColor("#f6d6d4")
            edge_color = QColor(C_BLOCK if self.flash_on else "#d99b98")
        elif self.state == "open":
            door_color = QColor("#d5efdf")
            edge_color = QColor(C_PASS)
        else:
            door_color = QColor("#dbe4f0")
            edge_color = QColor("#9aacc2")

        p.setPen(QPen(edge_color, 2))
        p.setBrush(QBrush(door_color))
        p.drawRect(QRectF(frame.left() + 2 - offset, frame.top() + 2,
                          left_w, frame.height() - 4))
        p.drawRect(QRectF(frame.left() + frame.width() - left_w - 2 + offset,
                          frame.top() + 2, left_w, frame.height() - 4))

        # 把手
        p.setBrush(QBrush(QColor("#8497ae")))
        p.setPen(Qt.NoPen)
        if self.ratio < 0.9:
            p.drawEllipse(QRectF(frame.left() + 2 - offset + left_w - 14,
                                 frame.top() + frame.height() / 2 - 4, 6, 9))
            p.drawEllipse(QRectF(frame.left() + frame.width() - left_w - 2 + offset + 8,
                                 frame.top() + frame.height() / 2 - 4, 6, 9))

        # 顶部状态灯
        if self.state == "open":
            lamp, txt = QColor(C_PASS), "门禁开启 · 允许通行"
        elif self.state == "deny":
            lamp, txt = QColor(C_BLOCK), "门禁闭锁 · 拒绝通行"
        else:
            lamp, txt = QColor("#9aa9bc"), "等待刷卡"
        p.setBrush(lamp)
        p.drawEllipse(QRectF(w / 2.0 - 62, 8, 12, 12))
        p.setPen(QColor(C_TEXT))
        f = cn_font(10, True)
        p.setFont(f)
        p.drawText(QRectF(w / 2.0 - 44, 4, 130, 20), Qt.AlignVCenter | Qt.AlignLeft, txt)

        # 门内文字：加一层白底标签，避免关门时中间门缝线穿过文字
        center = QRectF(frame.left() + 8, frame.top() + frame.height() / 2 - 14,
                        frame.width() - 16, 28)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 225))
        p.drawRoundedRect(center, 5, 5)
        p.setPen(QColor(C_TEXT if self.state != "deny" else C_BLOCK))
        p.setFont(cn_font(9, True))
        if self.state == "open":
            label = "L4 已下发 OPEN 指令"
        elif self.state == "deny":
            label = "L4 已下发 DENY 指令"
        else:
            label = "L1 → L2 → L3 → L4"
        p.drawText(center, Qt.AlignCenter, label)

        # 拒绝时的红色外框
        if self.state == "deny" and self.flash_on:
            p.setPen(QPen(QColor(C_BLOCK), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(3, 3, w - 6, h - 6), 8, 8)
        p.end()


class TrustGauge(QWidget):
    """动态信任仪表：显示 before → after，并标出 L4 放行门槛。"""

    def __init__(self, parent=None):
        super(TrustGauge, self).__init__(parent)
        self.setMinimumHeight(96)
        self.before = 0.0
        self.after = 0.0
        self.threshold = 0.55
        self.minimum = 0.05
        self.maximum = 0.95
        self.risk = "-"

    def set_data(self, trust, instant=False):
        self.before = float(trust.get("before", 0.0))
        self.after = float(trust.get("after", 0.0))
        self.threshold = float(trust.get("threshold", 0.55))
        self.minimum = float(trust.get("min", 0.05))
        self.maximum = float(trust.get("max", 0.95))
        self.risk = trust.get("risk", "-")
        self.update()

    def reset(self):
        self.before = 0.0
        self.after = 0.0
        self.risk = "-"
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#ffffff"))

        p.setFont(cn_font(10, True))
        p.setPen(QColor(C_TEXT))
        p.drawText(QRectF(4, 2, w - 8, 20), Qt.AlignVCenter | Qt.AlignLeft,
                   "L3 动态信任值")

        x0, x1, y, bh = 14.0, float(w - 14), 54.0, 18.0
        span = x1 - x0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#e5ebf3"))
        p.drawRoundedRect(QRectF(x0, y, span, bh), 6, 6)

        def px(v):
            return x0 + span * (v - self.minimum) / max(0.0001, self.maximum - self.minimum)

        # before 区间（浅色）
        a, b = px(self.before), px(self.after)
        p.setBrush(QColor("#b9cde6"))
        p.drawRoundedRect(QRectF(min(a, b), y + 4, max(3.0, abs(b - a)), bh - 8), 4, 4)

        # after 指针
        color = QColor(C_PASS if self.after >= self.threshold else C_WARN)
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x0, y, max(2.0, b - x0), bh), 5, 5)

        # 门槛刻线
        tx = px(self.threshold)
        p.setPen(QPen(QColor(C_BLOCK), 2, Qt.DashLine))
        p.drawLine(int(tx), int(y - 7), int(tx), int(y + bh + 7))
        p.setPen(QColor(C_BLOCK))
        p.setFont(cn_font(9))
        p.drawText(QRectF(tx - 46, y + bh + 8, 92, 16), Qt.AlignCenter,
                   "门槛 %.2f" % self.threshold)

        # 数值
        p.setPen(QColor(C_TEXT))
        p.setFont(cn_font(11, True))
        p.drawText(QRectF(x0, 24, span, 26), Qt.AlignVCenter | Qt.AlignLeft,
                   "%.4f → %.4f" % (self.before, self.after))
        p.setFont(cn_font(9))
        p.setPen(QColor(C_MUTED))
        p.drawText(QRectF(x0, 24, span, 26), Qt.AlignVCenter | Qt.AlignRight,
                   "风险 %s" % self.risk)
        p.end()


class LayerCard(QFrame):
    """单层卡片：编号、名称、技术点、状态徽标、真实字段表。"""

    def __init__(self, idx, name, tech, parent=None):
        super(LayerCard, self).__init__(parent)
        self.setObjectName("layerCard")
        self.setMinimumWidth(198)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.state = "idle"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(11, 10, 11, 10)
        lay.setSpacing(6)

        head = QHBoxLayout()
        head.setSpacing(7)
        self.num = QLabel("L%d" % idx)
        self.num.setFont(cn_font(12, True))
        self.num.setStyleSheet("QLabel{color:%s;}" % C_ACCENT)
        self.title = QLabel(name)
        self.title.setFont(cn_font(11, True))
        self.badge = QLabel("待处理")
        self.badge.setStyleSheet(badge_style(C_IDLE))
        head.addWidget(self.num)
        head.addWidget(self.title)
        head.addStretch(1)
        head.addWidget(self.badge)
        lay.addLayout(head)

        self.tech = QLabel(tech)
        self.tech.setWordWrap(True)
        self.tech.setFont(cn_font(9))
        self.tech.setObjectName("muted")
        lay.addWidget(self.tech)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("QFrame{color:#e3e9f1;}")
        lay.addWidget(line)

        grid = QGridLayout()
        grid.setSpacing(3)
        grid.setColumnStretch(1, 1)
        self.value_labels = []
        self.key_labels = []
        for i in range(5):
            k = QLabel("-")
            k.setFont(cn_font(9))
            k.setObjectName("muted")
            v = QLabel("-")
            v.setFont(cn_font(9))
            v.setWordWrap(True)
            v.setStyleSheet("QLabel{color:#33465e;}")
            grid.addWidget(k, i, 0, Qt.AlignTop)
            grid.addWidget(v, i, 1, Qt.AlignTop)
            self.key_labels.append(k)
            self.value_labels.append(v)
        lay.addLayout(grid)
        lay.addStretch(1)
        self.set_state("idle", "待处理", [])

    def set_state(self, state, badge, fields):
        self.state = state
        color = STATE_COLOR[state]
        self.setStyleSheet(
            "QFrame#layerCard{border:2px solid %s;border-radius:10px;background:%s;}"
            % (color, STATE_BG[state])
        )
        self.badge.setText(badge)
        self.badge.setStyleSheet(badge_style(color))
        for i in range(5):
            if i < len(fields):
                pair = fields[i]
                self.key_labels[i].setText(str(pair[0]))
                self.value_labels[i].setText(str(pair[1]))
            else:
                self.key_labels[i].setText("")
                self.value_labels[i].setText("")


# ---------------------------------------------------------------- 后台刷卡线程

class SwipeWorker(QThread):
    """在后台线程执行一次真实四层联动，避免 TLS 通信期间界面卡顿。"""

    ok = pyqtSignal(dict)
    fail = pyqtSignal(str)

    def __init__(self, body, parent=None):
        super(SwipeWorker, self).__init__(parent)
        self.body = body

    def run(self):
        try:
            self.ok.emit(vd.run_swipe(self.body))
        except Exception as e:
            self.fail.emit("%s: %s" % (type(e).__name__, e))


# ---------------------------------------------------------------- 主窗口

class MainWindow(QMainWindow):
    def __init__(self, args):
        super(MainWindow, self).__init__()
        self.args = args
        self.shot_path = args.shot
        self.instant = bool(args.shot) or args.no_anim
        self.anim_step = 0 if self.instant else 165
        self.anim_base = 0 if self.instant else 90
        self._workers = []
        self._busy = False
        self._rows = []
        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._auto_tick)
        self._auto_queue = []
        self._auto_label = ""

        self.setWindowTitle("基于四层联动的物联网安全门禁系统 · 可视化控制台（PyQt5）")
        self.resize(1600, 1000)
        self.setMinimumSize(1360, 860)
        self.setStyleSheet(APP_QSS)

        central = QWidget()
        self.setCentralWidget(central)
        root = QGridLayout(central)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(10)

        root.addWidget(self._build_left(), 0, 0)
        root.addWidget(self._build_center(), 0, 1)
        root.addWidget(self._build_right(), 0, 2)
        root.addWidget(self._build_log_table(), 1, 0, 1, 3)
        root.setColumnStretch(1, 1)
        root.setRowStretch(0, 1)

        self._fill_controls()
        self._reset_view()

        # --pre / --case 组成一个真实执行的用例队列，最后一条完成后才截图
        self._queue = []
        seq = [x.strip() for x in (args.pre or "").split(",") if x.strip()]
        if args.case:
            seq.append(args.case)
        if seq:
            self._queue = seq
            QTimer.singleShot(160, self._queue_tick)

    # ------------------------------------------------------------ 左侧控制区
    def _build_left(self):
        box = QWidget()
        box.setFixedWidth(322)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(9)

        case_group = QGroupBox("测试用例（与报告表 5-2 一致）")
        cg = QGridLayout(case_group)
        cg.setSpacing(6)
        cg.setContentsMargins(9, 14, 9, 9)
        self.case_buttons = {}
        for i, c in enumerate(vd.CASES):
            short = CASE_SHORT.get(c["id"], c["desc"])
            color = GROUP_COLOR.get(c["group"], C_IDLE)
            b = QPushButton("%s  %s\n期望 %s" % (c["id"], short, c["expected"]))
            b.setFont(cn_font(9))
            b.setMinimumHeight(48)
            b.setToolTip("%s｜%s｜期望 %s" % (c["id"], c["desc"], c["expected"]))
            b.setStyleSheet(
                "QPushButton{border:1px solid #c9d4e2;border-left:3px solid %s;"
                "border-radius:6px;background:#ffffff;padding:5px 8px;"
                "font-size:11px;text-align:left;}"
                "QPushButton:hover{background:#eaf2fb;border-color:#7aa7d9;"
                "border-left-color:%s;}" % (color, color)
            )
            b.clicked.connect(lambda checked=False, cid=c["id"]: self._run_case(cid))
            cg.addWidget(b, i // 2, i % 2)
            self.case_buttons[c["id"]] = b
        lay.addWidget(case_group)

        custom = QGroupBox("自定义刷卡")
        form = QFormLayout(custom)
        form.setContentsMargins(9, 16, 9, 9)
        form.setSpacing(7)
        form.setLabelAlignment(Qt.AlignRight)
        self.card_combo = QComboBox()
        self.uid_edit = QLineEdit()
        self.door_combo = QComboBox()
        self.attack_combo = QComboBox()
        self.attack_combo.addItem("无（正常刷卡）", "none")
        self.attack_combo.addItem("重放攻击（复用旧 nonce）", "replay")
        self.attack_combo.addItem("中间人篡改载荷", "tamper")
        self.attack_combo.addItem("卡片未靠近", "absent")
        for w in (self.card_combo, self.uid_edit, self.door_combo, self.attack_combo):
            w.setFont(cn_font(10))
        form.addRow("持卡人", self.card_combo)
        form.addRow("卡片 UID", self.uid_edit)
        form.addRow("受控门", self.door_combo)
        form.addRow("攻击方式", self.attack_combo)
        self.swipe_btn = QPushButton("刷卡（执行真实四层联动）")
        self.swipe_btn.setFont(cn_font(10, True))
        self.swipe_btn.setMinimumHeight(34)
        self.swipe_btn.clicked.connect(self._run_custom)
        form.addRow(self.swipe_btn)
        lay.addWidget(custom)

        demo = QGroupBox("联动演示")
        dl = QVBoxLayout(demo)
        dl.setContentsMargins(9, 16, 9, 9)
        dl.setSpacing(7)
        self.auto_btn = QPushButton("自动演示 8 个用例")
        self.replay_btn = QPushButton("连续重放 3 次 + 合法卡复刷")
        self.reset_btn = QPushButton("重置会话（清空信任与演示日志）")
        for b in (self.auto_btn, self.replay_btn, self.reset_btn):
            b.setFont(cn_font(10))
            b.setMinimumHeight(32)
        self.auto_btn.clicked.connect(self._toggle_auto)
        self.replay_btn.clicked.connect(self._run_replay_chain)
        self.reset_btn.clicked.connect(self._reset_all)
        dl.addWidget(self.auto_btn)
        dl.addWidget(self.replay_btn)
        dl.addWidget(self.reset_btn)
        tip = QLabel("提示：信任值随每次真实刷卡动态变化，连续重放后合法卡也会被 L3 拦下。")
        tip.setObjectName("muted")
        tip.setWordWrap(True)
        tip.setFont(cn_font(9))
        dl.addWidget(tip)
        lay.addWidget(demo)
        lay.addStretch(1)
        return box

    # ------------------------------------------------------------ 中间流水线
    def _build_center(self):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        info = QFrame()
        info.setStyleSheet(
            "QFrame{background:#ffffff;border:1px solid %s;border-radius:8px;}" % C_BORDER)
        il = QVBoxLayout(info)
        il.setContentsMargins(12, 8, 12, 8)
        il.setSpacing(2)
        title = QLabel("L1 感知接入  →  L2 安全传输  →  L3 分析评估  →  L4 授权决策")
        title.setFont(cn_font(13, True))
        il.addWidget(title)
        self.tls_label = QLabel("-")
        self.tls_label.setFont(cn_font(9))
        self.tls_label.setObjectName("muted")
        il.addWidget(self.tls_label)
        lay.addWidget(info)

        pipeline = QHBoxLayout()
        pipeline.setSpacing(6)
        specs = [
            (1, "感知接入层", "RFID 采集 · 挑战应答 · 防重放"),
            (2, "数据传输层", "MQTT 封装 · HMAC · mTLS 加密"),
            (3, "数据分析层", "SHA-256 摘要 · HMAC 校验 · 动态信任"),
            (4, "应用决策层", "PKI 身份 · RBAC · 信任阈值"),
        ]
        self.cards = []
        for i, (idx, name, tech) in enumerate(specs):
            if i:
                arrow = QLabel("→")
                arrow.setFont(cn_font(16, True))
                arrow.setStyleSheet("QLabel{color:#9aacc2;}")
                arrow.setAlignment(Qt.AlignCenter)
                arrow.setFixedWidth(24)
                pipeline.addWidget(arrow)
            card = LayerCard(idx, name, tech)
            pipeline.addWidget(card, 1)
            self.cards.append(card)
        lay.addLayout(pipeline, 1)

        reason_box = QFrame()
        reason_box.setStyleSheet(
            "QFrame{background:#ffffff;border:1px solid %s;border-radius:8px;}" % C_BORDER)
        rl = QVBoxLayout(reason_box)
        rl.setContentsMargins(12, 9, 12, 9)
        rl.setSpacing(4)
        cap = QLabel("最近一次联动判定依据（来自 L4 的真实 reason 字段）")
        cap.setFont(cn_font(9, True))
        cap.setObjectName("muted")
        rl.addWidget(cap)
        self.reason_label = QLabel("等待刷卡…")
        self.reason_label.setWordWrap(True)
        self.reason_label.setFont(cn_font(11))
        self.reason_label.setMinimumHeight(54)
        self.reason_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        rl.addWidget(self.reason_label)
        lay.addWidget(reason_box)
        return box

    # ------------------------------------------------------------ 右侧结果区
    def _build_right(self):
        box = QWidget()
        box.setFixedWidth(336)
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(9)

        door_group = QGroupBox("门禁执行状态")
        dgl = QVBoxLayout(door_group)
        dgl.setContentsMargins(8, 14, 8, 8)
        self.door = DoorWidget()
        dgl.addWidget(self.door)
        lay.addWidget(door_group)

        result = QGroupBox("最终决策")
        rl = QVBoxLayout(result)
        rl.setContentsMargins(10, 16, 10, 10)
        rl.setSpacing(6)
        self.decision_label = QLabel("等待刷卡")
        self.decision_label.setFont(cn_font(24, True))
        self.decision_label.setAlignment(Qt.AlignCenter)
        self.decision_label.setMinimumHeight(52)
        rl.addWidget(self.decision_label)
        self.summary_label = QLabel("-")
        self.summary_label.setWordWrap(True)
        self.summary_label.setFont(cn_font(10))
        self.summary_label.setObjectName("muted")
        self.summary_label.setAlignment(Qt.AlignCenter)
        rl.addWidget(self.summary_label)
        lay.addWidget(result)

        trust_group = QGroupBox("信任与完整性")
        tl = QVBoxLayout(trust_group)
        tl.setContentsMargins(8, 14, 8, 8)
        self.gauge = TrustGauge()
        tl.addWidget(self.gauge)
        self.integrity_label = QLabel("HMAC 校验：-　篡改标记：-")
        self.integrity_label.setFont(cn_font(9))
        self.integrity_label.setObjectName("muted")
        tl.addWidget(self.integrity_label)
        lay.addWidget(trust_group)

        self.seq_label = QLabel("会话序号 0　耗时 -")
        self.seq_label.setFont(cn_font(9))
        self.seq_label.setObjectName("muted")
        lay.addWidget(self.seq_label)
        lay.addStretch(1)
        return box

    # ------------------------------------------------------------ 底部日志
    def _build_log_table(self):
        group = QGroupBox("实时联动日志（本次会话，写入 logs/visual_demo_log.jsonl）")
        lay = QVBoxLayout(group)
        lay.setContentsMargins(8, 14, 8, 8)
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels(
            ["时间", "序号", "场景", "卡片 UID", "门", "决策", "信任值", "判定层", "联动依据"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        hh = self.table.horizontalHeader()
        for i in range(8):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(8, QHeaderView.Stretch)
        self.table.setMinimumHeight(178)
        lay.addWidget(self.table)
        return group

    # ------------------------------------------------------------ 初始化数据
    def _fill_controls(self):
        tls = vd._tls_meta()
        self.tls_label.setText(
            "%s · %s · %s · %s:%s" % (tls.get("version", "-"),
                                      tls.get("cipher", "-"), tls.get("mode", "-"),
                                      tls.get("host", "-"), tls.get("port", "-"))
        )
        cards = vd._cards_meta()
        self.card_combo.addItem("（手动输入 UID）", "")
        for c in cards:
            self.card_combo.addItem("%s · %s · %s" % (c["owner"], c["role"], c["status"]),
                                    c["uid"])
        self.card_combo.currentIndexChanged.connect(self._on_card_selected)
        self.card_combo.setCurrentIndex(3)   # 默认王强（student）

        doors = sorted({d for p in vd._policies_meta() for d in p["doors"]})
        for d in doors:
            self.door_combo.addItem(d, d)

    def _on_card_selected(self, index):
        uid = self.card_combo.itemData(index)
        if uid:
            self.uid_edit.setText(uid)

    # ------------------------------------------------------------ 视图复位
    def _reset_view(self):
        for c in self.cards:
            c.set_state("idle", "待处理", [])
        self.door.reset()
        self.gauge.reset()
        self.decision_label.setText("等待刷卡")
        self.decision_label.setStyleSheet("QLabel{color:%s;}" % C_MUTED)
        self.reason_label.setText("等待刷卡…")
        self.summary_label.setText("-")
        self.integrity_label.setText("HMAC 校验：-　篡改标记：-")
        self.seq_label.setText("会话序号 0　耗时 -")

    def _reset_all(self):
        self._auto_timer.stop()
        self._auto_queue = []
        self.auto_btn.setText("自动演示 8 个用例")
        try:
            vd.reset_session()
        except Exception as e:
            QMessageBox.warning(self, "重置失败", str(e))
            return
        self._rows = []
        self.table.setRowCount(0)
        self._reset_view()

    # ------------------------------------------------------------ 刷卡与渲染
    def _start_swipe(self, body, tag):
        if self._busy:
            return
        self._busy = True
        self.summary_label.setText("正在执行四层联动…")
        w = SwipeWorker(body)
        w._tag = tag
        self._workers.append(w)
        w.ok.connect(lambda view, t=tag: self._on_result(view, t))
        w.fail.connect(self._on_error)
        w.finished.connect(lambda obj=w: self._drop_worker(obj))
        w.start()

    def _drop_worker(self, obj):
        if obj in self._workers:
            self._workers.remove(obj)

    def _run_case(self, cid):
        self._start_swipe({"case_id": cid}, cid)

    def _run_custom(self):
        uid = self.uid_edit.text().strip()
        if not uid:
            QMessageBox.information(self, "提示", "请先选择持卡人或填写卡片 UID")
            return
        body = {"uid": uid,
                "door_id": self.door_combo.currentData(),
                "attack": self.attack_combo.currentData()}
        self._start_swipe(body, "自定义")

    def _on_error(self, msg):
        self._busy = False
        self.summary_label.setText("执行失败：" + msg)
        QMessageBox.critical(self, "四层联动执行失败", msg)
        if self.shot_path:
            QTimer.singleShot(200, self.close)

    def _on_result(self, view, tag):
        self._busy = False
        # 逐层点亮：从 L1 到 L4 依次落到真实状态
        for c in self.cards:
            c.set_state("idle", "处理中", [])
        for i, layer in enumerate(view["layers"]):
            QTimer.singleShot(self.anim_base + i * self.anim_step,
                              lambda i=i, layer=layer: self._light_layer(i, layer))
        QTimer.singleShot(self.anim_base + len(view["layers"]) * self.anim_step + 40,
                          lambda: self._show_result(view, tag))

    def _light_layer(self, i, layer):
        if i < len(self.cards):
            self.cards[i].set_state(layer["state"], layer["badge"], layer["fields"])

    def _show_result(self, view, tag):
        decision = view["decision"]
        color = C_PASS if decision == "OPEN" else C_BLOCK
        self.decision_label.setText("OPEN · 放行" if decision == "OPEN" else "DENY · 拒绝")
        self.decision_label.setStyleSheet("QLabel{color:%s;}" % color)
        self.reason_label.setText(view["reason"] or "-")
        self.summary_label.setText(
            "%s｜持卡人 %s（%s）｜拦截/判定层 %s" % (view["door_id"], view["holder"],
                                                 view["role"], view["blocked_by"]))
        self.gauge.set_data(view["trust"])
        self.integrity_label.setText(
            "HMAC 校验：%s　篡改标记：%s" %
            ("通过" if view["mac_valid"] else "失败", "是" if view["tampered"] else "否"))
        self.seq_label.setText("会话序号 %d　耗时 %.1f ms" % (view["seq"], view["elapsed_ms"]))
        self.door.set_result(decision, instant=self.instant)
        self._append_row(view, tag)
        if self._queue:
            QTimer.singleShot(40 if self.instant else 520, self._queue_tick)
        elif self._auto_queue:
            self._auto_timer.start(1350 if not self.instant else 30)
        elif self.shot_path:
            QTimer.singleShot(420, self._do_shot)

    def _append_row(self, view, tag):
        import time
        row = [
            time.strftime("%H:%M:%S"),
            str(view["seq"]),
            tag,
            view["uid"],
            view["door_id"],
            view["decision"],
            "%.4f" % view["trust"]["after"],
            view["blocked_by"],
            view["reason"],
        ]
        self._rows.append(row)
        if len(self._rows) > 40:
            self._rows = self._rows[-40:]
        self.table.setRowCount(len(self._rows))
        for r, values in enumerate(self._rows):
            for c, val in enumerate(values):
                item = QTableWidgetItem(str(val))
                item.setFont(cn_font(9))
                if c == 5:
                    item.setForeground(QColor(C_PASS if val == "OPEN" else C_BLOCK))
                    f = cn_font(9, True)
                    item.setFont(f)
                if c == 8:
                    item.setToolTip(str(val))
                self.table.setItem(r, c, item)
        self.table.scrollToBottom()

    # ------------------------------------------------------------ 自动演示
    def _queue_tick(self):
        """启动/截图队列：逐个真实执行用例，最后一条的结果就是截图画面。"""
        if not self._queue:
            return
        cid = self._queue.pop(0)
        self._start_swipe({"case_id": cid}, cid)

    def _toggle_auto(self):
        if self._auto_timer.isActive() or self._auto_queue:
            self._auto_timer.stop()
            self._auto_queue = []
            self.auto_btn.setText("自动演示 8 个用例")
            return
        self._queue = []
        vd.reset_session()
        self._rows = []
        self.table.setRowCount(0)
        self._reset_view()
        self._auto_queue = [c["id"] for c in vd.CASES]
        self._auto_label = "自动演示"
        self.auto_btn.setText("停止演示")
        self._auto_tick()

    def _run_replay_chain(self):
        if self._auto_timer.isActive() or self._auto_queue:
            self._auto_timer.stop()
            self._auto_queue = []
            self.auto_btn.setText("自动演示 8 个用例")
        self._queue = []
        vd.reset_session()
        self._rows = []
        self.table.setRowCount(0)
        self._reset_view()
        # 3 次重放攻击压低信任，再用合法学生卡复刷，观察 L3 联动拦截
        self._auto_queue = ["TC04", "TC04", "TC04", "TC01"]
        self._auto_label = "连续重放联动"
        self.auto_btn.setText("停止演示")
        self._auto_tick()

    def _auto_tick(self):
        self._auto_timer.stop()
        if not self._auto_queue:
            self.auto_btn.setText("自动演示 8 个用例")
            return
        cid = self._auto_queue.pop(0)
        self._start_swipe({"case_id": cid}, "%s/%s" % (self._auto_label, cid))

    # ------------------------------------------------------------ 截图与关闭
    def _do_shot(self):
        path = self.shot_path
        if not os.path.isabs(path):
            path = os.path.join(BASE_DIR, path)
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder, exist_ok=True)
        QApplication.processEvents()
        ok = self.grab().save(path)
        print("[shot] %s -> %s" % (path, "OK" if ok else "FAILED"))
        self.close()

    def closeEvent(self, event):
        self._auto_timer.stop()
        for w in list(self._workers):
            w.wait(1500)
        try:
            if getattr(vd, "_system", None) is not None:
                vd._system.close()
        except Exception:
            pass
        event.accept()


# ---------------------------------------------------------------- 命令行功能

def run_list():
    out = []
    for c in vd.CASES:
        out.append({"id": c["id"], "desc": c["desc"], "kwargs": c["kwargs"],
                    "expected": c["expected"], "group": c["group"]})
    print(json.dumps({"cases": out}, ensure_ascii=False, indent=2))
    return 0


def run_verify():
    """无界面实跑 8 用例 + 信任联动序列，输出真实结果 JSON，供验收留档。"""
    vd.init_system()
    cases = []
    try:
        vd.reset_session()
        for c in vd.CASES:
            v = vd.run_swipe({"case_id": c["id"]})
            cases.append({
                "id": c["id"], "desc": c["desc"], "expected": c["expected"],
                "decision": v["decision"], "blocked_by": v["blocked_by"],
                "trust_after": v["trust"]["after"], "mac_valid": v["mac_valid"],
                "tampered": v["tampered"], "elapsed_ms": v["elapsed_ms"],
                "passed": v["decision"] == c["expected"],
            })
        vd.reset_session()
        chain = []
        for cid in ("TC04", "TC04", "TC04", "TC01"):
            v = vd.run_swipe({"case_id": cid})
            chain.append({
                "case": cid, "decision": v["decision"],
                "trust_before": v["trust"]["before"],
                "trust_after": v["trust"]["after"],
                "blocked_by": v["blocked_by"], "reason": v["reason"],
            })
        tls = vd._tls_meta()
        report = {
            "python": sys.version.split()[0],
            "pyqt": "imported by GUI only",
            "tls": {"version": tls.get("version"), "cipher": tls.get("cipher"),
                    "mode": tls.get("mode"), "port": tls.get("port")},
            "cases": cases,
            "all_cases_passed": all(x["passed"] for x in cases),
            "trust_chain": chain,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["all_cases_passed"] else 1
    finally:
        try:
            vd._system.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="四层联动门禁系统 · PyQt5 桌面可视化控制台")
    ap.add_argument("--list", action="store_true", help="列出 TC01~TC08 用例后退出")
    ap.add_argument("--verify", action="store_true", help="无界面实跑 8 用例与信任联动序列")
    ap.add_argument("--case", help="启动后自动执行的用例编号，如 TC01")
    ap.add_argument("--pre", default="",
                    help="在 --case 之前依次执行的用例，逗号分隔，用于让日志表有真实历史")
    ap.add_argument("--shot", help="执行完 --case 后保存窗口截图到指定路径并退出")
    ap.add_argument("--no-anim", action="store_true", help="关闭逐层点亮动画（直接显示结果）")
    args = ap.parse_args()

    if args.list:
        return run_list()
    if args.verify:
        return run_verify()
    if args.shot and not args.case:
        ap.error("--shot 需要同时指定 --case")

    try:
        from PyQt5.QtCore import QT_VERSION_STR, PYQT_VERSION_STR
    except ImportError:
        print("缺少 PyQt5，请先执行： pip install PyQt5==5.15.11")
        return 2

    # Qt 5.15 已默认开启高 DPI 位图，旧版本才需要显式设置
    if hasattr(Qt, "AA_EnableHighDpiPixmaps"):
        QApplication.setAttribute(Qt.AA_EnableHighDpiPixmaps, True)
    if hasattr(Qt, "AA_UseHighDpiPixmaps"):
        QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    app.setFont(cn_font(10))
    app.setStyleSheet(APP_QSS)
    try:
        vd.init_system()
    except Exception:
        traceback.print_exc()
        print("四层系统初始化失败，请确认 certs/ 下证书与 8883 端口可用。")
        return 3
    print("[gui] Qt %s / PyQt %s · L2 mTLS 已就绪 · 演示日志独立落盘" %
          (QT_VERSION_STR, PYQT_VERSION_STR))
    win = MainWindow(args)
    win.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
