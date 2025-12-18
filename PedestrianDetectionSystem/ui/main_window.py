# ui/main_window.py (V9.0 混合视图最终版)

import sys
import os
import cv2
import math
from collections import deque

from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QPushButton, QWidget,
                             QVBoxLayout, QHBoxLayout, QGroupBox, QGridLayout, QLCDNumber, QMessageBox,
                             QComboBox, QStackedLayout)
from PyQt5.QtGui import QImage, QPixmap, QFont
from PyQt5.QtCore import Qt, QTimer, pyqtSignal

# --- 项目模块导入 ---
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.append(project_root)

import pyqtgraph as pg
from detection import PedestrianDetector
from ui.camera_dialog import CameraDialog
from ui.drawable_label import DrawableLabel # 导入更新后的 DrawableLabel
from logic.database_manager import DatabaseManager, DatabaseWriterThread
from logic.camera_manager import CameraManager
from logic.aggregator import AggregatorThread

# --- 新增：可双击的 QLabel 用于网格视图 ---
class ClickableLabel(QLabel):
    doubleClicked = pyqtSignal(str) # 发射信号时带上自己的 camera_id

    def __init__(self, camera_id, parent=None):
        super().__init__(parent)
        self.camera_id = camera_id
    
    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit(self.camera_id)
        super().mouseDoubleClickEvent(event)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("校园多源行人智能检测系统 V9.0 - 混合视图交互版")
        self.setGeometry(50, 50, 1600, 900)

        # --- 初始化后台 ---
        self.init_database_and_threads()
        self.detector = PedestrianDetector(device='cpu')
        self.camera_manager = CameraManager(self.detector, self.db_writer_thread)
        self.camera_manager.frame_data_received.connect(self.update_frame)
        self.camera_manager.error_occurred.connect(self.show_error)

        # --- UI状态 ---
        self.is_focus_view = False      # 当前是否为焦点视图
        self.focused_camera_id = None   # 当前聚焦的摄像头ID
        self.video_labels = {}          # 网格视图的 QLabel 字典
        self.current_camera_id_for_stats = None # 右侧面板统计用的摄像头ID

        # --- 绘图相关 ---
        self.plot_timer = QTimer(self); self.plot_timer.timeout.connect(self.update_plot)
        self.plot_data_x = deque(maxlen=60); self.plot_data_y = deque(maxlen=60)
        self.plot_time_counter = 0

        # --- 初始化UI ---
        self.init_ui()
        self.apply_stylesheet()
        self.load_cameras_to_combobox()

    def init_database_and_threads(self):
        db_path = 'data/detection_data.db'
        self.db_manager = DatabaseManager(db_path)
        self.db_writer_thread = DatabaseWriterThread(self.db_manager)
        self.db_writer_thread.start()
        self.aggregator_thread = AggregatorThread(self.db_manager)
        self.aggregator_thread.start()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # 1. 【左侧】视频显示区域 (使用 QStackedLayout 来切换视图)
        left_container = QWidget()
        self.stacked_layout = QStackedLayout(left_container)
        
        # 1.1 网格视图
        self.grid_view_widget = QWidget()
        self.video_grid_layout = QGridLayout(self.grid_view_widget)
        self.placeholder_label = QLabel("点击“启动所有检测”后，此处将显示所有摄像头画面", self)
        self.placeholder_label.setAlignment(Qt.AlignCenter); self.placeholder_label.setFont(QFont("微软雅黑", 20))
        self.video_grid_layout.addWidget(self.placeholder_label, 0, 0)
        
        # 1.2 焦点视图
        self.focus_view_label = DrawableLabel(self) # 使用可绘制的Label
        self.focus_view_label.doubleClicked.connect(self.exit_focus_view)
        
        self.stacked_layout.addWidget(self.grid_view_widget)
        self.stacked_layout.addWidget(self.focus_view_label)
        
        main_layout.addWidget(left_container, 3)

        # 2. 【右侧】控制与信息面板 (代码与之前版本相同)
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        # ... (此处省略未变的右侧面板代码，为简洁起见，实际粘贴时请包含完整代码)
        # 2.1 实时信息面板
        info_group = QGroupBox("实时信息 (基于所选摄像头)")
        info_layout = QGridLayout(info_group)
        info_layout.addWidget(QLabel("选择摄像头:"), 0, 0)
        self.camera_selector = QComboBox()
        self.camera_selector.currentIndexChanged.connect(self.on_camera_selected_for_stats)
        info_layout.addWidget(self.camera_selector, 0, 1)
        info_layout.addWidget(QLabel("当前总人数:"), 1, 0); self.lcd_count = QLCDNumber(3); info_layout.addWidget(self.lcd_count, 1, 1)
        info_layout.addWidget(QLabel("进入/区域内:"), 2, 0); self.lcd_in = QLCDNumber(3); info_layout.addWidget(self.lcd_in, 2, 1)
        info_layout.addWidget(QLabel("离开:"), 3, 0); self.lcd_out = QLCDNumber(3); info_layout.addWidget(self.lcd_out, 3, 1)
        info_layout.addWidget(QLabel("检测状态:"), 4, 0); self.status_label = QLabel("待机"); info_layout.addWidget(self.status_label, 4, 1)
        right_layout.addWidget(info_group)
        
        # 2.2 操作控制面板
        control_group = QGroupBox("操作控制")
        control_layout = QGridLayout(control_group)
        self.btn_manage_cameras = QPushButton("管理摄像头"); self.btn_manage_cameras.clicked.connect(self.open_camera_dialog)
        self.btn_start_all = QPushButton("启动所有检测"); self.btn_start_all.clicked.connect(self.start_all_detections)
        self.btn_stop_all = QPushButton("停止所有检测"); self.btn_stop_all.clicked.connect(self.stop_all_detections)
        self.btn_draw_line = QPushButton("绘制跨线"); self.btn_draw_line.clicked.connect(lambda: self.focus_view_label.set_drawing_mode('line'))
        self.btn_draw_area = QPushButton("绘制区域"); self.btn_draw_area.clicked.connect(lambda: self.focus_view_label.set_drawing_mode('area'))
        self.btn_clear_roi = QPushButton("清除ROI"); self.btn_clear_roi.clicked.connect(self.clear_focused_roi)
        self.btn_save_roi = QPushButton("保存ROI"); self.btn_save_roi.clicked.connect(self.save_focused_roi)
        control_layout.addWidget(self.btn_manage_cameras, 0, 0, 1, 2)
        control_layout.addWidget(self.btn_start_all, 1, 0); control_layout.addWidget(self.btn_stop_all, 1, 1)
        control_layout.addWidget(self.btn_draw_line, 2, 0); control_layout.addWidget(self.btn_draw_area, 2, 1)
        control_layout.addWidget(self.btn_clear_roi, 3, 0); control_layout.addWidget(self.btn_save_roi, 3, 1)
        right_layout.addWidget(control_group)

        # 2.3 实时人数曲线
        plot_group = QGroupBox("实时人数曲线")
        plot_layout = QVBoxLayout(plot_group); self.plot_widget = pg.PlotWidget()
        self.plot_curve = self.plot_widget.plot(pen=pg.mkPen('c', width=2)); plot_layout.addWidget(self.plot_widget)
        right_layout.addWidget(plot_group)
        main_layout.addWidget(right_panel, 1)

        self.statusBar().showMessage("准备就绪")
        self.update_ui_state(running=False)

    def start_all_detections(self):
        self.stop_all_detections()
        cameras = self.db_manager.get_all_cameras()
        if not cameras: return QMessageBox.warning(self, "无摄像头", "请先添加摄像头。")

        self.clear_video_grid()
        num_cameras = len(cameras)
        cols = math.ceil(math.sqrt(num_cameras))

        for i, cam_config in enumerate(cameras):
            camera_id = cam_config['camera_id']
            label = ClickableLabel(camera_id, f"等待 {camera_id} ...")
            label.setAlignment(Qt.AlignCenter); label.setObjectName("VideoLabel")
            label.doubleClicked.connect(self.enter_focus_view) # 连接双击信号
            
            row, col = divmod(i, cols)
            self.video_grid_layout.addWidget(label, row, col)
            self.video_labels[camera_id] = label

        self.camera_manager.start_all(cameras)
        self.plot_timer.start(1000)
        self.update_ui_state(running=True)

    def stop_all_detections(self):
        self.exit_focus_view() # 如果在焦点模式，则退出
        self.plot_timer.stop()
        if self.camera_manager.is_running(): self.camera_manager.stop_all()
        self.clear_video_grid()
        self.update_ui_state(running=False)

    def update_frame(self, data):
        camera_id, frame = data['camera_id'], data['frame']
        
        # 根据当前视图模式更新对应的Label
        if self.is_focus_view:
            if camera_id == self.focused_camera_id:
                self.display_image(frame, self.focus_view_label)
        else:
            if camera_id in self.video_labels:
                self.display_image(frame, self.video_labels[camera_id])
        
        # 更新右侧统计面板
        if camera_id == self.current_camera_id_for_stats:
            self.lcd_count.display(data['count'])
            self.lcd_in.display(data['in'])
            self.lcd_out.display(data['out'])

    def display_image(self, frame, label):
        """通用函数，将cv2图像显示在指定的QLabel上"""
        try:
            h, w, ch = frame.shape
            q_img = QImage(frame.data, w, h, ch * w, QImage.Format_RGB888).rgbSwapped()
            pixmap = QPixmap.fromImage(q_img).scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            label.setPixmap(pixmap)
        except Exception as e:
            print(f"显示图像时出错: {e}")

    def enter_focus_view(self, camera_id):
        """进入焦点视图"""
        self.is_focus_view = True
        self.focused_camera_id = camera_id
        self.stacked_layout.setCurrentWidget(self.focus_view_label)
        
        # 加载并显示该摄像头的ROI
        roi_data = self.db_manager.get_camera_roi(camera_id)
        self.focus_view_label.set_roi(roi_data)

        self.update_ui_state(running=True) # 更新按钮状态
        self.statusBar().showMessage(f"已聚焦于摄像头 {camera_id}。双击画面返回网格视图。")

    def exit_focus_view(self):
        """退出焦点视图"""
        if not self.is_focus_view: return
        self.is_focus_view = False
        self.focused_camera_id = None
        self.stacked_layout.setCurrentWidget(self.grid_view_widget)
        self.update_ui_state(running=self.camera_manager.is_running()) # 更新按钮状态
        self.statusBar().showMessage("网格概览视图")

    def save_focused_roi(self):
        if not self.is_focus_view: return
        roi_data = self.focus_view_label.get_roi()
        if roi_data:
            # 将QPoint转换为元组
            roi_data['points'] = [(p.x(), p.y()) for p in roi_data['points']]
            self.db_manager.update_camera_roi(self.focused_camera_id, roi_data)
            self.camera_manager.update_roi_for_camera(self.focused_camera_id, roi_data)
            QMessageBox.information(self, "成功", f"已为摄像头 {self.focused_camera_id} 保存ROI。")

    def clear_focused_roi(self):
        if not self.is_focus_view: return
        self.focus_view_label.clear_roi()
        self.db_manager.update_camera_roi(self.focused_camera_id, None)
        self.camera_manager.update_roi_for_camera(self.focused_camera_id, None)
        QMessageBox.information(self, "成功", f"已清除摄像头 {self.focused_camera_id} 的ROI。")

    def update_ui_state(self, running):
        """根据程序和视图状态更新UI"""
        self.btn_start_all.setEnabled(not running)
        self.btn_manage_cameras.setEnabled(not running)
        self.btn_stop_all.setEnabled(running)
        
        # 绘制按钮仅在焦点视图下可用
        is_drawable = running and self.is_focus_view
        self.btn_draw_line.setEnabled(is_drawable)
        self.btn_draw_area.setEnabled(is_drawable)
        self.btn_clear_roi.setEnabled(is_drawable)
        self.btn_save_roi.setEnabled(is_drawable)

    # --- 其他辅助函数 (基本不变) ---
    def clear_video_grid(self):
        self.video_labels.clear()
        while self.video_grid_layout.count():
            child = self.video_grid_layout.takeAt(0)
            if child.widget(): child.widget().deleteLater()
        if not self.camera_manager.is_running():
            self.placeholder_label = QLabel("点击“启动所有检测”后，此处将显示所有摄像头画面", self)
            self.placeholder_label.setAlignment(Qt.AlignCenter); self.placeholder_label.setFont(QFont("微软雅黑", 20))
            self.video_grid_layout.addWidget(self.placeholder_label, 0, 0)
            
    def open_camera_dialog(self):
        dialog = CameraDialog(self.db_manager, self); dialog.exec_()
        self.load_cameras_to_combobox()

    def load_cameras_to_combobox(self):
        self.camera_selector.clear()
        cameras = self.db_manager.get_all_cameras()
        if not cameras: self.camera_selector.addItem("请先添加摄像头", None)
        else:
            for cam in cameras: self.camera_selector.addItem(f"{cam['name']} ({cam['camera_id']})", cam['camera_id'])
        if self.camera_selector.count() > 0: self.camera_selector.setCurrentIndex(0)
            
    def on_camera_selected_for_stats(self, index):
        if index < 0: return
        self.current_camera_id_for_stats = self.camera_selector.itemData(index)
        self.plot_data_x.clear(); self.plot_data_y.clear(); self.plot_time_counter = 0
        self.plot_curve.setData([], [])

    def update_plot(self):
        if self.current_camera_id_for_stats and self.camera_manager.is_running():
            latest_count = self.camera_manager.get_latest_count(self.current_camera_id_for_stats)
            if latest_count is not None:
                self.plot_time_counter += 1
                self.plot_data_x.append(self.plot_time_counter); self.plot_data_y.append(latest_count)
                self.plot_curve.setData(list(self.plot_data_x), list(self.plot_data_y))
    
    def show_error(self, message): QMessageBox.critical(self, "线程错误", message)

    def apply_stylesheet(self): self.setStyleSheet(""" ... 您的样式表代码 ... """) # 省略样式表内容

    def closeEvent(self, event):
        self.stop_all_detections()
        if self.aggregator_thread.isRunning(): self.aggregator_thread.stop()
        if self.db_writer_thread.isRunning(): self.db_writer_thread.stop()
        if self.db_manager: self.db_manager.close()
        event.accept()

# --- 程序入口 ---
if __name__ == '__main__':
    pg.setConfigOption('background', '#2c3e50')
    pg.setConfigOption('foreground', '#ecf0f1')
    app = QApplication(sys.argv)
    wnd = MainWindow()
    wnd.show()
    sys.exit(app.exec_())

