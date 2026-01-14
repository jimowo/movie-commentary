"""
视频合成模块 - 将原视频与解说音频合成为最终视频
兼容 MoviePy 1.x 和 2.x
"""
import os
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Dict
from dataclasses import dataclass

try:
    # MoviePy 1.x 导入方式
    from moviepy.editor import VideoFileClip, AudioFileClip, CompositeAudioClip
    from moviepy.audio.fx import volumex, audio_loop
    # MoviePy 1.x 需要这样使用 volumex.volumex
    volumex_func = volumex.volumex
    MOVIEPY_AVAILABLE = True
    MOVIEPY_VERSION = 1
except ImportError:
    # 尝试 MoviePy 2.x 新的导入方式
    try:
        from moviepy import VideoFileClip, AudioFileClip, CompositeAudioClip
        from moviepy import afx  # 音频效果
        volumex_func = None
        MOVIEPY_AVAILABLE = True
        MOVIEPY_VERSION = 2
    except ImportError:
        MOVIEPY_AVAILABLE = False
        MOVIEPY_VERSION = 0
        volumex_func = None


@dataclass
class SegmentAudio:
    """片段音频数据"""
    audio_path: str  # 音频文件路径
    start_time: float  # 开始时间（相对于视频）
    duration: float  # 持续时间


class VideoAssembler:
    """视频合成器"""

    def __init__(
        self,
        original_volume: float = 0.2,  # 原视频音量
        commentary_volume: float = 1.0,  # 解说音量
        output_dir: str = "output"
    ):
        """
        初始化视频合成器

        Args:
            original_volume: 原视频音量系数 (0-1)
            commentary_volume: 解说音量系数 (0-1)
            output_dir: 输出目录
        """
        if not MOVIEPY_AVAILABLE:
            raise ImportError(
                "MoviePy 未安装。请安装: pip install moviepy\n"
                "注意: moviepy 依赖 ffmpeg，请确保系统已安装 ffmpeg"
            )

        self.original_volume = original_volume
        self.commentary_volume = commentary_volume
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 临时文件目录
        self.temp_dir = Path(tempfile.gettempdir()) / "movie_commentary_temp"
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def _load_video_safely(self, video_path: str) -> VideoFileClip:
        """
        安全加载视频，处理 MoviePy 解析问题

        某些视频文件包含会导致 MoviePy 解析失败的章节信息，
        此方法会先用 ffmpeg 去除有问题的元数据。

        Args:
            video_path: 视频路径

        Returns:
            VideoFileClip 对象
        """
        try:
            # 首先尝试直接加载
            return VideoFileClip(video_path)
        except (IOError, IndexError) as e:
            print(f"  [提示] 视频元数据解析问题，使用 ffmpeg 预处理...")
            print(f"  [详情] {e}")

            # 使用 ffmpeg 去除有问题的元数据
            video_path_obj = Path(video_path)
            temp_video_path = self.temp_dir / f"fixed_{video_path_obj.name}"

            # 使用 ffmpeg 重新编码，去除章节等有问题的元数据
            cmd = [
                "ffmpeg", "-y",
                "-i", video_path,
                "-c", "copy",  # 复制流，不重新编码
                "-map_metadata", "-1",  # 去除全局元数据
                "-movflags", "faststart",
                str(temp_video_path)
            ]

            try:
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )

                if result.returncode == 0 and temp_video_path.exists():
                    print(f"  [完成] 视频预处理完成")
                    clip = VideoFileClip(str(temp_video_path))
                    # 标记需要清理临时文件
                    clip._temp_file = str(temp_video_path)
                    return clip
                else:
                    raise RuntimeError(f"ffmpeg 处理失败: {result.stderr}")
            except Exception as ffmpeg_error:
                print(f"  [警告] ffmpeg 预处理失败: {ffmpeg_error}")
                # 尝试更简单的方式：只复制视频流
                simpler_temp = self.temp_dir / f"simple_{video_path_obj.name}"
                cmd_simple = [
                    "ffmpeg", "-y",
                    "-i", video_path,
                    "-c", "copy",
                    "-vn",  # 不复制数据流
                    str(simpler_temp)
                ]
                subprocess.run(cmd_simple, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

                if simpler_temp.exists():
                    print(f"  [完成] 使用简化方式处理视频")
                    clip = VideoFileClip(str(simpler_temp))
                    clip._temp_file = str(simpler_temp)
                    return clip

                # 如果都失败，重新抛出原始错误
                raise e

    def _cleanup_temp_video(self, video_clip):
        """清理临时视频文件（如果存在）"""
        if hasattr(video_clip, '_temp_file'):
            temp_file = Path(video_clip._temp_file)
            if temp_file.exists():
                try:
                    temp_file.unlink()
                    print(f"  [清理] 删除临时视频: {temp_file.name}")
                except Exception as e:
                    print(f"  [警告] 清理临时文件失败: {e}")

    def _apply_volume(self, audio_clip, factor: float):
        """应用音量调整（兼容不同版本 MoviePy）"""
        if MOVIEPY_VERSION == 2:
            # MoviePy 2.x 使用 with_effects
            return audio_clip.with_effects([afx.MultiplyVolume(factor)])
        else:
            # MoviePy 1.x 使用 fx
            return audio_clip.fx(volumex_func, factor)

    def _adjust_volume(self, audio_clip, factor: float):
        """调整音量（兼容不同版本 MoviePy）"""
        if factor == 1.0:
            return audio_clip
        return self._apply_volume(audio_clip, factor)

    def _set_audio(self, video_clip, audio_clip):
        """设置视频音频（兼容不同版本 MoviePy）"""
        if MOVIEPY_VERSION == 2:
            return video_clip.with_audio(audio_clip)
        else:
            return video_clip.set_audio(audio_clip)

    def assemble_with_commentary(
        self,
        video_path: str,
        commentary_audio_path: str,
        output_path: Optional[str] = None
    ) -> str:
        """
        将原视频与完整解说音频合成

        Args:
            video_path: 原视频路径
            commentary_audio_path: 解说音频路径
            output_path: 输出文件路径（可选）

        Returns:
            输出文件路径
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        if not os.path.exists(commentary_audio_path):
            raise FileNotFoundError(f"音频文件不存在: {commentary_audio_path}")

        # 生成输出路径
        if output_path is None:
            video_name = Path(video_path).stem
            output_path = str(self.output_dir / f"{video_name}_with_commentary.mp4")

        print(f"正在加载视频: {video_path}")
        video_clip = self._load_video_safely(video_path)

        print(f"正在加载解说音频: {commentary_audio_path}")
        commentary_audio = AudioFileClip(commentary_audio_path)

        # 调整解说音频长度以匹配视频
        video_duration = video_clip.duration
        if commentary_audio.duration < video_duration:
            # 如果解说较短，循环播放
            print(f"解说音频 ({commentary_audio.duration:.2f}s) 短于视频，将循环播放")
            # MoviePy 1.x 使用 audio_loop 效果，2.x 使用 loop 方法
            if MOVIEPY_VERSION == 2:
                commentary_audio = commentary_audio.loop(duration=video_duration)
            else:
                # 计算需要循环的次数
                n_loops = int(video_duration / commentary_audio.duration) + 1
                commentary_audio = commentary_audio.fx(audio_loop.audio_loop, n_loops)
                # 裁剪到视频长度
                commentary_audio = commentary_audio.subclip(0, video_duration)
        elif commentary_audio.duration > video_duration:
            # 如果解说较长，裁剪
            print(f"解说音频 ({commentary_audio.duration:.2f}s) 长于视频，将裁剪")
            commentary_audio = commentary_audio.subclip(0, video_duration)

        # 处理原视频音频
        final_audio = None
        if video_clip.audio is not None:
            # 降低原视频音量
            original_audio = self._apply_volume(video_clip.audio, self.original_volume)

            # 调整解说音量
            commentary_audio_adjusted = self._adjust_volume(commentary_audio, self.commentary_volume)

            # 叠加音频
            final_audio = CompositeAudioClip([
                original_audio,
                commentary_audio_adjusted
            ])
        else:
            # 原视频无音频，直接使用解说
            final_audio = self._adjust_volume(commentary_audio, self.commentary_volume)

        # 设置最终音频
        final_video = self._set_audio(video_clip, final_audio)

        # 导出视频
        print(f"正在导出视频: {output_path}")
        final_video.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            verbose=False,
            logger=None
        )

        # 释放资源
        video_clip.close()
        commentary_audio.close()
        final_video.close()
        self._cleanup_temp_video(video_clip)

        print(f"视频合成完成: {output_path}")
        return output_path

    def assemble_with_segments(
        self,
        video_path: str,
        audio_segments: List[SegmentAudio],
        output_path: Optional[str] = None
    ) -> str:
        """
        将原视频与分段解说音频合成（时间对齐）

        Args:
            video_path: 原视频路径
            audio_segments: 音频片段列表
            output_path: 输出文件路径（可选）

        Returns:
            输出文件路径
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")

        # 生成输出路径
        if output_path is None:
            video_name = Path(video_path).stem
            output_path = str(self.output_dir / f"{video_name}_with_commentary.mp4")

        print(f"正在加载视频: {video_path}")
        video_clip = self._load_video_safely(video_path)
        video_duration = video_clip.duration

        # 创建音频时间轴
        audio_clips = []

        # 添加原视频音频（降低音量作为背景音）
        if video_clip.audio is not None:
            original_audio = self._apply_volume(video_clip.audio, self.original_volume)
            audio_clips.append(original_audio)

        # 添加解说音频片段
        for seg in audio_segments:
            if not os.path.exists(seg.audio_path):
                print(f"警告: 音频文件不存在，跳过: {seg.audio_path}")
                continue

            seg_audio = AudioFileClip(seg.audio_path)

            # 在指定时间位置放置音频（兼容不同版本 MoviePy）
            if MOVIEPY_VERSION == 2:
                positioned_audio = seg_audio.with_start(seg.start_time)
            else:
                positioned_audio = seg_audio.set_start(seg.start_time)

            positioned_audio = self._adjust_volume(positioned_audio, self.commentary_volume)
            audio_clips.append(positioned_audio)

            print(f"  添加音频片段: {seg.start_time:.2f}s - {seg.start_time + seg.duration:.2f}s")

        # 合成音频
        if audio_clips:
            final_audio = CompositeAudioClip(audio_clips)
        else:
            final_audio = None

        # 设置最终音频
        final_video = self._set_audio(video_clip, final_audio)

        # 导出视频
        print(f"正在导出视频: {output_path}")
        final_video.write_videofile(
            output_path,
            codec="libx264",
            audio_codec="aac",
            verbose=False,
            logger=None
        )

        # 释放资源
        video_clip.close()
        final_video.close()
        self._cleanup_temp_video(video_clip)

        print(f"视频合成完成: {output_path}")
        return output_path


def main():
    """测试视频合成器"""
    assembler = VideoAssembler()

    # 测试合成
    test_video = "test_video.mp4"
    test_audio = "temp_audio/commentary_audio.mp3"

    if os.path.exists(test_video) and os.path.exists(test_audio):
        output = assembler.assemble_with_commentary(
            video_path=test_video,
            commentary_audio_path=test_audio
        )
        print(f"\n合成完成: {output}")
    else:
        print("测试文件不存在，跳过测试")
        print(f"需要: {test_video}, {test_audio}")


if __name__ == "__main__":
    main()
