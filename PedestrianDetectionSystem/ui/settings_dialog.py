# -*- coding: utf-8 -*-

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QGridLayout, QLabel, QSlider, QDialogButtonBox)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont

class SettingsDialog(QDialog):
    def __init__(self, current_settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("参数设置")
        self.setMinimumWidth(450)

        self.current_settings = current_settings.copy()

        # 主布局
        main_layout = QVBoxLayout(self)
        
        # 使用栅格布局
        grid_layout = QGridLayout()

        # --- 置信度设置 ---
        self.conf_label = QLabel(f"置信度阈值: {self.current_settings['conf']:.2f}")
        # --- 关键修改：强制设置文字颜色为黑色 ---
        self.conf_label.setStyleSheet("color: black;") 
        
        self.conf_slider = QSlider(Qt.Horizontal)
        self.conf_slider.setRange(0, 100)
        self.conf_slider.setValue(int(self.current_settings['conf'] * 100))
        self.conf_slider.valueChanged.connect(self.update_conf_label)
        
        grid_layout.addWidget(self.conf_label, 0, 0)
        grid_layout.addWidget(self.conf_slider, 0, 1)

        # --- IOU设置 ---
        self.iou_label = QLabel(f"IOU 阈值: {self.current_settings['iou']:.2f}")
        # --- 关键修改：强制设置文字颜色为黑色 ---
        self.iou_label.setStyleSheet("color: black;")

        self.iou_slider = QSlider(Qt.Horizontal)
        self.iou_slider.setRange(0, 100)
        self.iou_slider.setValue(int(self.current_settings['iou'] * 100))
        self.iou_slider.valueChanged.connect(self.update_iou_label)
        
        grid_layout.addWidget(self.iou_label, 1, 0)
        grid_layout.addWidget(self.iou_slider, 1, 1)

        # 设置列的伸展策略，让滑块占据更多空间
        grid_layout.setColumnStretch(0, 1)
        grid_layout.setColumnStretch(1, 2)

        main_layout.addLayout(grid_layout)

        # OK 和 Cancel 按钮
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        main_layout.addWidget(button_box)

    def update_conf_label(self, value):
        conf = value / 100.0
        self.conf_label.setText(f"置信度阈值: {conf:.2f}")

    def update_iou_label(self, value):
        iou = value / 100.0
        self.iou_label.setText(f"IOU 阈值: {iou:.2f}")

    def get_settings(self):
        return {
            'conf': self.conf_slider.value() / 100.0,
            'iou': self.iou_slider.value() / 100.0
        }

