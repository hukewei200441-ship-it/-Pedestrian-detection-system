# detection.py

import torch
import cv2

class PedestrianDetector:
    def __init__(self, device='cpu', conf_threshold=0.4, iou_threshold=0.45):
        self.device = device
        try:
            # 使用国内镜像源加速下载
            # torch.hub.set_dir('.') # 可选：将模型下载到当前目录
            self.model = torch.hub.load('ultralytics/yolov5', 'yolov5s', pretrained=True).to(device)
        except Exception as e:
            print(f"模型加载失败，请检查网络连接: {e}")
            raise
        
        self.set_confidence(conf_threshold)
        self.set_iou(iou_threshold)
        
        # 只检测“人”这一类别 (class 0)
        self.model.classes = [0]

    def set_confidence(self, conf_threshold):
        """设置模型的置信度阈值"""
        self.model.conf = conf_threshold

    def set_iou(self, iou_threshold):
        """设置模型的IOU阈值"""
        self.model.iou = iou_threshold

    def detect(self, img):
        """
        对图像进行检测。
        返回值变更为一个只包含边界框坐标的列表，以适配追踪器。
        返回格式: [(x1, y1, x2, y2), (x1, y1, x2, y2), ...]
        """
        results = self.model(img)
        
        detections_rects = []
        # results.xyxy[0] 包含了所有检测到的边界框信息 (xmin, ymin, xmax, ymax, confidence, class)
        for *box, conf, cls in results.xyxy[0].cpu().numpy():
            if int(cls) == 0:  # 确保是 'person' 类
                xmin, ymin, xmax, ymax = map(int, box)
                detections_rects.append((xmin, ymin, xmax, ymax))
                
        return detections_rects

def draw_detections(frame, detections, tracked_objects=None):
    """
    在帧上绘制检测框和追踪ID。
    - detections: 边界框列表 [(x1, y1, x2, y2), ...]
    - tracked_objects: 追踪器返回的字典 {id: (cx, cy)}
    """
    count = len(detections)
    
    # 1. 绘制所有检测框
    for (x1, y1, x2, y2) in detections:
        cv2.rectangle(frame, (x1, y1), (x2, y2), (80, 255, 80), 2)

    # 2. 如果有追踪结果，绘制ID和中心点
    if tracked_objects:
        for (object_id, centroid) in tracked_objects.items():
            # 绘制中心点
            cv2.circle(frame, (centroid[0], centroid[1]), 4, (255, 100, 100), -1)
            
            # 绘制ID文本
            text = f"ID {object_id}"
            cv2.putText(frame, text, (centroid[0] - 15, centroid[1] - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)

    return frame, count
