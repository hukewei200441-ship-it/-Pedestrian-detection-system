# logic/aggregator.py

from PyQt5.QtCore import QThread
from datetime import datetime, timedelta

class AggregatorThread(QThread):
    """
    后台线程，定期将原始检测数据聚合为统计数据。
    """
    def __init__(self, db_manager, interval_seconds=300): # 默认5分钟聚合一次
        super().__init__()
        self.db_manager = db_manager
        self.interval = interval_seconds
        self.running = False

    def run(self):
        self.running = True
        print(f"数据聚合线程已启动，每 {self.interval} 秒执行一次。")
        while self.running:
            self.sleep(self.interval)
            if not self.running:
                break
            
            print(f"[{datetime.now()}] 开始执行数据聚合任务...")
            try:
                self.perform_aggregation()
            except Exception as e:
                print(f"数据聚合时发生错误: {e}")

    def perform_aggregation(self):
        # 1. 定义聚合的时间范围
        end_time = datetime.now()
        start_time = end_time - timedelta(seconds=self.interval)
        
        # 2. 从数据库查询此时间段内的所有原始数据
        records = self.db_manager.query_records_in_range(start_time, end_time)
        if not records:
            print("聚合任务：未发现新的原始数据。")
            return

        # 3. 按 camera_id 对数据进行分组
        grouped_data = {}
        for record in records:
            cam_id = record['camera_id']
            if cam_id not in grouped_data:
                grouped_data[cam_id] = []
            grouped_data[cam_id].append(record['total_count'])

        # 4. 计算每个摄像头的统计数据并存入数据库
        # 时间戳桶以区间的开始时间为准
        bucket_time = start_time.replace(second=0, microsecond=0)
        
        for cam_id, counts in grouped_data.items():
            if not counts: continue
            
            avg_count = sum(counts) / len(counts)
            max_count = max(counts)
            
            self.db_manager.add_aggregated_stat(
                camera_id=cam_id,
                timestamp_bucket=bucket_time,
                interval_minutes=self.interval // 60,
                avg_count=avg_count,
                max_count=max_count
            )
        print(f"聚合任务完成，处理了 {len(grouped_data)} 个摄像头的数据。")

    def stop(self):
        print("正在停止数据聚合线程...")
        self.running = False
        self.wait() # 等待线程完全退出
        print("数据聚合线程已停止。")
