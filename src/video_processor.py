"""
视频处理模块 - 负责从视频中提取关键帧
"""
import os
import cv2
from pathlib import Path
from typing import List, Tuple, Optional
from dataclasses import dataclass
import numpy as np


@dataclass
class KeyFrame:
    """关键帧数据类"""
    timestamp: float  # 时间戳（秒）
    frame_number: int  # 帧编号
    image_path: str  # 保存的图片路径
    image_array: Optional[np.ndarray] = None  # 图像数组（可选保留）


class VideoProcessor:
    """视频处理器 - 从视频中提取关键帧"""

    def __init__(self, frame_interval: int = 10, max_frames: int = 50, temp_dir: str = "temp_frames"):
        """
        初始化视频处理器

        Args:
            frame_interval: 提取关键帧的间隔（秒）
            max_frames: 最大提取帧数
            temp_dir: 临时图片保存目录
        """
        self.frame_interval = frame_interval
        self.max_frames = max_frames
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def get_video_info(self, video_path: str) -> dict:
        """
        获取视频基本信息

        Args:
            video_path: 视频文件路径

        Returns:
            包含视频信息的字典: fps, frame_count, duration, width, height
        """
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"无法打开视频文件: {video_path}")

        fps = cap.get(cv2.CAP_PROP_FPS)
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        duration = frame_count / fps if fps > 0 else 0

        cap.release()

        return {
            "fps": fps,
            "frame_count": frame_count,
            "duration": duration,
            "width": width,
            "height": height
        }

    def extract_keyframes(self, video_path: str, video_id: str = None) -> List[KeyFrame]:
        """
        从视频中提取关键帧

        Args:
            video_path: 视频文件路径
            video_id: 视频 ID（用于命名），默认使用文件名

        Returns:
            关键帧列表
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")

        # 获取视频信息
        info = self.get_video_info(video_path)
        fps = info["fps"]
        total_frames = info["frame_count"]
        duration = info["duration"]

        print(f"视频信息: {info['width']}x{info['height']}, {fps:.2f}fps, {duration:.2f}秒")

        # 计算需要提取的帧位置
        frame_interval_frames = int(fps * self.frame_interval)
        keyframes = []

        # 生成视频 ID
        if video_id is None:
            video_id = Path(video_path).stem

        cap = cv2.VideoCapture(video_path)
        frame_number = 0
        extracted_count = 0

        print(f"开始提取关键帧，间隔 {self.frame_interval} 秒...")

        while cap.isOpened() and extracted_count < self.max_frames:
            ret, frame = cap.read()

            if not ret:
                break

            # 检查是否需要提取当前帧
            if frame_number % frame_interval_frames == 0:
                timestamp = frame_number / fps

                # 保存图片
                image_filename = f"{video_id}_frame_{extracted_count:04d}_t{timestamp:.1f}s.jpg"
                image_path = str(self.temp_dir / image_filename)
                cv2.imwrite(image_path, frame)

                keyframe = KeyFrame(
                    timestamp=timestamp,
                    frame_number=frame_number,
                    image_path=image_path,
                    image_array=frame.copy()
                )
                keyframes.append(keyframe)
                extracted_count += 1

                print(f"  提取帧 #{extracted_count}: 时间 {timestamp:.1f}s -> {image_filename}")

            frame_number += 1

        cap.release()

        print(f"共提取 {len(keyframes)} 个关键帧")
        return keyframes

    def cleanup_temp_files(self, keep_files: bool = False):
        """
        清理临时文件

        Args:
            keep_files: 是否保留临时文件
        """
        if not keep_files and self.temp_dir.exists():
            for file in self.temp_dir.glob("*.jpg"):
                file.unlink()
            print(f"已清理临时文件: {self.temp_dir}")

    def get_frame_at_time(self, video_path: str, timestamp: float) -> Optional[np.ndarray]:
        """
        获取指定时间戳的单帧图像

        Args:
            video_path: 视频文件路径
            timestamp: 时间戳（秒）

        Returns:
            图像数组，如果失败返回 None
        """
        cap = cv2.VideoCapture(video_path)
        cap.set(cv2.CAP_PROP_POS_MSEC, timestamp * 1000)
        ret, frame = cap.read()
        cap.release()

        if ret:
            return frame
        return None


def main():
    """测试视频处理器"""
    processor = VideoProcessor(frame_interval=10, max_frames=20)

    # 测试视频路径
    test_video = "test_video.mp4"

    if os.path.exists(test_video):
        keyframes = processor.extract_keyframes(test_video)
        print(f"\n提取了 {len(keyframes)} 个关键帧")
        for kf in keyframes:
            print(f"  {kf.timestamp:.2f}s: {kf.image_path}")
    else:
        print(f"测试视频不存在: {test_video}")
        print("请将测试视频命名为 test_video.mp4 放在当前目录")


if __name__ == "__main__":
    main()
