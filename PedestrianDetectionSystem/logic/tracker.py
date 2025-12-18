# logic/tracker.py

from scipy.spatial import distance as dist
from collections import OrderedDict
import numpy as np

class CentroidTracker:
    """
    一个简单的基于质心的目标追踪器。
    """
    def __init__(self, max_disappeared=50):
        # max_disappeared: 目标在被注销前可以消失的最大连续帧数
        self.next_object_id = 0
        self.objects = OrderedDict()       # 存储每个 object ID 对应的质心
        self.disappeared = OrderedDict()   # 存储每个 object ID 连续消失的帧数
        self.max_disappeared = max_disappeared

    def register(self, centroid):
        # 注册一个新目标
        self.objects[self.next_object_id] = centroid
        self.disappeared[self.next_object_id] = 0
        self.next_object_id += 1

    def deregister(self, object_id):
        # 注销一个消失的目标
        del self.objects[object_id]
        del self.disappeared[object_id]

    def update(self, rects):
        # rects: 当前帧检测到的边界框列表, 格式为 (startX, startY, endX, endY)
        if len(rects) == 0:
            # 如果没有检测到目标，增加所有已追踪目标的消失计数
            for object_id in list(self.disappeared.keys()):
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self.deregister(object_id)
            return self.objects

        # 计算当前帧所有检测框的质心
        input_centroids = np.zeros((len(rects), 2), dtype="int")
        for (i, (startX, startY, endX, endY)) in enumerate(rects):
            cX = int((startX + endX) / 2.0)
            cY = int((startY + endY) / 2.0)
            input_centroids[i] = (cX, cY)

        if len(self.objects) == 0:
            # 如果当前没有追踪任何目标，则将所有新检测到的目标注册
            for i in range(len(input_centroids)):
                self.register(input_centroids[i])
        else:
            # 否则，尝试将新检测到的质心与已有的目标质心进行匹配
            object_ids = list(self.objects.keys())
            object_centroids = list(self.objects.values())

            # 计算已有质心和新质心之间的欧氏距离
            D = dist.cdist(np.array(object_centroids), input_centroids)
            rows = D.min(axis=1).argsort()
            cols = D.argmin(axis=1)[rows]

            used_rows = set()
            used_cols = set()

            for (row, col) in zip(rows, cols):
                if row in used_rows or col in used_cols:
                    continue

                # 匹配成功，更新目标位置并重置消失计数
                object_id = object_ids[row]
                self.objects[object_id] = input_centroids[col]
                self.disappeared[object_id] = 0
                used_rows.add(row)
                used_cols.add(col)

            # 处理未匹配到的已有目标（可能消失）
            unused_rows = set(range(D.shape[0])).difference(used_rows)
            for row in unused_rows:
                object_id = object_ids[row]
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self.deregister(object_id)

            # 处理未匹配到的新质心（新出现的目标）
            unused_cols = set(range(D.shape[1])).difference(used_cols)
            for col in unused_cols:
                self.register(input_centroids[col])

        return self.objects
