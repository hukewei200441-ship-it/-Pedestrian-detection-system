# ui/drawable_label.py (V9.0 更新版)

from PyQt5.QtWidgets import QLabel
from PyQt5.QtGui import QPainter, QPen, QPolygon
from PyQt5.QtCore import Qt, QPoint, pyqtSignal

class DrawableLabel(QLabel):
    # 新增一个双击信号
    doubleClicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.drawing_mode = None  # 'line', 'area', or None
        self.points = []
        self.temp_point = None
        self.setMouseTracking(True)

    def set_drawing_mode(self, mode):
        self.drawing_mode = mode
        self.points.clear()
        self.update()

    def get_roi(self):
        if self.drawing_mode and self.points:
            return {'type': self.drawing_mode, 'points': self.points}
        return None
    
    def set_roi(self, roi_data):
        if roi_data and 'type' in roi_data and 'points' in roi_data:
            self.drawing_mode = roi_data['type']
            self.points = [QPoint(p[0], p[1]) for p in roi_data['points']]
            self.update()
        else:
            self.clear_roi()

    def clear_roi(self):
        self.drawing_mode = None
        self.points.clear()
        self.update()

    def mousePressEvent(self, event):
        if self.drawing_mode == 'line':
            if len(self.points) < 2:
                self.points.append(event.pos())
        elif self.drawing_mode == 'area':
            self.points.append(event.pos())
        self.update()

    def mouseMoveEvent(self, event):
        if self.drawing_mode and self.points:
            self.temp_point = event.pos()
            self.update()

    # 重写 mouseDoubleClickEvent 来发射信号
    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.drawing_mode:
            return

        painter = QPainter(self)
        pen = QPen(Qt.red, 3, Qt.SolidLine)
        painter.setPen(pen)

        if self.drawing_mode == 'line':
            if len(self.points) == 1 and self.temp_point:
                painter.drawLine(self.points[0], self.temp_point)
            elif len(self.points) == 2:
                painter.drawLine(self.points[0], self.points[1])
        
        elif self.drawing_mode == 'area':
            if len(self.points) > 0:
                poly_points = self.points[:]
                if self.temp_point:
                    poly_points.append(self.temp_point)
                
                if len(poly_points) > 1:
                    painter.drawPolyline(QPolygon(poly_points))
                if len(poly_points) > 2:
                    # 连接起点和终点，形成闭合区域
                    painter.drawLine(poly_points[-1], poly_points[0])
