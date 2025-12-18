# logic/camera_manager.py

from PyQt5.QtCore import QObject, pyqtSignal
from logic.video_thread import VideoThread # 修改这里！

class CameraManager(QObject):
    """管理所有摄像头视频处理线程的类"""
    frame_data_received = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)

    def __init__(self, detector, db_writer):
        super().__init__()
        self.detector = detector
        self.db_writer = db_writer
        self.camera_threads = {}

    def start_all(self, camera_configs):
        if self.camera_threads:
            self.stop_all()

        for config in camera_configs:
            camera_id = config['camera_id']
            source = int(config['stream_url']) if config['stream_url'].isdigit() else config['stream_url']

            thread = VideoThread(
                detector=self.detector,
                source=source,
                camera_id=camera_id,
                db_writer=self.db_writer
            )
            thread.frame_data.connect(self.on_frame_data)
            thread.error_signal.connect(self.error_occurred)
            thread.start()
            self.camera_threads[camera_id] = thread
        print(f"成功启动 {len(self.camera_threads)} 个摄像头线程。")

    def stop_all(self):
        for camera_id, thread in self.camera_threads.items():
            print(f"正在停止摄像头 {camera_id} 的线程...")
            thread.stop()
        self.camera_threads.clear()
        print("所有摄像头线程已停止。")

    def get_thread(self, camera_id):
        return self.camera_threads.get(camera_id)

    def on_frame_data(self, data):
        self.frame_data_received.emit(data)
        
    def is_running(self):
        return bool(self.camera_threads)
