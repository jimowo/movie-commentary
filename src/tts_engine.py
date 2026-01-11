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

        # 获取音频时长（简化处理，实际可能需要用 librosa 或其他库）
        # Edge-TTS 不直接返回时长，这里返回估算值
        estimated_duration = len(text) * 0.15  # 粗略估算：每个字约 0.15 秒

        return estimated_duration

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
