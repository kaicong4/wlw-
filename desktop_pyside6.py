# -*- coding: utf-8 -*-
"""
desktop_pyside6.py —— 四层联动门禁系统 · Apple 风格桌面控制台（PySide6）
《物联网信息安全技术》课程设计：基于四层联动的物联网安全门禁系统设计与实现

设计取向：
    参考 Apple 官网的视觉语言——大量留白、细体大字、克制的黑白灰、
    圆角浅色块与柔和渐变、蓝色胶囊按钮、平滑淡入与门开合动画。
    界面只做呈现，所有字段仍来自 main.AccessSystem.swipe() 的真实返回值。

运行：
    python desktop_pyside6.py                       # 打开桌面窗口
    python desktop_pyside6.py --list                # 列出 TC01~TC08，不启界面
    python desktop_pyside6.py --verify              # 无界面实跑 8 用例 + 信任联动链
    python desktop_pyside6.py --zoom 1.25           # 以 125% 缩放启动
    python desktop_pyside6.py --fullscreen          # 全屏启动

界面操作：
    顶栏 − / 100% / + 调整整体缩放（0.8~1.6，改变倍数会重启一次进程并恢复现场）
    「全屏」按钮或 F11 切换全屏，Esc 退出
    Ctrl+滚轮、Ctrl++、Ctrl+-、Ctrl+0 同样可缩放

依赖：pip install PySide6==6.12.1 pymysql==1.1.1
      （pymysql 缺失或远程库不可达时，repository.py 自动回退本地 SQLite）
"""
import argparse
import json
import os
import sys
import time
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from PySide6.QtCore import (
    Qt, QTimer, QThread, Signal, Property, QPropertyAnimation,
    QEasingCurve, QRectF, QPointF, QDate, QProcess, qVersion,
)
from PySide6.QtGui import (
    QFont, QColor, QPainter, QPen, QBrush, QLinearGradient, QPainterPath,
    QShortcut, QKeySequence,
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QDialog, QWidget, QLabel, QPushButton,
    QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox, QLineEdit, QFrame,
    QTextEdit, QGraphicsOpacityEffect, QSizePolicy, QStackedWidget,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QDateEdit, QMessageBox,
)

import visual_demo as vd
import repository


# ---------------------------------------------------------------- 设计常量

BG = "#ffffff"
BLOCK = "#f5f5f7"          # Apple 常用的浅灰大色块
BLOCK_SOFT = "#fafafc"
INK = "#1d1d1f"
INK2 = "#6e6e73"
INK3 = "#86868b"
LINE = "#e5e5ea"
BLUE = "#0071e3"
BLUE_HOVER = "#0077ed"
GREEN = "#248a3d"
GREEN_LIGHT = "#dff2e6"
RED = "#c4281c"
RED_LIGHT = "#ffe6e3"
ORANGE = "#b26a00"
ORANGE_LIGHT = "#fff1dc"
IDLE = "#e5e5ea"

STATE_STYLE = {
    "idle": (INK3, IDLE, "待处理"),
    "pass": (GREEN, GREEN_LIGHT, "通过"),
    "warn": (ORANGE, ORANGE_LIGHT, "注意"),
    "block": (RED, RED_LIGHT, "拦截"),
}

CASE_LABEL = {
    "TC01": "合法放行",
    "TC02": "管理员",
    "TC03": "越权访问",
    "TC04": "重放攻击",
    "TC05": "篡改载荷",
    "TC06": "注销卡",
    "TC07": "伪造卡号",
    "TC08": "未靠近",
}

# 每层在极简卡片上只展示两个最有代表性的真实字段，完整报文在详情面板里
KEY_FIELDS = [(0, 2), (0, 4), (1, 3), (1, 4)]

# 缩放采用 Qt 原生高 DPI 因子 QT_SCALE_FACTOR：改变倍数时重启一次进程，
# 字体、控件几何、门禁自绘图整体等比变化，布局与交互完全不受影响
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = 0.8, 1.6, 0.1
UI_STATE_FILE = os.path.join(BASE_DIR, "logs", "ui_state.json")

APP_QSS = """
QWidget {
    font-family: "Segoe UI", "DengXian", "Microsoft YaHei", sans-serif;
    color: %s;
}
QMainWindow, QDialog { background: %s; }
QPushButton {
    border: 1px solid #d2d2d7; background: #ffffff; border-radius: 17px;
    padding: 8px 17px; font-size: 12px; color: %s;
}
QPushButton:hover { border-color: %s; color: %s; }
QPushButton:disabled { color: #b0b0b5; border-color: #e5e5ea; }
QPushButton#primary {
    background: %s; color: #ffffff; border: none; border-radius: 18px;
    padding: 10px 24px; font-size: 12px;
}
QPushButton#primary:hover { background: %s; color: #ffffff; }
QPushButton#secondary {
    background: #ffffff; color: %s; border: 1px solid #d2d2d7;
    border-radius: 18px; padding: 10px 24px; font-size: 12px;
}
QPushButton#link {
    border: none; background: transparent; color: %s;
    padding: 6px 4px; font-size: 11px;
}
QPushButton#link:hover { color: #004fa8; }
QPushButton#pill {
    border: 1px solid #d2d2d7; background: #ffffff; border-radius: 16px;
    padding: 8px 14px; font-size: 11px;
}
QPushButton#pill:hover { border-color: %s; color: %s; }
QPushButton#pillActive {
    border: 1px solid %s; background: %s; color: #ffffff;
    border-radius: 16px; padding: 8px 14px; font-size: 11px;
}
QPushButton#winBtn {
    border: none; background: %s; border-radius: 12px;
    color: %s; font-size: 13px; padding: 0;
}
QPushButton#winBtn:hover { background: #e5e5ea; color: %s; }
QLineEdit, QComboBox {
    border: 1px solid #d2d2d7; border-radius: 10px;
    padding: 8px 12px; background: %s; font-size: 12px;
}
QDateEdit {
    border: 1px solid #d2d2d7; border-radius: 10px;
    padding: 7px 12px; background: #ffffff; font-size: 12px;
}
QTabWidget::pane { border: none; background: #ffffff; top: 4px; }
QTabBar::tab {
    border: none; background: transparent; color: #6e6e73;
    padding: 9px 24px; font-size: 12px; border-bottom: 2px solid #e5e5ea;
}
QTabBar::tab:selected { color: #1d1d1f; border-bottom: 2px solid #0071e3; }
QTableWidget {
    border: 1px solid #e5e5ea; border-radius: 12px; background: #ffffff;
    gridline-color: #f2f2f4; font-size: 11px;
}
QTableWidget::item { padding: 7px 8px; }
QTableWidget::item:selected { background: #e8f2ff; color: #1d1d1f; }
QHeaderView::section {
    border: none; background: #f5f5f7; color: #6e6e73;
    padding: 9px 6px; font-size: 11px; font-weight: 600;
}
QTextEdit {
    border: none; background: %s; border-radius: 14px;
    padding: 14px; font-family: Consolas, "Courier New", monospace; font-size: 11px;
}
""" % (INK, BG, INK, BLUE, BLUE, BLUE, BLUE_HOVER, BLUE, BLUE, BLUE, BLUE,
       BLUE, BLUE, BLOCK, INK2, INK, BLOCK_SOFT, BLOCK)


def fnt(size, weight=QFont.Weight.Normal):
    """Segoe UI 负责英文与数字，中文由 Qt 自动回退到等线/黑体。"""
    f = QFont("Segoe UI", size)
    f.setWeight(weight)
    return f


def label(text, size=11, weight=QFont.Weight.Normal, color=INK, align=None):
    lb = QLabel(text)
    lb.setFont(fnt(size, weight))
    lb.setStyleSheet("QLabel{color:%s;background:transparent;}" % color)
    if align is not None:
        lb.setAlignment(align)
    return lb


def hline():
    line = QFrame()
    line.setFixedHeight(1)
    line.setStyleSheet("QFrame{background:%s;}" % LINE)
    return line


# ---------------------------------------------------------------- 自绘控件

class AppleDoor(QWidget):
    """产品图式的门禁示意：柔和渐变底 + 极简门板 + 平滑开合动画。"""

    def __init__(self, parent=None):
        super(AppleDoor, self).__init__(parent)
        self._ratio = 0.0
        self.state = "idle"
        self.door_id = "D01"
        self._anim = None
        self.setMinimumHeight(200)

    def get_ratio(self):
        return self._ratio

    def set_ratio(self, value):
        self._ratio = float(value)
        self.update()

    ratio = Property(float, get_ratio, set_ratio)

    def set_result(self, decision, door_id, instant=False):
        self.door_id = door_id
        self.state = "open" if decision == "OPEN" else "deny"
        target = 1.0 if decision == "OPEN" else 0.0
        if self._anim is not None:
            self._anim.stop()
        if instant:
            self._ratio = target
            self.update()
            return
        self._anim = QPropertyAnimation(self, b"ratio")
        self._anim.setDuration(520)
        self._anim.setStartValue(self._ratio)
        self._anim.setEndValue(target)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.start()

    def reset(self):
        if self._anim is not None:
            self._anim.stop()
        self.state = "idle"
        self._ratio = 0.0
        self.door_id = "D01"
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # 大圆角渐变底，随状态换色
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, w, h), 22, 22)
        grad = QLinearGradient(0, 0, w, h)
        if self.state == "open":
            c0, c1 = "#e9f8ef", "#e2f1ff"
        elif self.state == "deny":
            c0, c1 = "#ffefed", "#fff2ec"
        else:
            c0, c1 = "#eef3fb", "#f5f0fc"
        grad.setColorAt(0, QColor(c0))
        grad.setColorAt(1, QColor(c1))
        p.fillPath(path, QBrush(grad))

        # 门框
        frame = QRectF(w * 0.17, 22, w * 0.66, h - 56)
        p.setPen(QPen(QColor("#ffffff"), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(frame, 16, 16)

        inner = frame.adjusted(4, 4, -4, -4)
        gap = inner.width() / 2.0 * self._ratio
        leaf_w = max(inner.width() * 0.115, inner.width() / 2.0 - gap)

        # 两扇门板
        p.setPen(QPen(QColor("#ffffff"), 1.5))
        p.setBrush(QColor(255, 255, 255, 220))
        p.drawRoundedRect(QRectF(inner.left(), inner.top(), leaf_w, inner.height()), 12, 12)
        p.drawRoundedRect(QRectF(inner.right() - leaf_w, inner.top(),
                                 leaf_w, inner.height()), 12, 12)

        # 中央状态符号
        cx, cy = w / 2.0, frame.top() + frame.height() / 2.0
        if self.state == "open":
            pen = QPen(QColor(GREEN), 3.2, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 12, cy), QPointF(cx - 3, cy + 9))
            p.drawLine(QPointF(cx - 3, cy + 9), QPointF(cx + 13, cy - 10))
        elif self.state == "deny":
            pen = QPen(QColor(RED), 3.2, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawLine(QPointF(cx - 9, cy - 9), QPointF(cx + 9, cy + 9))
            p.drawLine(QPointF(cx + 9, cy - 9), QPointF(cx - 9, cy + 9))
        else:
            p.setPen(QPen(QColor(INK3), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(cx - 10, cy - 10, 20, 20))

        # 底部说明
        p.setPen(QColor(INK2))
        p.setFont(fnt(10))
        if self.state == "open":
            cap = "%s · 通道已开启" % self.door_id
        elif self.state == "deny":
            cap = "%s · 门禁保持闭锁" % self.door_id
        else:
            cap = "等待刷卡"
        p.drawText(QRectF(0, h - 28, w, 20),
                   Qt.AlignmentFlag.AlignCenter, cap)
        p.end()


class TrustMeter(QWidget):
    """细条信任仪表：大数字 + 渐变进度 + 门槛刻线。"""

    def __init__(self, parent=None):
        super(TrustMeter, self).__init__(parent)
        self.before = 0.0
        self.after = 0.0
        self.threshold = 0.55
        self.minimum = 0.05
        self.maximum = 0.95
        self.risk = "-"
        self.setMinimumHeight(84)

    def set_data(self, trust):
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
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor(BG))

        p.setPen(QColor(INK2))
        p.setFont(fnt(11))
        p.drawText(QRectF(0, 0, 130, 24),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   "动态信任值")

        p.setPen(QColor(INK))
        p.setFont(fnt(27, QFont.Weight.Light))
        p.drawText(QRectF(w - 210, -2, 210, 28),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   "%.4f" % self.after)

        y, bh, x0, x1 = 44.0, 8.0, 0.0, float(w)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(LINE))
        path = QPainterPath()
        path.addRoundedRect(QRectF(x0, y, x1, bh), 4, 4)
        p.fillPath(path, QBrush(QColor(LINE)))

        def px(v):
            return x1 * (v - self.minimum) / max(0.0001, self.maximum - self.minimum)

        fill_w = max(2.0, px(self.after))
        grad = QLinearGradient(0, 0, x1, 0)
        if self.after >= self.threshold:
            grad.setColorAt(0, QColor("#5ac8fa"))
            grad.setColorAt(1, QColor(BLUE))
        else:
            grad.setColorAt(0, QColor("#ffb340"))
            grad.setColorAt(1, QColor("#ff7a45"))
        fill = QPainterPath()
        fill.addRoundedRect(QRectF(0, y, fill_w, bh), 4, 4)
        p.fillPath(fill, QBrush(grad))

        tx = px(self.threshold)
        p.setPen(QPen(QColor(INK3), 1, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(tx, y - 5), QPointF(tx, y + bh + 5))
        p.setPen(QColor(INK3))
        p.setFont(fnt(9))
        p.drawText(QRectF(tx - 52, y + bh + 6, 104, 16),
                   Qt.AlignmentFlag.AlignCenter, "门槛 %.2f" % self.threshold)

        p.setPen(QColor(INK3))
        p.setFont(fnt(9))
        p.drawText(QRectF(0, y + bh + 6, w, 16),
                   Qt.AlignmentFlag.AlignLeft,
                   "%.4f → %.4f   ·   风险 %s" % (self.before, self.after, self.risk))
        p.end()


class LayerTile(QFrame):
    """四层链路里的单层浅灰卡片：序号、名称、关键字段、状态点。"""

    def __init__(self, idx, name, tech, parent=None):
        super(LayerTile, self).__init__(parent)
        self.setObjectName("tile")
        self.setFixedHeight(78)
        self.setStyleSheet("QFrame#tile{background:%s;border-radius:16px;}" % BLOCK)
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.5)
        self.setGraphicsEffect(self._opacity)
        self._anim = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(15, 9, 16, 9)
        lay.setSpacing(13)

        self.badge = QLabel(str(idx))
        self.badge.setFixedSize(34, 34)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFont(fnt(13, QFont.Weight.DemiBold))
        lay.addWidget(self.badge)

        mid = QVBoxLayout()
        mid.setSpacing(2)
        self.name = label(name, 13, QFont.Weight.DemiBold)
        self.tech = label("L%d · %s" % (idx, tech), 10, QFont.Weight.Normal, INK3)
        self.fields = label("等待刷卡", 10, QFont.Weight.Normal, INK2)
        mid.addWidget(self.name)
        mid.addWidget(self.tech)
        mid.addWidget(self.fields)
        lay.addLayout(mid, 1)

        right = QVBoxLayout()
        right.setSpacing(5)
        right.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.dot = QLabel("")
        self.dot.setFixedSize(8, 8)
        row.addStretch(1)
        row.addWidget(self.dot)
        self.status = label("待处理", 11, QFont.Weight.DemiBold, INK3)
        row.addWidget(self.status)
        right.addLayout(row)
        lay.addLayout(right)
        self._set_theme("idle")

    def _set_theme(self, state):
        color, tint, _ = STATE_STYLE[state]
        self.badge.setStyleSheet(
            "QLabel{background:%s;color:%s;border-radius:17px;}" % (tint, color))
        self.dot.setStyleSheet("QLabel{background:%s;border-radius:4px;}" % color)
        self.status.setStyleSheet("QLabel{color:%s;background:transparent;}" % color)

    def set_data(self, layer, instant=False):
        state = layer["state"]
        self._set_theme(state)
        self.status.setText(layer["badge"])
        fields = layer.get("fields", [])
        idx = int(layer["id"][1]) - 1
        picks = KEY_FIELDS[idx] if 0 <= idx < len(KEY_FIELDS) else (0, 1)
        parts = []
        for i in picks:
            if i < len(fields):
                k, v = fields[i]
                text = str(v)
                if len(text) > 26:
                    text = text[:24] + "…"
                parts.append("%s %s" % (k, text))
        self.fields.setText("   ·   ".join(parts) or "-")
        if self._anim is not None:
            self._anim.stop()
        if instant:
            self._opacity.setOpacity(1.0)
            return
        self._anim = QPropertyAnimation(self._opacity, b"opacity")
        self._anim.setDuration(340)
        self._anim.setStartValue(0.5)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.start()

    def reset(self):
        if self._anim is not None:
            self._anim.stop()
        self._opacity.setOpacity(0.5)
        self._set_theme("idle")
        self.status.setText("待处理")
        self.fields.setText("等待刷卡")


class LogRow(QFrame):
    """一条极简联动记录。"""

    def __init__(self, row, parent=None):
        super(LogRow, self).__init__(parent)
        self.setFixedHeight(30)
        self.setStyleSheet("QFrame{background:%s;border-radius:9px;}" % BLOCK_SOFT)
        ts, tag, uid, decision, trust, blocked, reason = row
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(14)
        lay.addWidget(label(ts, 10, QFont.Weight.Normal, INK3))
        lay.addWidget(label(tag, 11, QFont.Weight.DemiBold))
        lay.addWidget(label("UID %s" % uid, 10, QFont.Weight.Normal, INK3))
        lay.addStretch(1)
        color = GREEN if decision == "OPEN" else RED
        dot = QLabel("")
        dot.setFixedSize(7, 7)
        dot.setStyleSheet("QLabel{background:%s;border-radius:4px;}" % color)
        lay.addWidget(dot)
        lay.addWidget(label(decision, 11, QFont.Weight.DemiBold, color))
        lay.addWidget(label("信任 %s" % trust, 10, QFont.Weight.Normal, INK2))
        lay.addWidget(label("判定 %s" % blocked, 10, QFont.Weight.Normal, INK3))
        self.setToolTip(reason)


# ---------------------------------------------------------------- 弹窗

class DetailDialog(QDialog):
    """「查看逐层报文」：把本次真实返回的完整字段摊开，便于答辩核对。"""

    def __init__(self, view, parent=None):
        super(DetailDialog, self).__init__(parent)
        self.setWindowTitle("本次联动完整报文")
        self.resize(760, 580)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(12)
        lay.addWidget(label("本次联动完整报文", 20, QFont.Weight.DemiBold))
        lay.addWidget(label("数据来自 main.AccessSystem.swipe()，经 127.0.0.1:8883 真实 mTLS 通道上送",
                            11, QFont.Weight.Normal, INK2))
        text = QTextEdit()
        text.setReadOnly(True)
        payload = {
            "场景": view.get("label", ""),
            "会话序号": view.get("seq"),
            "耗时_ms": view.get("elapsed_ms"),
            "决策": view.get("decision"),
            "判定层": view.get("blocked_by"),
            "联动依据": view.get("reason"),
            "信任": view.get("trust"),
            "TLS": view.get("tls"),
            "逐层报文": [
                {"层": l["id"], "名称": l["name"], "状态": l["state"],
                 "字段": dict(l["fields"]), "原始": l["raw"]}
                for l in view.get("layers", [])
            ],
        }
        text.setPlainText(json.dumps(payload, ensure_ascii=False, indent=2))
        lay.addWidget(text, 1)
        btn = QPushButton("关闭")
        btn.setObjectName("primary")
        btn.setFixedWidth(110)
        btn.clicked.connect(self.accept)
        br = QHBoxLayout()
        br.addStretch(1)
        br.addWidget(btn)
        lay.addLayout(br)


class CustomDialog(QDialog):
    """自定义刷卡：主界面保持简洁，输入放进这个圆角面板。"""

    def __init__(self, cards, doors, parent=None):
        super(CustomDialog, self).__init__(parent)
        self.setWindowTitle("自定义刷卡")
        self.resize(440, 300)
        self.body = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(30, 26, 30, 24)
        lay.setSpacing(14)
        lay.addWidget(label("自定义刷卡", 20, QFont.Weight.DemiBold))
        lay.addWidget(label("参数会原样传给 AccessSystem.swipe()", 11,
                            QFont.Weight.Normal, INK2))
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        self.card = QComboBox()
        self.card.addItem("手动输入 UID", "")
        for c in cards:
            self.card.addItem("%s · %s · %s" % (c["owner"], c["role"], c["status"]),
                              c["uid"])
        self.uid = QLineEdit()
        self.door = QComboBox()
        for d in doors:
            self.door.addItem(d, d)
        self.attack = QComboBox()
        for text, key in (("无（正常刷卡）", "none"),
                          ("重放攻击（复用旧 nonce）", "replay"),
                          ("中间人篡改载荷", "tamper"),
                          ("卡片未靠近", "absent")):
            self.attack.addItem(text, key)
        form.addRow("持卡人", self.card)
        form.addRow("卡片 UID", self.uid)
        form.addRow("受控门", self.door)
        form.addRow("攻击方式", self.attack)
        lay.addLayout(form)
        self.card.currentIndexChanged.connect(self._on_card)
        self.card.setCurrentIndex(3)
        lay.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("刷卡")
        ok.setObjectName("primary")
        ok.clicked.connect(self._accept)
        row.addWidget(cancel)
        row.addWidget(ok)
        lay.addLayout(row)

    def _on_card(self, index):
        uid = self.card.itemData(index)
        if uid:
            self.uid.setText(uid)

    def _accept(self):
        uid = self.uid.text().strip()
        if not uid:
            self.uid.setPlaceholderText("请填写卡片 UID")
            return
        self.body = {"uid": uid, "door_id": self.door.currentData(),
                     "attack": self.attack.currentData()}
        self.accept()


# ---------------------------------------------------------------- 用户与权限

class ManagePage(QWidget):
    """用户与权限：左侧真实数据表，右侧输入框表单，直接读写远程 MySQL。"""

    CARD_COLS = ["卡号 UID", "持卡人", "身份", "可进门", "允许时段", "有效期", "状态"]
    POLICY_COLS = ["角色", "可进门", "允许时段", "最低信任"]

    def __init__(self, parent=None):
        super(ManagePage, self).__init__(parent)
        self._build()
        self.refresh()

    # ------------------------------------------------------------ 版式
    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(76, 18, 76, 16)
        lay.setSpacing(9)
        lay.addWidget(label("用户与权限", 30, QFont.Weight.Light, INK))
        lay.addWidget(label("身份、可进入的门、允许时段与有效期，保存后立即作用于四层联动判定",
                            12, QFont.Weight.Normal, INK2))
        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.db_chip = label("", 11, QFont.Weight.DemiBold, GREEN)
        bar.addWidget(self.db_chip)
        bar.addStretch(1)
        for text, slot in (("刷新", self.refresh), ("重连远程库", self._reconnect)):
            b = QPushButton(text)
            b.setObjectName("pill")
            b.clicked.connect(slot)
            bar.addWidget(b)
        lay.addLayout(bar)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._cards_tab(), "用户卡片")
        self.tabs.addTab(self._policy_tab(), "角色权限")
        lay.addWidget(self.tabs, 1)
        self.hint = label("点表格里的任意一行可以带到右侧修改", 10, QFont.Weight.Normal, INK3)
        lay.addWidget(self.hint)

    @staticmethod
    def _table(cols):
        t = QTableWidget(0, len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        t.verticalHeader().setVisible(False)
        hh = t.horizontalHeader()
        for i in range(len(cols) - 1):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(len(cols) - 1, QHeaderView.ResizeMode.Stretch)
        t.setMinimumHeight(330)
        return t

    @staticmethod
    def _form(title):
        card = QFrame()
        card.setFixedWidth(386)
        card.setStyleSheet("QFrame{background:%s;border-radius:16px;}" % BLOCK)
        f = QFormLayout(card)
        f.setContentsMargins(20, 16, 20, 14)
        f.setSpacing(8)
        f.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        head = label(title, 15, QFont.Weight.DemiBold)
        f.addRow(head)
        return card, f

    @staticmethod
    def _buttons(f, items):
        wrap = QWidget()
        h = QHBoxLayout(wrap)
        h.setContentsMargins(0, 6, 0, 0)
        h.setSpacing(8)
        for text, slot, primary in items:
            b = QPushButton(text)
            b.setObjectName("primary" if primary else "secondary")
            b.clicked.connect(slot)
            h.addWidget(b)
        f.addRow(wrap)

    # ------------------------------------------------------------ 用户卡片页
    def _cards_tab(self):
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 12, 0, 0)
        row.setSpacing(20)
        self.card_table = self._table(self.CARD_COLS)
        self.card_table.itemSelectionChanged.connect(self._on_card_selected)
        row.addWidget(self.card_table, 1)

        card, f = self._form("编辑用户")
        self.c_uid = QLineEdit()
        self.c_uid.setPlaceholderText("输入卡号，如 A1B2C3D4E5F60003")
        self.c_owner = QLineEdit()
        self.c_owner.setPlaceholderText("持卡人姓名")
        self.c_role = QComboBox()
        self.c_role.setEditable(True)
        self.c_status = QComboBox()
        self.c_status.addItem("正常 active", "active")
        self.c_status.addItem("注销 revoked", "revoked")
        self.c_from = QDateEdit()
        self.c_from.setCalendarPopup(True)
        self.c_from.setDisplayFormat("yyyy-MM-dd")
        self.c_until = QDateEdit()
        self.c_until.setCalendarPopup(True)
        self.c_until.setDisplayFormat("yyyy-MM-dd")
        self.c_doors = QLineEdit()
        self.c_doors.setPlaceholderText("留空跟随角色，如 D01,D02")
        self.c_hours = QLineEdit()
        self.c_hours.setPlaceholderText("留空跟随角色，如 7,22")
        self.c_trust = QLineEdit()
        self.c_trust.setPlaceholderText("留空跟随角色，如 0.55")
        self.c_seed = QLineEdit()
        seed_wrap = QWidget()
        sh = QHBoxLayout(seed_wrap)
        sh.setContentsMargins(0, 0, 0, 0)
        sh.setSpacing(6)
        rnd = QPushButton("随机")
        rnd.setObjectName("pill")
        rnd.setFixedWidth(62)
        rnd.clicked.connect(lambda: self.c_seed.setText(repository.new_seed()))
        sh.addWidget(self.c_seed, 1)
        sh.addWidget(rnd)
        f.addRow("卡号 UID", self.c_uid)
        f.addRow("持卡人", self.c_owner)
        f.addRow("身份", self.c_role)
        f.addRow("状态", self.c_status)
        f.addRow("生效日期", self.c_from)
        f.addRow("到期日期", self.c_until)
        f.addRow("可进门", self.c_doors)
        f.addRow("允许时段", self.c_hours)
        f.addRow("最低信任", self.c_trust)
        f.addRow("种子 seed", seed_wrap)
        self._buttons(f, [("新增", self._new_card, False),
                          ("保存", self._save_card, True),
                          ("删除", self._del_card, False)])
        row.addWidget(card)
        return w

    # ------------------------------------------------------------ 角色权限页
    def _policy_tab(self):
        w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 12, 0, 0)
        row.setSpacing(20)
        self.policy_table = self._table(self.POLICY_COLS)
        self.policy_table.itemSelectionChanged.connect(self._on_policy_selected)
        row.addWidget(self.policy_table, 1)

        card, f = self._form("编辑角色权限")
        self.p_role = QLineEdit()
        self.p_role.setPlaceholderText("角色名，如 student")
        self.p_doors = QLineEdit()
        self.p_doors.setPlaceholderText("如 D01,D02")
        self.p_hours = QLineEdit()
        self.p_hours.setPlaceholderText("如 6,23")
        self.p_trust = QLineEdit()
        self.p_trust.setPlaceholderText("如 0.55")
        f.addRow("角色", self.p_role)
        f.addRow("可进门", self.p_doors)
        f.addRow("允许时段", self.p_hours)
        f.addRow("最低信任", self.p_trust)
        f.addRow(label("留空的字段在用户卡片上按这里的角色默认值判定", 10,
                       QFont.Weight.Normal, INK3))
        self._buttons(f, [("新增", self._new_policy, False),
                          ("保存", self._save_policy, True),
                          ("删除", self._del_policy, False)])
        row.addWidget(card)
        return w

    # ------------------------------------------------------------ 数据刷新
    def refresh(self):
        st = repository.status()
        if st["remote"]:
            txt = ("● 远程 MySQL  %s / %s  ·  %d 张卡  %d 条策略"
                   % (st["host"], st["database"], st["cards"], st["policies"]))
            color = GREEN
        else:
            txt = "● 本地回退库  ·  远程不可达  ·  %d 张卡" % st["cards"]
            color = ORANGE
        self.db_chip.setText(txt)
        self.db_chip.setStyleSheet("QLabel{color:%s;background:transparent;}" % color)
        self._fill_cards()
        self._fill_policies()
        roles = sorted(repository.all_policies().keys())
        self.c_role.clear()
        self.c_role.addItems(roles)

    def select_first(self):
        """截图或首次进入时选中第一行，把真实数据带到右侧表单。"""
        if self.card_table.rowCount() > 0:
            self.card_table.selectRow(0)

    def _fill_cards(self):
        policies = repository.all_policies()
        rows = []
        for c in repository.all_cards().values():
            p = policies.get(c["role"], {})
            doors = c["doors"] or p.get("doors", [])
            if c["hour_start"] is not None and c["hour_end"] is not None:
                hours = "%d-%d" % (c["hour_start"], c["hour_end"])
            else:
                hours = "%d-%d" % tuple(p.get("allow_hours", [0, 23]))
            rows.append([c["uid"], c["owner"], c["role"], ",".join(doors), hours,
                         "%s ~ %s" % (c["valid_from"], c["valid_until"]),
                         "正常" if c["status"] == "active" else "注销"])
        self.card_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.card_table.setItem(i, j, QTableWidgetItem(str(v)))

    def _fill_policies(self):
        rows = []
        for p in repository.all_policies().values():
            lo, hi = p["allow_hours"]
            rows.append([p["role"], ",".join(p["doors"]), "%d-%d" % (lo, hi),
                         "%.2f" % p["min_trust"]])
        self.policy_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.policy_table.setItem(i, j, QTableWidgetItem(str(v)))

    # ------------------------------------------------------------ 选中回填
    def _on_card_selected(self):
        sel = self.card_table.selectionModel().selectedRows()
        if not sel:
            return
        uid = self.card_table.item(sel[0].row(), 0).text()
        c = repository.card(uid)
        if not c:
            return
        self.c_uid.setText(c["uid"])
        self.c_owner.setText(c["owner"])
        self.c_role.setCurrentText(c["role"])
        idx = self.c_status.findData(c["status"])
        self.c_status.setCurrentIndex(max(idx, 0))
        self.c_from.setDate(QDate.fromString(c["valid_from"], "yyyy-MM-dd"))
        self.c_until.setDate(QDate.fromString(c["valid_until"], "yyyy-MM-dd"))
        self.c_doors.setText(",".join(c["doors"]))
        self.c_hours.setText("" if c["hour_start"] is None
                             else "%d,%d" % (c["hour_start"], c["hour_end"]))
        self.c_trust.setText("" if c["min_trust"] is None else "%.2f" % c["min_trust"])
        self.c_seed.setText(c["seed"])
        self.hint.setText("已载入 %s，改完点保存" % uid)

    def _on_policy_selected(self):
        sel = self.policy_table.selectionModel().selectedRows()
        if not sel:
            return
        role = self.policy_table.item(sel[0].row(), 0).text()
        p = repository.policy(role)
        if not p:
            return
        lo, hi = p["allow_hours"]
        self.p_role.setText(p["role"])
        self.p_doors.setText(",".join(p["doors"]))
        self.p_hours.setText("%d,%d" % (lo, hi))
        self.p_trust.setText("%.2f" % p["min_trust"])
        self.hint.setText("已载入角色 %s，改完点保存" % role)

    # ------------------------------------------------------------ 用户增删改
    def _new_card(self):
        for w in (self.c_uid, self.c_owner, self.c_doors, self.c_hours, self.c_trust):
            w.clear()
        self.c_role.setCurrentIndex(max(self.c_role.findText("student"), 0))
        self.c_status.setCurrentIndex(0)
        self.c_from.setDate(QDate(2026, 1, 1))
        self.c_until.setDate(QDate(2035, 12, 31))
        self.c_seed.setText(repository.new_seed())
        self.card_table.clearSelection()
        self.hint.setText("填好卡号和身份后点保存，会写入远程 MySQL")
        self.c_uid.setFocus()

    @staticmethod
    def _num(text):
        try:
            return int(text.strip())
        except (ValueError, AttributeError):
            return None

    @classmethod
    def _flt(cls, text):
        try:
            return float(text.strip())
        except (ValueError, AttributeError):
            return None

    def _save_card(self):
        uid = self.c_uid.text().strip()
        if not uid:
            self.hint.setText("卡号不能为空")
            return
        seed = self.c_seed.text().strip() or repository.new_seed()
        try:
            bytes.fromhex(seed)
        except ValueError:
            self.c_seed.setText(repository.new_seed())
            self.hint.setText("种子要偶数位十六进制，已自动换成随机值，再点一次保存")
            return
        hs = he = None
        if self.c_hours.text().strip():
            parts = [self._num(x) for x in self.c_hours.text().split(",")]
            if len(parts) != 2 or None in parts:
                self.hint.setText("时段要写成 起,止 例如 7,22")
                return
            hs, he = parts
        trust = self._flt(self.c_trust.text())
        if self.c_trust.text().strip() and trust is None:
            self.hint.setText("最低信任要填数字，例如 0.55")
            return
        rec = dict(
            uid=uid, owner=self.c_owner.text().strip(),
            role=self.c_role.currentText().strip() or "student",
            status=self.c_status.currentData(), seed=seed,
            valid_from=self.c_from.date().toString("yyyy-MM-dd"),
            valid_until=self.c_until.date().toString("yyyy-MM-dd"),
            doors=[x.strip() for x in self.c_doors.text().split(",") if x.strip()],
            hour_start=hs, hour_end=he, min_trust=trust,
        )
        try:
            repository.save_card(rec)
        except Exception as e:
            self.hint.setText("保存失败：%s" % e)
            return
        self.hint.setText("已保存 %s 到远程 MySQL，四层链路立即生效" % uid)
        self.refresh()

    def _del_card(self):
        uid = self.c_uid.text().strip()
        if not uid:
            return
        repository.delete_card(uid)
        self.hint.setText("已删除 %s" % uid)
        self._new_card()
        self.refresh()

    # ------------------------------------------------------------ 策略增删改
    def _new_policy(self):
        for w in (self.p_role, self.p_doors, self.p_hours, self.p_trust):
            w.clear()
        self.policy_table.clearSelection()
        self.hint.setText("填好角色名和权限后点保存")
        self.p_role.setFocus()

    def _save_policy(self):
        role = self.p_role.text().strip()
        if not role:
            self.hint.setText("角色名不能为空")
            return
        parts = [self._num(x) for x in self.p_hours.text().split(",")]
        if len(parts) != 2 or None in parts:
            self.hint.setText("时段要写成 起,止 例如 0,23")
            return
        trust = self._flt(self.p_trust.text())
        if trust is None:
            self.hint.setText("最低信任要填数字，例如 0.55")
            return
        try:
            repository.save_policy(dict(
                role=role,
                doors=[x.strip() for x in self.p_doors.text().split(",") if x.strip()],
                allow_hours=[parts[0], parts[1]], min_trust=trust))
        except Exception as e:
            self.hint.setText("保存失败：%s" % e)
            return
        self.hint.setText("已保存角色 %s 的默认权限" % role)
        self.refresh()

    def _del_policy(self):
        role = self.p_role.text().strip()
        if not role:
            return
        repository.delete_policy(role)
        self.hint.setText("已删除角色 %s" % role)
        self._new_policy()
        self.refresh()

    def _reconnect(self):
        st = repository.retry_mysql()
        self.hint.setText("已重连远程库并回迁数据" if st["remote"]
                          else "远程库仍不可达：" + (st["error"] or "")[:70])
        self.refresh()


# ---------------------------------------------------------------- 后台线程

class SwipeWorker(QThread):
    ok = Signal(dict)
    fail = Signal(str)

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
        self.anim_step = 0 if self.instant else 135
        self.anim_base = 0 if self.instant else 80
        self._workers = []
        self._busy = False
        self._log_rows = []
        self._active_case = None
        self._last_view = None
        self._drag_offset = None
        self._queue = []
        self._auto_queue = []
        self._auto_label = ""
        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._auto_tick)

        self._zoom = float(getattr(args, "zoom", 1.0) or 1.0)
        self._is_fullscreen = False

        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setWindowTitle("门禁 OS · 四层联动安全门禁系统")
        self.resize(1440, 1040)
        self.setMinimumSize(1180, 820)
        self.setStyleSheet(APP_QSS)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())
        root.addWidget(self._build_content(), 1)
        root.addWidget(self._build_footer())

        self._fill_controls()
        self._reset_view()
        self._switch_page(0)
        self._register_shortcuts()
        self._restore_state()
        self.zoom_label.setText("%d%%" % round(self._zoom * 100))

        if getattr(args, "fullscreen", False):
            QTimer.singleShot(120, self._toggle_fullscreen)

        if getattr(args, "page", "demo") == "manage":
            QTimer.singleShot(150, lambda: (self._switch_page(1),
                                            self.manage_page.select_first()))
            if self.shot_path:
                QTimer.singleShot(900, self._do_shot)
            return

        seq = [x.strip() for x in (args.pre or "").split(",") if x.strip()]
        if args.case:
            seq.append(args.case)
        if getattr(args, "uid", ""):
            body = {"uid": args.uid, "door_id": getattr(args, "door", "") or "D01",
                    "attack": getattr(args, "attack", "") or "none"}
            self.uid_input.setText(body["uid"])
            self.door_input.setText(body["door_id"])
            seq.append(body)
        if seq:
            self._queue = seq
            QTimer.singleShot(180, self._queue_tick)

    # ------------------------------------------------------------ 缩放与全屏
    def _apply_zoom(self, z):
        """改变 Qt 高 DPI 缩放因子：保存现场后重启进程，整体等比放大或缩小。"""
        z = max(ZOOM_MIN, min(ZOOM_MAX, round(float(z), 2)))
        if abs(z - self._zoom) < 1e-6:
            return
        self._save_ui_state(z)
        self._restart(z)

    def _zoom_in(self):
        self._apply_zoom(self._zoom + ZOOM_STEP)

    def _zoom_out(self):
        self._apply_zoom(self._zoom - ZOOM_STEP)

    def _zoom_reset(self):
        self._apply_zoom(1.0)

    def _save_ui_state(self, z):
        """重启前保存输入框、当前页与联动日志，重启后原样恢复。"""
        try:
            os.makedirs(os.path.dirname(UI_STATE_FILE), exist_ok=True)
            with open(UI_STATE_FILE, "w", encoding="utf-8") as f:
                json.dump({
                    "zoom": z,
                    "page": self.stack.currentIndex(),
                    "uid": self.uid_input.text(),
                    "door": self.door_input.text(),
                    "log_rows": [list(r) for r in self._log_rows],
                    "fullscreen": self._is_fullscreen,
                }, f, ensure_ascii=False)
        except Exception:
            pass

    def _restore_state(self):
        if not getattr(self.args, "restore", False):
            return
        try:
            with open(UI_STATE_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            self._log_rows = [tuple(r) for r in st.get("log_rows", [])]
            self.uid_input.setText(st.get("uid", ""))
            self.door_input.setText(st.get("door", "D01"))
            self._switch_page(int(st.get("page", 0)))
            self._reset_view()
            self._refresh_logs()
            if st.get("fullscreen"):
                QTimer.singleShot(150, self._toggle_fullscreen)
        except Exception:
            pass

    def _restart(self, z):
        """先释放 8883 端口与 TLS 资源，再拉起新进程并退出当前进程。"""
        try:
            self._auto_timer.stop()
            for w in list(self._workers):
                w.wait(1200)
            if getattr(vd, "_system", None) is not None:
                vd._system.close()
        except Exception:
            pass
        script = os.path.abspath(__file__)
        QProcess.startDetached(
            sys.executable, [script, "--zoom", str(z), "--restore"])
        QApplication.quit()

    def _toggle_fullscreen(self):
        if self._is_fullscreen:
            self._is_fullscreen = False
            self.showNormal()
            self.full_btn.setText("全屏")
        else:
            self._is_fullscreen = True
            self.showFullScreen()
            self.full_btn.setText("还原")

    def _exit_fullscreen(self):
        if self._is_fullscreen:
            self._toggle_fullscreen()

    def _register_shortcuts(self):
        QShortcut(QKeySequence("F11"), self, self._toggle_fullscreen)
        QShortcut(QKeySequence("Esc"), self, self._exit_fullscreen)
        QShortcut(QKeySequence("Ctrl++"), self, self._zoom_in)
        QShortcut(QKeySequence("Ctrl+="), self, self._zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self, self._zoom_out)
        QShortcut(QKeySequence("Ctrl+0"), self, self._zoom_reset)

    def wheelEvent(self, event):
        # Ctrl + 滚轮缩放
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            dy = event.angleDelta().y()
            if dy:
                self._apply_zoom(self._zoom + (ZOOM_STEP if dy > 0 else -ZOOM_STEP))
            event.accept()
            return
        super(MainWindow, self).wheelEvent(event)

    # ------------------------------------------------------------ 页面与数据源
    def _switch_page(self, idx):
        self.stack.setCurrentIndex(idx)
        for i, b in enumerate(self.nav_btns):
            b.setStyleSheet(
                "QPushButton{border:none;background:transparent;padding:6px 8px;font-size:11px;"
                "color:%s;font-weight:%s;}" % (INK if i == idx else INK3,
                                               700 if i == idx else 400))
        self._refresh_db_status()
        if idx == 1:
            self.manage_page.refresh()

    def _refresh_db_status(self):
        st = repository.status()
        if st["remote"]:
            txt = "● 远程 MySQL  %s" % st["database"]
            color = GREEN
        else:
            txt = "● 本地回退库"
            color = ORANGE
        self.db_label.setText(txt)
        self.db_label.setStyleSheet("QLabel{color:%s;background:transparent;}" % color)

    # ------------------------------------------------------------ 顶部导航
    def _build_topbar(self):
        bar = QFrame()
        bar.setFixedHeight(54)
        bar.setStyleSheet("QFrame{background:%s;}" % BG)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(26, 0, 20, 0)
        lay.setSpacing(10)

        logo = QLabel("")
        logo.setFixedSize(22, 22)
        logo.setStyleSheet(
            "QLabel{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            "stop:0 #0071e3,stop:1 #5ac8fa);border-radius:6px;}")
        lay.addWidget(logo)
        lay.addWidget(label("门禁 OS", 13, QFont.Weight.DemiBold))
        lay.addSpacing(16)
        self.nav_btns = []
        for i, text in enumerate(("联动演示", "用户与权限")):
            b = QPushButton(text)
            b.setObjectName("link")
            b.clicked.connect(lambda checked=False, idx=i: self._switch_page(idx))
            lay.addWidget(b)
            self.nav_btns.append(b)

        # 缩放与全屏：顶栏保持原生尺寸，只缩放下方内容区
        lay.addSpacing(18)
        zstyle = ("QPushButton{border:1px solid #d2d2d7;background:#ffffff;"
                  "border-radius:13px;font-size:11px;color:%s;padding:0;}"
                  "QPushButton:hover{border-color:%s;color:%s;}"
                  % (INK, BLUE, BLUE))
        self.zoom_out_btn = QPushButton("−")
        self.zoom_out_btn.setFixedSize(26, 26)
        self.zoom_out_btn.setStyleSheet(zstyle)
        self.zoom_out_btn.setToolTip("缩小界面  Ctrl+- 或 Ctrl+滚轮下滚")
        self.zoom_out_btn.clicked.connect(self._zoom_out)
        lay.addWidget(self.zoom_out_btn)
        self.zoom_label = QPushButton("100%")
        self.zoom_label.setFixedSize(48, 26)
        self.zoom_label.setStyleSheet(zstyle)
        self.zoom_label.setToolTip("点击恢复 100%  Ctrl+0")
        self.zoom_label.clicked.connect(self._zoom_reset)
        lay.addWidget(self.zoom_label)
        self.zoom_in_btn = QPushButton("+")
        self.zoom_in_btn.setFixedSize(26, 26)
        self.zoom_in_btn.setStyleSheet(zstyle)
        self.zoom_in_btn.setToolTip("放大界面  Ctrl++ 或 Ctrl+滚轮上滚")
        self.zoom_in_btn.clicked.connect(self._zoom_in)
        lay.addWidget(self.zoom_in_btn)
        lay.addSpacing(6)
        self.full_btn = QPushButton("全屏")
        self.full_btn.setFixedSize(46, 26)
        self.full_btn.setStyleSheet(zstyle)
        self.full_btn.setToolTip("全屏投屏  F11，退出 Esc")
        self.full_btn.clicked.connect(self._toggle_fullscreen)
        lay.addWidget(self.full_btn)

        lay.addStretch(1)
        self.db_label = label("", 10, QFont.Weight.Normal, INK2)
        lay.addWidget(self.db_label)
        lay.addSpacing(12)
        dot = QLabel("")
        dot.setFixedSize(7, 7)
        dot.setStyleSheet("QLabel{background:%s;border-radius:4px;}" % GREEN)
        lay.addWidget(dot)
        tls = vd._tls_meta()
        self.conn_label = label(
            "系统在线 · %s · %s" % (tls.get("version", "-"), tls.get("mode", "-")),
            10, QFont.Weight.Normal, INK2)
        lay.addWidget(self.conn_label)
        lay.addSpacing(12)
        for text, slot in (("−", self.showMinimized), ("×", self.close)):
            b = QPushButton(text)
            b.setObjectName("winBtn")
            b.setFixedSize(24, 24)
            b.clicked.connect(slot)
            lay.addWidget(b)

        wrap = QFrame()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)
        wl.addWidget(bar)
        wl.addWidget(hline())
        return wrap

    # ------------------------------------------------------------ 主体
    def _build_content(self):
        self.stack = QStackedWidget()
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(76, 16, 76, 12)
        lay.setSpacing(0)
        lay.addWidget(self._build_hero())
        lay.addSpacing(12)
        lay.addWidget(self._build_stage(), 1)
        lay.addSpacing(16)
        lay.addWidget(self._build_scenes())
        lay.addSpacing(14)
        lay.addWidget(self._build_logs())
        self.stack.addWidget(page)
        self.manage_page = ManagePage()
        self.stack.addWidget(self.manage_page)
        return self.stack

    def _build_hero(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 16, 0, 14)
        lay.setSpacing(9)
        lay.addWidget(label("安全，贯穿每一层。", 36, QFont.Weight.Light, INK,
                            Qt.AlignmentFlag.AlignCenter))
        lay.addWidget(label(
            "四层联动门禁系统  ·  L1 感知接入 → L2 安全传输 → L3 分析评估 → L4 授权决策",
            13, QFont.Weight.Normal, INK2, Qt.AlignmentFlag.AlignCenter))
        # 手动刷卡输入区：卡号与门号都由使用者输入，不再依赖预设模拟数据
        form = QHBoxLayout()
        form.setSpacing(10)
        form.addStretch(1)
        self.uid_input = QLineEdit()
        self.uid_input.setPlaceholderText("输入卡片 UID，如 A1B2C3D4E5F60003")
        self.uid_input.setFixedWidth(330)
        self.uid_input.returnPressed.connect(self._do_manual_swipe)
        self.door_input = QLineEdit()
        self.door_input.setPlaceholderText("门号")
        self.door_input.setFixedWidth(110)
        self.door_input.setText("D01")
        self.attack_input = QComboBox()
        for text, key in (("正常刷卡", "none"), ("重放攻击", "replay"),
                          ("篡改载荷", "tamper"), ("卡片未靠近", "absent")):
            self.attack_input.addItem(text, key)
        self.swipe_btn = QPushButton("刷卡")
        self.swipe_btn.setObjectName("primary")
        self.swipe_btn.clicked.connect(self._do_manual_swipe)
        for wdg in (self.uid_input, self.door_input, self.attack_input, self.swipe_btn):
            form.addWidget(wdg)
        form.addStretch(1)
        lay.addLayout(form)
        return w

    def _build_stage(self):
        row = QHBoxLayout()
        row.setSpacing(26)

        # 左：门禁产品图 + 决策 + 信任
        left = QWidget()
        left.setFixedWidth(452)
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(10)
        self.door = AppleDoor()
        lv.addWidget(self.door, 1)
        lv.addSpacing(6)
        self.decision = label("等待刷卡", 30, QFont.Weight.Light, INK3,
                              Qt.AlignmentFlag.AlignCenter)
        self.decision.setFixedHeight(46)
        lv.addWidget(self.decision)
        self.summary = label("选择上方场景，开始一次真实刷卡", 11,
                             QFont.Weight.Normal, INK2,
                             Qt.AlignmentFlag.AlignCenter)
        lv.addWidget(self.summary)
        self.trust = TrustMeter()
        lv.addWidget(self.trust)
        row.addWidget(left)

        # 右：四层链路
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label("联动链路", 16, QFont.Weight.DemiBold))
        head.addStretch(1)
        self.elapsed = label("本次耗时 —", 10, QFont.Weight.Normal, INK3)
        head.addWidget(self.elapsed)
        self.detail_btn = QPushButton("查看逐层报文  ›")
        self.detail_btn.setObjectName("link")
        self.detail_btn.setEnabled(False)
        self.detail_btn.clicked.connect(self._show_detail)
        head.addWidget(self.detail_btn)
        rv.addLayout(head)

        specs = [(1, "感知接入层", "RFID 采集 · 挑战应答"),
                 (2, "数据传输层", "MQTT · HMAC · mTLS"),
                 (3, "数据分析层", "摘要校验 · 动态信任"),
                 (4, "应用决策层", "PKI · RBAC · 阈值")]
        self.tiles = []
        for idx, name, tech in specs:
            tile = LayerTile(idx, name, tech)
            rv.addWidget(tile)
            self.tiles.append(tile)
        rv.addStretch(1)
        row.addWidget(right, 1)
        row.setContentsMargins(0, 0, 0, 0)

        wrap = QWidget()
        wrap.setLayout(row)
        return wrap

    def _build_scenes(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.addWidget(label("快捷场景", 16, QFont.Weight.DemiBold))
        head.addSpacing(10)
        head.addWidget(label("与报告表 5-2 的 TC01~TC08 一一对应", 10,
                             QFont.Weight.Normal, INK3))
        head.addStretch(1)
        self.auto_btn = QPushButton("开始演示 8 个场景")
        self.auto_btn.setObjectName("link")
        self.auto_btn.clicked.connect(self._toggle_auto)
        self.chain_btn = QPushButton("连续重放联动")
        self.chain_btn.setObjectName("link")
        self.chain_btn.clicked.connect(self._run_replay_chain)
        reset = QPushButton("重置会话")
        reset.setObjectName("link")
        reset.clicked.connect(self._reset_all)
        for b in (self.auto_btn, self.chain_btn, reset):
            head.addWidget(b)
        lay.addLayout(head)

        pills = QHBoxLayout()
        pills.setSpacing(8)
        self.pills = {}
        for c in vd.CASES:
            b = QPushButton("%s  %s" % (c["id"], CASE_LABEL.get(c["id"], "")))
            b.setObjectName("pill")
            b.setMinimumWidth(140)
            b.setToolTip("%s｜%s｜期望 %s" % (c["id"], c["desc"], c["expected"]))
            b.clicked.connect(lambda checked=False, cid=c["id"]: self._run_case(cid))
            pills.addWidget(b)
            self.pills[c["id"]] = b
        pills.addStretch(1)
        lay.addLayout(pills)
        return w

    def _build_logs(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(9)
        head = QHBoxLayout()
        head.addWidget(label("最近记录", 16, QFont.Weight.DemiBold))
        head.addSpacing(10)
        head.addWidget(label("logs/visual_demo_log.jsonl", 10,
                             QFont.Weight.Normal, INK3))
        head.addStretch(1)
        lay.addLayout(head)
        self.log_box = QVBoxLayout()
        self.log_box.setSpacing(5)
        holder = QWidget()
        holder.setLayout(self.log_box)
        # 固定高度：日志行数变化不挤压上方舞台，放行态与拦截态版式一致
        holder.setFixedHeight(150)
        lay.addWidget(holder)
        return w

    def _build_footer(self):
        wrap = QFrame()
        wrap.setFixedHeight(30)
        wrap.setStyleSheet("QFrame{background:%s;}" % BG)
        lay = QVBoxLayout(wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(hline())
        lay.addWidget(label(
            "数据来源 main.AccessSystem.swipe() 真实返回  ·  演示记录独立落盘  ·  127.0.0.1:8883 mTLS 双向认证",
            9, QFont.Weight.Normal, INK3, Qt.AlignmentFlag.AlignCenter))
        return wrap

    # ------------------------------------------------------------ 数据
    def _fill_controls(self):
        pass  # 用例按钮已在 _build_scenes 中按 vd.CASES 建好

    def _reset_view(self):
        for t in self.tiles:
            t.reset()
        self.door.reset()
        self.trust.reset()
        self.decision.setText("等待刷卡")
        self.decision.setStyleSheet("QLabel{color:%s;background:%s;}" % (INK3, BG))
        self.summary.setText("选择上方场景，开始一次真实刷卡")
        self.elapsed.setText("本次耗时 —")
        self.detail_btn.setEnabled(False)
        self._last_view = None
        self._active_case = None
        self._refresh_pills()
        self._refresh_logs()

    def _reset_all(self):
        self._auto_timer.stop()
        self._auto_queue = []
        self._queue = []
        self.auto_btn.setText("开始演示 8 个场景")
        try:
            vd.reset_session()
        except Exception as e:
            self.summary.setText("重置失败：%s" % e)
            return
        self._log_rows = []
        self._reset_view()

    def _refresh_pills(self):
        for cid, b in self.pills.items():
            if cid == self._active_case:
                b.setObjectName("pillActive")
            else:
                b.setObjectName("pill")
            b.style().unpolish(b)
            b.style().polish(b)

    def _refresh_logs(self):
        while self.log_box.count():
            item = self.log_box.takeAt(0)
            child = item.widget()
            if child is not None:
                child.setParent(None)
        rows = list(reversed(self._log_rows[-5:]))
        if not rows:
            self.log_box.addWidget(label("暂无记录 · 每一次展示都是一次真实四层联动刷卡",
                                         10, QFont.Weight.Normal, INK3))
        else:
            for r in rows:
                self.log_box.addWidget(LogRow(r))
        self.log_box.addStretch(1)

    # ------------------------------------------------------------ 业务
    def _start_swipe(self, body, tag):
        if self._busy:
            return
        self._busy = True
        self.summary.setText("正在执行四层联动…")
        w = SwipeWorker(body)
        self._workers.append(w)
        w.ok.connect(lambda view, t=tag: self._on_result(view, t))
        w.fail.connect(self._on_error)
        w.finished.connect(lambda obj=w: self._drop_worker(obj))
        w.start()

    def _drop_worker(self, obj):
        if obj in self._workers:
            self._workers.remove(obj)

    def _run_case(self, cid):
        # 快捷场景只是替你把卡号填进输入框，走的仍是同一条真实四层链路
        for c in vd.CASES:
            if c["id"] == cid:
                self.uid_input.setText(c["kwargs"].get("uid", ""))
                self.door_input.setText(c["kwargs"].get("door_id", "D01"))
                break
        self._start_swipe({"case_id": cid}, cid)

    def _do_manual_swipe(self):
        uid = self.uid_input.text().strip()
        if not uid:
            self.summary.setText("请先在输入框里填写卡片 UID")
            self.uid_input.setFocus()
            return
        body = {"uid": uid, "door_id": self.door_input.text().strip() or "D01",
                "attack": self.attack_input.currentData()}
        self._start_swipe(body, "手动输入")

    def _open_custom(self):
        cards = vd._cards_meta()
        doors = sorted({d for p in vd._policies_meta() for d in p["doors"]})
        dlg = CustomDialog(cards, doors, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.body:
            self._start_swipe(dlg.body, "自定义")

    def _show_detail(self):
        if self._last_view is None:
            return
        DetailDialog(self._last_view, self).exec()

    def _on_error(self, msg):
        self._busy = False
        self.summary.setText("执行失败：%s" % msg)
        if self.shot_path:
            QTimer.singleShot(200, self.close)

    def _on_result(self, view, tag):
        self._busy = False
        self._last_view = view
        for t in self.tiles:
            t.reset()
        for i, layer in enumerate(view["layers"]):
            QTimer.singleShot(self.anim_base + i * self.anim_step,
                              lambda i=i, layer=layer: self._light(i, layer))
        QTimer.singleShot(self.anim_base + len(view["layers"]) * self.anim_step + 40,
                          lambda: self._show_result(view, tag))

    def _light(self, i, layer):
        if i < len(self.tiles):
            self.tiles[i].set_data(layer, instant=self.instant)

    def _show_result(self, view, tag):
        decision = view["decision"]
        color = GREEN if decision == "OPEN" else RED
        self.decision.setText("已放行" if decision == "OPEN" else "已拒绝")
        self.decision.setStyleSheet("QLabel{color:%s;background:%s;}" % (color, BG))
        self.summary.setText("%s  ·  %s（%s）  ·  判定层 %s" %
                             (view["door_id"], view["holder"], view["role"],
                              view["blocked_by"]))
        self.elapsed.setText("本次耗时 %.1f ms" % view["elapsed_ms"])
        self.detail_btn.setEnabled(True)
        self.trust.set_data(view["trust"])
        self.door.set_result(decision, view["door_id"], instant=self.instant)
        self._active_case = tag if tag in self.pills else None
        self._refresh_pills()

        self._log_rows.append((
            time.strftime("%H:%M:%S"), tag, view["uid"], decision,
            "%.4f" % view["trust"]["after"], view["blocked_by"], view["reason"],
        ))
        if len(self._log_rows) > 40:
            self._log_rows = self._log_rows[-40:]
        self._refresh_logs()

        if self._queue:
            QTimer.singleShot(40 if self.instant else 560, self._queue_tick)
        elif self._auto_queue:
            self._auto_timer.start(1250 if not self.instant else 30)
        elif self.shot_path:
            QTimer.singleShot(450, self._do_shot)

    # ------------------------------------------------------------ 演示队列
    def _queue_tick(self):
        if not self._queue:
            return
        item = self._queue.pop(0)
        if isinstance(item, dict):
            self._start_swipe(item, "手动输入")
        else:
            self._start_swipe({"case_id": item}, item)

    def _toggle_auto(self):
        if self._auto_timer.isActive() or self._auto_queue:
            self._auto_timer.stop()
            self._auto_queue = []
            self.auto_btn.setText("开始演示 8 个场景")
            return
        self._queue = []
        vd.reset_session()
        self._log_rows = []
        self._reset_view()
        self._auto_queue = [c["id"] for c in vd.CASES]
        self._auto_label = "自动演示"
        self.auto_btn.setText("停止演示")
        self._auto_tick()

    def _run_replay_chain(self):
        if self._auto_timer.isActive() or self._auto_queue:
            self._auto_timer.stop()
            self._auto_queue = []
            self.auto_btn.setText("开始演示 8 个场景")
        self._queue = []
        vd.reset_session()
        self._log_rows = []
        self._reset_view()
        self._auto_queue = ["TC04", "TC04", "TC04", "TC01"]
        self._auto_label = "连续重放联动"
        self.auto_btn.setText("停止演示")
        self._auto_tick()

    def _auto_tick(self):
        self._auto_timer.stop()
        if not self._auto_queue:
            self.auto_btn.setText("开始演示 8 个场景")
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

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            gp = (event.globalPosition().toPoint()
                  if hasattr(event, "globalPosition") else event.globalPos())
            if 0 <= gp.y() - self.frameGeometry().top() <= 56:
                self._drag_offset = gp - self.frameGeometry().topLeft()
                event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            gp = (event.globalPosition().toPoint()
                  if hasattr(event, "globalPosition") else event.globalPos())
            self.move(gp - self._drag_offset)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None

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


# ---------------------------------------------------------------- 命令行

def run_list():
    print(json.dumps({"cases": [
        {"id": c["id"], "desc": c["desc"], "kwargs": c["kwargs"],
         "expected": c["expected"], "group": c["group"]}
        for c in vd.CASES]}, ensure_ascii=False, indent=2))
    return 0


def run_verify():
    vd.init_system()
    try:
        vd.reset_session()
        cases = []
        for c in vd.CASES:
            v = vd.run_swipe({"case_id": c["id"]})
            cases.append({
                "id": c["id"], "expected": c["expected"],
                "decision": v["decision"], "blocked_by": v["blocked_by"],
                "trust_after": v["trust"]["after"],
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
        # 输入框手动刷卡：用户、有效期、权限都来自远程 MySQL
        uid = "VERIFY_INPUT_USER"
        manual = []
        try:
            repository.save_card(dict(uid=uid, owner="验证用户", role="teacher",
                                      status="active", valid_from="2020-01-01",
                                      valid_until="2035-12-31"))
            v = vd.run_swipe({"uid": uid, "door_id": "D02", "attack": "none"})
            manual.append({"step": "有效期内自定义 UID", "decision": v["decision"],
                           "expect": "OPEN", "blocked_by": v["blocked_by"]})
            repository.save_card(dict(uid=uid, owner="验证用户", role="teacher",
                                      status="active", valid_from="2020-01-01",
                                      valid_until="2021-01-01"))
            vd.reset_session()
            v = vd.run_swipe({"uid": uid, "door_id": "D02", "attack": "none"})
            manual.append({"step": "已过有效期", "decision": v["decision"],
                           "expect": "DENY", "blocked_by": v["blocked_by"],
                           "reason": v["reason"]})
        finally:
            repository.delete_card(uid)
            vd.reset_session()
        manual_ok = (len(manual) == 2 and manual[0]["decision"] == "OPEN"
                     and manual[1]["decision"] == "DENY")
        report = {
            "python": sys.version.split()[0],
            "gui": "PySide6 " + qVersion(),
            "database": repository.status(),
            "all_cases_passed": all(x["passed"] for x in cases),
            "manual_input_ok": manual_ok,
            "all_passed": all(x["passed"] for x in cases) and manual_ok,
            "cases": cases,
            "trust_chain": chain,
            "manual_input": manual,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["all_passed"] else 1
    finally:
        try:
            vd._system.close()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="四层联动门禁系统 · Apple 风格桌面控制台（PySide6）")
    ap.add_argument("--list", action="store_true", help="列出 TC01~TC08 后退出")
    ap.add_argument("--verify", action="store_true", help="无界面实跑 8 用例与信任联动链")
    ap.add_argument("--pre", default="", help="在 --case 之前依次执行的用例，逗号分隔")
    ap.add_argument("--case", help="启动后自动执行的用例编号")
    ap.add_argument("--shot", help="执行完 --case 后保存窗口截图并退出")
    ap.add_argument("--no-anim", action="store_true", help="关闭动画，直接显示结果")
    ap.add_argument("--page", choices=["demo", "manage"], default="demo",
                    help="启动后显示的主页，manage 可单独截用户与权限页")
    ap.add_argument("--uid", help="手动输入刷卡：卡片 UID（截图用）")
    ap.add_argument("--door", default="D01", help="手动输入刷卡：门号，默认 D01")
    ap.add_argument("--attack", default="none",
                    choices=["none", "replay", "tamper", "absent"],
                    help="手动输入刷卡：攻击方式，默认 none")
    ap.add_argument("--zoom", type=float, default=1.0,
                    help="初始界面缩放倍数，如 1.25（范围 0.8~1.6）")
    ap.add_argument("--fullscreen", action="store_true",
                    help="以全屏模式启动，F11 切换、Esc 退出")
    ap.add_argument("--restore", action="store_true",
                    help="内部使用：从缩放重启中恢复界面现场")
    args = ap.parse_args()
    # QT_SCALE_FACTOR 必须在 QApplication 构造之前设置，Qt 会把整窗口
    # （字体、几何、自绘图）按该因子等比缩放
    args.zoom = max(ZOOM_MIN, min(ZOOM_MAX, float(args.zoom or 1.0)))
    if args.zoom != 1.0:
        os.environ["QT_SCALE_FACTOR"] = str(args.zoom)

    if args.list:
        return run_list()
    if args.verify:
        return run_verify()
    if args.shot and not (args.case or args.uid or args.page == "manage"):
        ap.error("--shot 需要 --case / --uid，或指定 --page manage")

    try:
        import PySide6
    except ImportError:
        print("缺少 PySide6，请先执行： pip install PySide6==6.12.1")
        return 2

    app = QApplication(sys.argv)
    app.setFont(fnt(11))
    app.setStyleSheet(APP_QSS)
    try:
        vd.init_system()
    except Exception:
        traceback.print_exc()
        print("四层系统初始化失败，请确认 certs/ 下证书与 8883 端口可用。")
        return 3
    print("[gui] PySide6 %s / Qt %s · L2 mTLS 已就绪" % (PySide6.__version__, qVersion()))
    db_st = repository.status()
    if not db_st["remote"]:
        db_st = repository.retry_mysql()   # 启动自愈：偶发抖动后重新接回远程库
    print("[db] %s %s · %d 张卡 %d 条策略" % (
        "远程 MySQL" if db_st["remote"] else "本地回退库",
        db_st["host"] if db_st["remote"] else db_st["local_db"],
        db_st["cards"], db_st["policies"]))
    win = MainWindow(args)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
