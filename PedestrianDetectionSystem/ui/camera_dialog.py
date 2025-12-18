# ui/camera_dialog.py

from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, 
                             QPushButton, QHBoxLayout, QLineEdit, QLabel, QGridLayout, QMessageBox)

class CameraDialog(QDialog):
    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db_manager = db_manager
        self.setWindowTitle("摄像头管理")
        self.setMinimumWidth(600)

        layout = QVBoxLayout(self)

        # 表格显示
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(['Camera ID', '名称', '流地址/索引', '位置描述'])
        layout.addWidget(self.table)

        # 输入区域
        grid = QGridLayout()
        grid.addWidget(QLabel("Camera ID:"), 0, 0)
        self.id_edit = QLineEdit()
        grid.addWidget(self.id_edit, 0, 1)

        grid.addWidget(QLabel("名称:"), 1, 0)
        self.name_edit = QLineEdit()
        grid.addWidget(self.name_edit, 1, 1)
        
        grid.addWidget(QLabel("流地址/索引:"), 2, 0)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("例如: 0, 1, video.mp4, rtsp://...")
        grid.addWidget(self.url_edit, 2, 1)

        grid.addWidget(QLabel("位置描述:"), 3, 0)
        self.desc_edit = QLineEdit()
        grid.addWidget(self.desc_edit, 3, 1)
        
        layout.addLayout(grid)

        # 按钮
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("添加摄像头")
        self.add_btn.clicked.connect(self.add_camera)
        btn_layout.addWidget(self.add_btn)
        
        self.close_btn = QPushButton("关闭")
        self.close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self.close_btn)
        
        layout.addLayout(btn_layout)
        
        self.load_cameras()

    def load_cameras(self):
        self.table.setRowCount(0)
        cameras = self.db_manager.get_all_cameras()
        for row_num, cam in enumerate(cameras):
            self.table.insertRow(row_num)
            self.table.setItem(row_num, 0, QTableWidgetItem(cam['camera_id']))
            self.table.setItem(row_num, 1, QTableWidgetItem(cam['name']))
            self.table.setItem(row_num, 2, QTableWidgetItem(cam['stream_url']))
            self.table.setItem(row_num, 3, QTableWidgetItem(cam['location_description']))

    def add_camera(self):
        cam_id = self.id_edit.text().strip()
        name = self.name_edit.text().strip()
        url = self.url_edit.text().strip()
        desc = self.desc_edit.text().strip()

        if not all([cam_id, name, url]):
            QMessageBox.warning(self, "输入错误", "Camera ID, 名称, 和流地址不能为空！")
            return
        
        if self.db_manager.add_camera(cam_id, name, url, desc):
            QMessageBox.information(self, "成功", f"摄像头 '{name}' 添加成功！")
            self.load_cameras()
            # 清空输入框
            self.id_edit.clear()
            self.name_edit.clear()
            self.url_edit.clear()
            self.desc_edit.clear()
        else:
            QMessageBox.critical(self, "失败", f"无法添加摄像头 '{name}'，ID可能已存在。")

