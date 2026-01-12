"""
Edge-TTS 语音合成引擎 - 将解说文案转换为语音
"""

import asyncio
import edge_tts
from pathlib import Path
from typing import List, Dict
from dataclasses import dataclass


@dataclass
class AudioSegment:
    """音频片段"""

    text: str  # 原始文本
    audio_path: str  # 音频文件路径
    duration: float  # 时长（秒）
    start_time: float  # 在完整解说中的开始时间


class EdgeTTSEngine:
    """Edge-TTS 语音合成引擎"""

    # 可用的中文语音
    AVAILABLE_VOICES = {
        "xiaoxiao": "zh-CN-XiaoxiaoNeural",  # 女声，温柔
        "yunxi": "zh-CN-YunxiNeural",  # 男声，温暖
        "yunjian": "zh-CN-YunjianNeural",  # 男声，稳重
        "xiaoyi": "zh-CN-XiaoyiNeural",  # 女声，活泼
        "yunyang": "zh-CN-YunyangNeural",  # 男声，年轻
        "xiaobei": "zh-CN-XiaobeiNeural",  # 女声，可爱
        "xiaohan": "zh-CN-XiaohanNeural",  # 女声，成熟
        "xiaomeng": "zh-CN-XiaomengNeural",  # 女声，亲切
        "xiaoxuan": "zh-CN-XiaoxuanNeural",  # 女声，甜美
        "xiaoyou": "zh-CN-XiaoyouNeural",  # 女声，儿童
        "xiaochen": "zh-CN-XiaochenNeural",  # 女声，清新
    }

    def __init__(
        self,
        voice: str = "zh-CN-YunyangNeural",
        rate: str = "+0%",
        volume: str = "+0%",
        pitch: str = "+0Hz",
        temp_dir: str = "temp_audio",
    ):
        """
        初始化 Edge-TTS 引擎

        Args:
            voice: 语音角色名称
            rate: 语速调整 (如 "+10%", "-20%")
            volume: 音量调整 (如 "+10%", "-20%")
            pitch: 音调调整 (如 "+10Hz", "-50Hz")
            temp_dir: 临时音频保存目录
        """
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.pitch = pitch
        self.temp_dir = Path(temp_dir)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    def set_voice(self, voice_name: str):
        """
        设置语音角色

        Args:
            voice_name: 语音名称 (如 "xiaoxiao", "yunxi")
        """
        if voice_name in self.AVAILABLE_VOICES:
            self.voice = self.AVAILABLE_VOICES[voice_name]
        else:
            # 假设用户直接传入完整语音ID
            self.voice = voice_name

    def _measure_audio_duration(self, audio_path: str) -> float:
        """
        实际测量音频文件时长

        Args:
            audio_path: 音频文件路径

        Returns:
            音频时长（秒），测量失败返回 0
        """
        try:
            # 尝试使用 MoviePy 测量
            try:
                from moviepy.editor import AudioFileClip
                audio_clip = AudioFileClip(audio_path)
                duration = audio_clip.duration
                audio_clip.close()
                return duration
            except Exception:
                pass

            # 回退方案：使用 librosa（如果已安装）
            try:
                import librosa
                y, sr = librosa.load(audio_path, sr=None)
                duration = len(y) / sr
                return duration
            except Exception:
                pass

            # 如果都失败，返回 0 表示需要回退到估算
            return 0.0
        except Exception:
            return 0.0

    async def _text_to_speech_async(self, text: str, output_path: str) -> float:
        """
        异步将文本转换为语音

        Args:
            text: 要转换的文本
            output_path: 输出音频文件路径

        Returns:
            音频时长（秒）
        """
        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=self.rate,
            volume=self.volume,
            pitch=self.pitch,
        )

        # 使用 save 方法，Edge-TTS 会自动处理格式
        await communicate.save(output_path)

        # 实际测量音频时长
        actual_duration = self._measure_audio_duration(output_path)

        if actual_duration > 0:
            return actual_duration
        else:
            # 回退到估算（根据语速调整）
            # rate="+50%" 时约 0.12s/字，rate="+0%" 时约 0.18s/字
            base_rate = 0.18  # 基础语速
            if "+50%" in self.rate or "+100%" in self.rate:
                base_rate = 0.12
            elif "+20%" in self.rate or "+30%" in self.rate:
                base_rate = 0.15
            return len(text) * base_rate

    def text_to_speech(self, text: str, output_path: str) -> float:
        """
        将文本转换为语音（同步包装）

        Args:
            text: 要转换的文本
            output_path: 输出音频文件路径

        Returns:
            音频时长（秒）
        """
        return asyncio.run(self._text_to_speech_async(text, output_path))

    async def _text_to_audio_stream_async(self, text: str) -> tuple[bytes, float]:
        """
        异步将文本转换为音频流

        Args:
            text: 要转换的文本

        Returns:
            (音频数据bytes, 估算时长)
        """
        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=self.rate,
            volume=self.volume,
            pitch=self.pitch,
        )

        audio_data = b""
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_data += chunk["data"]

        estimated_duration = len(text) * 0.4  # 粗略估算

        return audio_data, estimated_duration

    def text_to_audio_stream(self, text: str) -> tuple[bytes, float]:
        """
        将文本转换为音频流（同步包装）

        Args:
            text: 要转换的文本

        Returns:
            (音频数据bytes, 估算时长)
        """
        return asyncio.run(self._text_to_audio_stream_async(text))

    def generate_commentary_audio(
        self, segments: List[Dict], output_prefix: str = "commentary", callback=None
    ) -> List[AudioSegment]:
        """
        为解说文案生成语音

        Args:
            segments: 解说片段列表，每个包含 {text, start_time}
            output_prefix: 输出文件前缀
            callback: 进度回调函数

        Returns:
            音频片段列表
        """
        audio_segments = []
        total = len(segments)

        for i, seg in enumerate(segments):
            text = seg.get("text", "")
            start_time = seg.get("start_time", 0.0)

            if not text:
                continue

            # 生成文件名
            output_path = str(self.temp_dir / f"{output_prefix}_seg_{i:03d}.mp3")

            # 转换为语音
            duration = self.text_to_speech(text, output_path)

            audio_seg = AudioSegment(
                text=text,
                audio_path=output_path,
                duration=duration,
                start_time=start_time,
            )
            audio_segments.append(audio_seg)

            if callback:
                callback(i + 1, total, text[:20] + "...")

        return audio_segments

    def generate_full_commentary_audio(
        self, full_text: str, output_path: str = "output/commentary_audio.mp3"
    ) -> float:
        """
        生成完整解说的语音

        Args:
            full_text: 完整解说文本
            output_path: 输出文件路径

        Returns:
            音频时长（秒）
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        return self.text_to_speech(full_text, str(output_file))

    @staticmethod
    def list_available_voices() -> Dict[str, str]:
        """获取所有可用的中文语音"""
        return EdgeTTSEngine.AVAILABLE_VOICES.copy()

    def cleanup_temp_files(self, keep_files: bool = False):
        """
        清理临时音频文件

        Args:
            keep_files: 是否保留临时文件
        """
        if not keep_files and self.temp_dir.exists():
            for file in self.temp_dir.glob("*.mp3"):
                file.unlink()
            print(f"已清理临时音频文件: {self.temp_dir}")


async def get_all_voices():
    """获取 Edge-TTS 所有可用语音（用于调试）"""
    voices = await edge_tts.list_voices()
    zh_voices = [v for v in voices if v["Locale"].startswith("zh")]
    for v in zh_voices:
        print(f"{v['Name']}: {v['FriendlyName']}")


def main():
    """测试 Edge-TTS 引擎"""
    engine = EdgeTTSEngine()

    # 测试语音列表
    print("=== 可用的中文语音 ===")
    for name, voice_id in engine.list_available_voices().items():
        print(f"  {name}: {voice_id}")

    # 测试语音合成
    test_text = "大家好，欢迎来到我的影视解说频道。今天我们来看一部精彩的电影。"
    output_path = "temp_audio/test_output.mp3"

    print(f"\n正在生成测试语音: {test_text}")
    duration = engine.text_to_speech(test_text, output_path)
    print(f"完成！音频已保存到: {output_path}")
    print(f"估算时长: {duration:.2f} 秒")


if __name__ == "__main__":
    main()
