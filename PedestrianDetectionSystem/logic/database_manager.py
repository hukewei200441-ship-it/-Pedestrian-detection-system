# logic/database_manager.py

import sqlite3
import queue
import os
from threading import Thread
from datetime import datetime

class DatabaseManager:
    """
    处理所有数据库连接和操作的类。
    已升级以支持多摄像头管理、原始数据记录和聚合统计数据。
    """
    def __init__(self, db_path='data/detection_data.db'):
        # 确保数据目录存在
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        self.db_path = db_path
        # connect_args={'check_same_thread': False} 允许多线程共享连接
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False,
                                    detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
        self.conn.row_factory = sqlite3.Row # 让查询结果可以像字典一样访问列
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        """如果表不存在，则创建所有需要的表"""
        # 1. 摄像头/数据源配置表
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS cameras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                stream_url TEXT,
                location_description TEXT
            )
        ''')

        # 2. 原始检测记录表 (原 detections 表的升级版)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS detection_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME NOT NULL,
                camera_id TEXT NOT NULL,
                total_count INTEGER,
                in_count INTEGER,
                out_count INTEGER,
                event_type TEXT,
                FOREIGN KEY (camera_id) REFERENCES cameras (camera_id)
            )
        ''')

        # 3. 聚合统计数据表 (用于快速分析和生成图表)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS aggregated_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id TEXT NOT NULL,
                timestamp_bucket DATETIME NOT NULL,
                interval_minutes INTEGER NOT NULL,
                avg_count REAL,
                max_count INTEGER,
                UNIQUE(camera_id, timestamp_bucket, interval_minutes)
            )
        ''')
        
        # 为了后续的路径规划，我们也可以预先创建相关表 (虽然当前阶段不用)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS map_nodes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                map_x INTEGER,
                map_y INTEGER
            )
        ''')

        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS map_edges (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                start_node_id INTEGER NOT NULL,
                end_node_id INTEGER NOT NULL,
                distance REAL NOT NULL,
                monitored_by_camera_id TEXT,
                FOREIGN KEY (start_node_id) REFERENCES map_nodes (id),
                FOREIGN KEY (end_node_id) REFERENCES map_nodes (id),
                FOREIGN KEY (monitored_by_camera_id) REFERENCES cameras (camera_id)
            )
        ''')
        
        self.conn.commit()

    # --- 原始数据操作 ---
    def add_detection_record(self, timestamp, camera_id, total_count, in_count, out_count, event_type='detection'):
        """向数据库中插入一条新的检测记录"""
        try:
            self.cursor.execute('''
                INSERT INTO detection_records (timestamp, camera_id, total_count, in_count, out_count, event_type)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (timestamp, camera_id, total_count, in_count, out_count, event_type))
            self.conn.commit()
        except Exception as e:
            print(f"数据库写入错误 (detection_records): {e}")

    def query_records_in_range(self, start_time, end_time, camera_id=None):
        """查询指定时间范围内的原始检测数据"""
        query = "SELECT * FROM detection_records WHERE timestamp BETWEEN ? AND ?"
        params = [start_time, end_time]
        if camera_id:
            query += " AND camera_id = ?"
            params.append(camera_id)
        self.cursor.execute(query, params)
        return self.cursor.fetchall()

    # --- 聚合数据操作 ---
    def add_aggregated_stat(self, camera_id, timestamp_bucket, interval_minutes, avg_count, max_count):
        """插入或更新一条聚合统计数据"""
        try:
            self.cursor.execute('''
                INSERT INTO aggregated_stats (camera_id, timestamp_bucket, interval_minutes, avg_count, max_count)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(camera_id, timestamp_bucket, interval_minutes) DO UPDATE SET
                avg_count=excluded.avg_count, max_count=excluded.max_count
            ''', (camera_id, timestamp_bucket, interval_minutes, avg_count, max_count))
            self.conn.commit()
        except Exception as e:
            print(f"数据库写入错误 (aggregated_stats): {e}")
            
    def query_aggregated_stats(self, camera_id, start_time, end_time, interval):
        """查询指定条件下的聚合数据，用于绘制图表"""
        query = """
            SELECT timestamp_bucket, avg_count, max_count FROM aggregated_stats
            WHERE camera_id = ? AND interval_minutes = ? AND timestamp_bucket BETWEEN ? AND ?
            ORDER BY timestamp_bucket
        """
        params = [camera_id, interval, start_time, end_time]
        self.cursor.execute(query, params)
        return self.cursor.fetchall()


    # --- 摄像头配置操作 ---
    def add_camera(self, camera_id, name, stream_url=None, location_description=None):
        """添加一个新的摄像头配置"""
        try:
            self.cursor.execute('''
                INSERT INTO cameras (camera_id, name, stream_url, location_description)
                VALUES (?, ?, ?, ?)
            ''', (camera_id, name, stream_url, location_description))
            self.conn.commit()
            return True
        except sqlite3.IntegrityError:
            print(f"摄像头ID '{camera_id}' 已存在。")
            return False
        except Exception as e:
            print(f"添加摄像头时出错: {e}")
            return False
            
    def get_all_cameras(self):
        """获取所有摄像头配置"""
        self.cursor.execute("SELECT * FROM cameras")
        return self.cursor.fetchall()

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()

class DatabaseWriterThread(Thread):
    """一个专门用于将数据写入数据库的独立线程，避免阻塞主线程"""
    def __init__(self, db_manager):
        super().__init__()
        self.db_manager = db_manager
        self.queue = queue.Queue()
        self.running = True
        self.daemon = True # 设置为守护线程，主程序退出时它也会退出

    def run(self):
        """线程主循环，从队列中获取数据并写入数据库"""
        while self.running:
            try:
                # 队列为空时，get()会阻塞，这很高效，不会空耗CPU
                record = self.queue.get(timeout=1) 
                # 调用更新后的方法
                self.db_manager.add_detection_record(*record)
                self.queue.task_done()
            except queue.Empty:
                continue # 超时后继续检查self.running状态
            except Exception as e:
                print(f"数据库写入线程错误: {e}")

    def add_to_queue(self, record):
        """外部向队列中添加数据的方法"""
        self.queue.put(record)

    def stop(self):
        """停止线程"""
        print("正在停止数据库写入线程...")
        if not self.queue.empty():
            print(f"等待 {self.queue.qsize()} 条记录写入数据库...")
            self.queue.join() # 等待队列中所有任务完成
        self.running = False
        print("数据库写入线程已停止。")


# --- 用于测试的独立运行代码 ---
if __name__ == '__main__':
    print("正在测试数据库管理器...")
    # 创建一个临时的测试数据库
    test_db_path = 'data/test_campus_data.db'
    if os.path.exists(test_db_path):
        os.remove(test_db_path)
        
    db_manager = DatabaseManager(db_path=test_db_path)

    # 1. 测试添加摄像头
    print("\n--- 添加摄像头 ---")
    db_manager.add_camera('cam_north_gate', '北门摄像头', 'rtsp://...', '正对校门入口')
    db_manager.add_camera('cam_library_sq', '图书馆广场', 'rtsp://...', '俯瞰整个广场')
    cameras = db_manager.get_all_cameras()
    print(f"已添加 {len(cameras)} 个摄像头:")
    for cam in cameras:
        print(f"  - ID: {cam['camera_id']}, 名称: {cam['name']}")

    # 2. 测试写入原始数据 (模拟)
    print("\n--- 添加原始检测记录 ---")
    writer_thread = DatabaseWriterThread(db_manager)
    writer_thread.start()
    
    # 模拟来自两个摄像头的数据
    writer_thread.add_to_queue((datetime.now(), 'cam_north_gate', 15, 2, 0))
    writer_thread.add_to_queue((datetime.now(), 'cam_library_sq', 25, 0, 0))
    
    # 停止线程并等待数据写入
    writer_thread.stop()

    # 3. 测试查询原始数据
    print("\n--- 查询原始记录 ---")
    records = db_manager.query_records_in_range(datetime(2020,1,1), datetime.now())
    print(f"查询到 {len(records)} 条原始记录:")
    for rec in records:
        print(f"  - 时间: {rec['timestamp']}, 摄像头: {rec['camera_id']}, 人数: {rec['total_count']}")

    # 4. 测试添加聚合数据
    print("\n--- 添加聚合统计 ---")
    bucket_time = datetime(2023, 10, 27, 10, 0, 0)
    db_manager.add_aggregated_stat('cam_north_gate', bucket_time, 5, 12.5, 20)
    db_manager.add_aggregated_stat('cam_library_sq', bucket_time, 5, 28.1, 45)

    # 5. 测试查询聚合数据
    print("\n--- 查询聚合统计 ---")
    agg_stats = db_manager.query_aggregated_stats('cam_north_gate', datetime(2023,1,1), datetime.now(), 5)
    print(f"查询到 'cam_north_gate' 的聚合数据 {len(agg_stats)} 条:")
    for stat in agg_stats:
        print(f"  - 时间段: {stat['timestamp_bucket']}, 平均人数: {stat['avg_count']:.2f}, 峰值: {stat['max_count']}")

    db_manager.close()
    print("\n数据库管理器测试完成。")

