#!/usr/bin/env python3
"""
影视解说自动生成工具 - 主入口
基于 GLM-4.6V 视觉理解，自动分析视频并生成解说
"""
import argparse
import sys
import os
from pathlib import Path
import yaml

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from src.video_processor import VideoProcessor, KeyFrame
from src.glm_client import GLMVisionClient, AnalysisResult
from src.commentary_generator import CommentaryGenerator, FullCommentary
from src.tts_engine import EdgeTTSEngine, AudioSegment
from src.video_assembler import VideoAssembler, SegmentAudio
from src.commentary_optimizer import CommentaryOptimizer


class MovieCommentaryGenerator:
    """影视解说生成器主类"""

    def __init__(self, config_path: str = "config/config.yaml"):
        """
        初始化生成器

        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self._setup_modules()

    def _load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        config_file = Path(config_path)
        if not config_file.exists():
            print(f"警告: 配置文件不存在: {config_path}")
            print("将使用默认配置")
            return self._get_default_config()

        with open(config_file, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _get_default_config(self) -> dict:
        """获取默认配置"""
        return {
            "glm": {
                "api_key": os.getenv("GLM_API_KEY", ""),
                "base_url": "https://open.bigmodel.cn/api/paas/v4/",
                "model": "glm-4v-plus",
                "temperature": 0.7,
                "max_tokens": 500
            },
            "video": {
                "frame_interval": 10,
                "output_fps": 30,
                "max_frames": 50
            },
            "tts": {
                "voice": "zh-CN-XiaoxiaoNeural",
                "rate": "+0%",
                "volume": "+0%",
                "pitch": "+0Hz"
            },
            "commentary": {
                "style": "humorous",
                "max_length": 100
            },
            "paths": {
                "temp_frames": "temp_frames",
                "temp_audio": "temp_audio",
                "output": "output"
            },
            "general": {
                "keep_temp_files": False,
                "verbose": True
            }
        }

    def _setup_modules(self):
        """初始化各功能模块"""
        # 配置路径
        self.paths = self.config.get("paths", {})
        self.temp_frames_dir = self.paths.get("temp_frames", "temp_frames")
        self.temp_audio_dir = self.paths.get("temp_audio", "temp_audio")
        self.output_dir = self.paths.get("output", "output")

        # 创建必要的目录
        Path(self.temp_frames_dir).mkdir(parents=True, exist_ok=True)
        Path(self.temp_audio_dir).mkdir(parents=True, exist_ok=True)
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

        # 初始化视频处理器
        video_config = self.config.get("video", {})
        self.video_processor = VideoProcessor(
            frame_interval=video_config.get("frame_interval", 10),
            max_frames=video_config.get("max_frames", 50),
            temp_dir=self.temp_frames_dir
        )

        # 初始化 GLM 客户端
        glm_config = self.config.get("glm", {})
        api_key = glm_config.get("api_key", "")
        if not api_key:
            api_key = os.getenv("GLM_API_KEY", "")
        if not api_key:
            raise ValueError(
                "GLM API Key 未配置！请在 config.yaml 中设置 api_key，"
                "或设置环境变量 GLM_API_KEY"
            )

        self.glm_client = GLMVisionClient(
            api_key=api_key,
            base_url=glm_config.get("base_url", "https://open.bigmodel.cn/api/paas/v4/"),
            model=glm_config.get("model", "glm-4v-plus"),
            temperature=glm_config.get("temperature", 0.7),
            max_tokens=glm_config.get("max_tokens", 500)
        )

        # 初始化解说生成器
        self.commentary_generator = CommentaryGenerator(config_path=None)

        # 初始化 TTS 引擎
        tts_config = self.config.get("tts", {})
        self.tts_engine = EdgeTTSEngine(
            voice=tts_config.get("voice", "zh-CN-XiaoxiaoNeural"),
            rate=tts_config.get("rate", "+0%"),
            volume=tts_config.get("volume", "+0%"),
            pitch=tts_config.get("pitch", "+0Hz"),
            temp_dir=self.temp_audio_dir
        )

        # 初始化视频合成器
        self.video_assembler = VideoAssembler(
            original_volume=0.2,
            commentary_volume=1.0,
            output_dir=self.output_dir
        )

    def generate_commentary(
        self,
        video_path: str,
        style: str = None,
        output_path: str = None,
        voice: str = None,
        skip_assembly: bool = False
    ) -> dict:
        """
        生成影视解说

        Args:
            video_path: 输入视频路径
            style: 解说风格 (humorous/narrative/analytical)
            output_path: 输出文件路径
            voice: TTS 语音角色
            skip_assembly: 是否跳过视频合成（只生成解说文案和音频）

        Returns:
            生成结果字典
        """
        print("=" * 60)
        print("影视解说自动生成工具")
        print("=" * 60)

        # 验证视频文件
        if not Path(video_path).exists():
            raise FileNotFoundError(f"视频文件不存在: {video_path}")

        video_name = Path(video_path).stem

        # 第一步: 提取关键帧
        print("\n[1/5] 提取视频关键帧...")
        keyframes = self.video_processor.extract_keyframes(video_path, video_name)
        print(f"  [完成] 提取了 {len(keyframes)} 个关键帧")

        # 第二步: GLM-4V 分析
        print("\n[2/5] 使用 GLM-4V 分析画面生成解说...")
        style_prompt = self.commentary_generator.get_style_prompt(style)

        image_paths = [kf.image_path for kf in keyframes]
        timestamps = [kf.timestamp for kf in keyframes]

        # 获取视频信息
        video_info = self.video_processor.get_video_info(video_path)

        # 检查是否使用连贯分析模式
        use_continuity_mode = self.config.get("glm", {}).get("use_story_continuity", True)

        if use_continuity_mode and len(keyframes) > 1:
            # 使用连贯分析模式（一次性分析所有帧，生成连贯解说）
            analysis_results = self.glm_client.analyze_frames_with_story_continuity(
                image_paths=image_paths,
                timestamps=timestamps,
                style_prompt=style_prompt,
                max_length=self.config.get("commentary", {}).get("max_length", 100)
            )
        else:
            # 使用逐帧分析模式（每帧独立分析）
            analysis_results = self.glm_client.analyze_frames_with_context(
                image_paths=image_paths,
                timestamps=timestamps,
                style_prompt=style_prompt,
                max_length=self.config.get("commentary", {}).get("max_length", 100)
            )

        # 转换为字典格式
        analysis_dicts = [
            {
                "timestamp": r.timestamp,
                "commentary": r.commentary,
                "frame_index": r.frame_index
            }
            for r in analysis_results
        ]

        # 2.5步: 优化解说内容（根据视频时长精简）
        print("\n[2.5/5] 优化解说内容以匹配视频时长...")
        enable_optimization = self.config.get("commentary", {}).get("enable_optimization", True)

        if enable_optimization:
            target_chars_per_second = self.config.get("commentary", {}).get("target_chars_per_second", 8.0)
            optimizer = CommentaryOptimizer(target_chars_per_second=target_chars_per_second)

            optimized_analysis = optimizer.optimize_commentary(
                commentary_segments=analysis_dicts,
                video_duration=video_info["duration"]
            )

            # 打印优化报告
            optimizer.print_optimization_report(optimized_analysis)

            # 使用优化后的内容
            analysis_dicts = optimized_analysis

        # 第三步: 生成完整解说
        print("\n[3/5] 整合解说文案...")
        full_commentary = self.commentary_generator.generate_from_analysis_results(
            analysis_results=analysis_dicts,
            video_duration=video_info["duration"],
            style=style or self.config.get("commentary", {}).get("style", "humorous")
        )
        print(f"  [完成] 生成了 {len(full_commentary.segments)} 段解说")

        # 保存解说文案
        commentary_text_path = Path(self.output_dir) / f"{video_name}_commentary.txt"
        srt_path = Path(self.output_dir) / f"{video_name}_subtitles.srt"
        with open(commentary_text_path, "w", encoding="utf-8") as f:
            f.write(full_commentary.to_text())
        with open(srt_path, "w", encoding="utf-8") as f:
            f.write(full_commentary.to_srt_format())
        print(f"  [完成] 解说文案已保存: {commentary_text_path}")
        print(f"  [完成] 字幕文件已保存: {srt_path}")

        # 第四步: 生成语音（分段生成，可测量实际时长）
        print("\n[4/5] 生成解说语音（分段）...")

        if voice:
            self.tts_engine.set_voice(voice)

        # 准备分段数据
        segments_data = []
        for seg in full_commentary.segments:
            segments_data.append({
                "text": seg.text,
                "start_time": seg.start_time
            })

        # 生成分段音频
        def progress_callback(current, total, text):
            print(f"\r  进度: {current}/{total} - {text}", end="")

        audio_segments = self.tts_engine.generate_commentary_audio(
            segments=segments_data,
            output_prefix=f"{video_name}_commentary",
            callback=progress_callback
        )

        print()  # 换行

        # 计算总音频时长
        total_audio_duration = sum(seg.duration for seg in audio_segments)
        print(f"  [完成] 生成了 {len(audio_segments)} 段音频")
        print(f"  [信息] 总音频时长: {total_audio_duration:.2f} 秒")
        print(f"  [信息] 视频时长: {video_info['duration']:.2f} 秒")

        if total_audio_duration > video_info['duration']:
            print(f"  [警告] 音频时长超出视频 {total_audio_duration - video_info['duration']:.2f} 秒")
            print(f"  [提示] 将在合成时自动裁剪超出部分")

        # 第五步: 视频合成（使用分段对齐）
        final_video_path = None
        if not skip_assembly:
            print("\n[5/5] 合成最终视频（分段对齐）...")
            if output_path is None:
                video_output = str(Path(self.output_dir) / f"{video_name}_with_commentary.mp4")
            else:
                video_output = output_path

            # 准备分段音频数据
            segment_audio_list = []
            for audio_seg in audio_segments:
                segment_audio_list.append(SegmentAudio(
                    audio_path=audio_seg.audio_path,
                    start_time=audio_seg.start_time,
                    duration=audio_seg.duration
                ))

            # 使用分段合成方法
            final_video_path = self.video_assembler.assemble_with_segments(
                video_path=video_path,
                audio_segments=segment_audio_list,
                output_path=video_output
            )
            print(f"  [完成] 最终视频已保存: {final_video_path}")

        # 清理临时文件
        if not self.config.get("general", {}).get("keep_temp_files", False):
            print("\n清理临时文件...")
            self.video_processor.cleanup_temp_files(keep_files=False)
            # 注意：不清理 audio，因为可能需要用于其他用途
            # self.tts_engine.cleanup_temp_files(keep_files=False)

        print("\n" + "=" * 60)
        print("[完成] 解说生成完成！")
        print("=" * 60)

        return {
            "video_path": final_video_path,
            "audio_path": None,  # 分段音频，无单一文件
            "commentary_text": str(commentary_text_path),
            "srt_path": str(srt_path),
            "segments_count": len(full_commentary.segments),
            "total_audio_duration": total_audio_duration
        }


def main():
    """命令行入口"""
    parser = argparse.ArgumentParser(
        description="影视解说自动生成工具 - 基于 GLM-4.6V",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 基本用法
  python main.py --input video.mp4

  # 指定风格和输出
  python main.py --input video.mp4 --style humorous --output result.mp4

  # 指定语音角色
  python main.py --input video.mp4 --voice yunxi

  # 只生成解说文案和音频，不合成视频
  python main.py --input video.mp4 --skip-assembly

风格选项:
  humorous   - 搞笑吐槽风格（默认）
  narrative  - 剧情解说风格
  analytical - 深度分析风格

语音角色 (常用):
  xiaoxiao   - 女声，温柔（默认）
  yunxi      - 男声，温暖
  yunjian    - 男声，稳重
  xiaoyi     - 女声，活泼
        """
    )

    parser.add_argument(
        "-i", "--input",
        required=True,
        help="输入视频文件路径"
    )
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="输出文件路径（默认: output/<视频名>_with_commentary.mp4）"
    )
    parser.add_argument(
        "-s", "--style",
        choices=["humorous", "narrative", "analytical"],
        default=None,
        help="解说风格（默认从配置文件读取）"
    )
    parser.add_argument(
        "-v", "--voice",
        choices=list(EdgeTTSEngine.list_available_voices().keys()) + ["custom"],
        default=None,
        help="TTS 语音角色（默认从配置文件读取）"
    )
    parser.add_argument(
        "--skip-assembly",
        action="store_true",
        help="跳过视频合成，只生成解说文案和音频"
    )
    parser.add_argument(
        "-c", "--config",
        default="config/config.yaml",
        help="配置文件路径（默认: config/config.yaml）"
    )

    args = parser.parse_args()

    try:
        generator = MovieCommentaryGenerator(config_path=args.config)
        result = generator.generate_commentary(
            video_path=args.input,
            style=args.style,
            output_path=args.output,
            voice=args.voice,
            skip_assembly=args.skip_assembly
        )

        print("\n生成结果:")
        for key, value in result.items():
            print(f"  {key}: {value}")

        return 0

    except Exception as e:
        print(f"\n错误: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
