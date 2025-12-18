# logic/video_thread.py

import cv2
import time
from datetime import datetime
from collections import deque
import numpy as np

from PyQt5.QtCore import QThread, pyqtSignal

# --- 动态添加项目根目录到 sys.path ---
import os
import sys
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.append(project_root)

from detection import draw_detections
from logic.tracker import CentroidTracker

class VideoThread(QThread):
    frame_data = pyqtSignal(dict)
    error_signal = pyqtSignal(str)

    def __init__(self, detector, source, camera_id, db_writer=None):
        super().__init__()
        self.detector = detector
        self.source = source
        self.camera_id = camera_id
        self.db_writer = db_writer
        self.running = False
        self.paused = False
        self.tracker = CentroidTracker(max_disappeared=40)
        self.trackable_objects = {}
        self.roi_points = []
        self.roi_mode = None
        self.count_in = 0
        self.count_out = 0
        self.cap = None
        self.last_db_write_time = 0
        self.is_recording = False
        self.video_writer = None
        self.density_map_enabled = False

    def set_roi(self, points, mode):
        self.roi_points = [(p.x(), p.y()) for p in points]
        self.roi_mode = mode
        self.count_in = 0; self.count_out = 0
        self.trackable_objects.clear()

    def create_heatmap(self, frame, rects):
        h, w, _ = frame.shape
        density_map = np.zeros((h, w), dtype=np.float32)
        for (startX, startY, endX, endY) in rects:
            center_x, center_y = int((startX + endX) / 2), endY
            radius = 35
            cv2.circle(density_map, (center_x, center_y), radius, 1, -1)
        density_map = cv2.GaussianBlur(density_map, (99, 99), 0)
        if np.max(density_map) > 0:
            density_map = (density_map / np.max(density_map) * 255).astype(np.uint8)
        else:
            density_map = density_map.astype(np.uint8)
        heatmap = cv2.applyColorMap(density_map, cv2.COLORMAP_JET)
        overlay = cv2.addWeighted(frame, 0.6, heatmap, 0.4, 0)
        return overlay

    def run(self):
        self.cap = cv2.VideoCapture(self.source)
        if not self.cap.isOpened():
            self.error_signal.emit(f"无法打开源 [{self.camera_id}]: {self.source}")
            return
        self.running = True
        while self.running:
            if not self.paused:
                ret, frame = self.cap.read()
                if not ret:
                    self.running = False; break
                if frame is None:
                    print(f"警告: 摄像头 [{self.camera_id}] 读取到空帧，已跳过。")
                    continue
# -------------------------

                detections_rects = self.detector.detect(frame)
                tracked_objects = self.tracker.update(detections_rects)

                detections_rects = self.detector.detect(frame)
                tracked_objects = self.tracker.update(detections_rects)

                if self.density_map_enabled and detections_rects:
                    processed_frame = self.create_heatmap(frame.copy(), detections_rects)
                else:
                    processed_frame = frame

                current_in_area = 0
                if self.roi_mode == 'line' and len(self.roi_points) == 2:
                    p1, p2 = self.roi_points
                    cv2.line(processed_frame, p1, p2, (0, 0, 255), 2)
                    self.check_line_crossing(tracked_objects, p1, p2)
                elif self.roi_mode == 'area' and len(self.roi_points) > 2:
                    pts = np.array(self.roi_points, np.int32).reshape((-1, 1, 2))
                    cv2.polylines(processed_frame, [pts], True, (0, 0, 255), 2)
                    current_in_area = self.check_area_intrusion(tracked_objects, pts)

                final_frame, count = draw_detections(processed_frame, detections_rects, tracked_objects)

                if self.is_recording and self.video_writer:
                    self.video_writer.write(final_frame)

                out_data = {
                    'frame': final_frame, 'count': count,
                    'in': self.count_in if self.roi_mode == 'line' else current_in_area,
                    'out': self.count_out,
                    'camera_id': self.camera_id
                }
                self.frame_data.emit(out_data)

                current_time = time.time()
                if self.db_writer and (current_time - self.last_db_write_time >= 1.0):
                    record = (
                        datetime.now(), self.camera_id, out_data['count'],
                        out_data['in'], out_data['out'], 'detection'
                    )
                    self.db_writer.add_to_queue(record)
                    self.last_db_write_time = current_time

            self.msleep(30)
        self.cap.release()
        self.stop_recording()

    def check_line_crossing(self, objects, p1, p2):
        for (object_id, centroid) in objects.items():
            to = self.trackable_objects.get(object_id, deque(maxlen=2))
            to.append(centroid)
            self.trackable_objects[object_id] = to
            if len(to) < 2: continue
            line_x = p1[0]
            if (to[0][0] < line_x and to[1][0] >= line_x): self.count_in += 1
            elif (to[0][0] > line_x and to[1][0] <= line_x): self.count_out += 1

    def check_area_intrusion(self, objects, area_pts):
        return sum(1 for c in objects.values() if cv2.pointPolygonTest(area_pts, (float(c[0]), float(c[1])), False) >= 0)

    def start_recording(self, filepath):
        if self.cap and self.cap.isOpened():
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            if fps == 0: fps = 25.0
            width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            self.video_writer = cv2.VideoWriter(filepath, fourcc, fps, (width, height))
            self.is_recording = True
            return True
        return False

    def stop_recording(self):
        self.is_recording = False
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None

    def stop(self):
        self.running = False
        self.stop_recording()
        self.wait()

    def toggle_pause(self):
        self.paused = not self.paused
        return self.paused
