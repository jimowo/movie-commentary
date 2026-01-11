"""
解说文案生成器 - 整合 GLM-4V 分析结果，生成完整解说文案
"""
import yaml
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class CommentarySegment:
    """解说片段"""
    start_time: float  # 开始时间（秒）
    end_time: float  # 结束时间（秒）
    text: str  # 解说文案
    frame_index: int  # 对应帧索引


@dataclass
class FullCommentary:
    """完整解说文案"""
    segments: List[CommentarySegment]  # 解说片段列表
    total_duration: float  # 总时长
    style: str  # 解说风格
    raw_text: str  # 纯文本格式

    def to_text(self) -> str:
        """转换为纯文本格式"""
        lines = []
        for seg in self.segments:
            lines.append(f"[{seg.start_time:.1f}s-{seg.end_time:.1f}s] {seg.text}")
        return "\n".join(lines)

    def to_srt_format(self) -> str:
        """转换为 SRT 字幕格式"""
        srt_lines = []
        for i, seg in enumerate(self.segments, 1):
            # SRT 时间格式: 00:00:00,000 --> 00:00:00,000
            start_srt = _seconds_to_srt_time(seg.start_time)
            end_srt = _seconds_to_srt_time(seg.end_time)
            srt_lines.append(f"{i}")
            srt_lines.append(f"{start_srt} --> {end_srt}")
            srt_lines.append(seg.text)
            srt_lines.append("")
        return "\n".join(srt_lines)


def _seconds_to_srt_time(seconds: float) -> str:
    """将秒数转换为 SRT 时间格式"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


class CommentaryGenerator:
    """解说文案生成器"""

    # 支持的解说风格
    STYLES = {
        "humorous": "搞笑吐槽风格",
        "narrative": "剧情解说风格",
        "analytical": "深度分析风格"
    }

    # 风格提示词
    STYLE_PROMPTS = {
        "humorous": """你是一位幽默风趣的影视解说员，擅长用轻松吐槽的风格解说电影/电视剧。
特点：
- 用轻松、搞笑、吐槽的方式描述场景
- 可以加入一些网络流行语和搞笑比喻
- 解说要生动有趣，让观众听得开心
- 善于发现槽点和笑点""",

        "narrative": """你是一位专业的影视解说员，擅长客观、清晰地讲述剧情。
特点：
- 用客观准确的语言描述场景和剧情发展
- 解说要条理清晰，让观众了解故事脉络
- 关注故事主线和关键情节
- 语言简洁明了""",

        "analytical": """你是一位深度的影视分析评论员，擅长从人物、情节、隐喻等角度分析影视作品。
特点：
- 从人物表情、动作、场景布置等细节中挖掘深层含义
- 分析人物的内心活动和动机
- 探讨导演的拍摄手法和艺术表达
- 解说要有深度，让观众理解作品的艺术价值"""
    }

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化解说生成器

        Args:
            config_path: 配置文件路径（可选）
        """
        self.config = self._load_config(config_path)
        self.style = self.config.get("commentary", {}).get("style", "humorous")
        self.max_length = self.config.get("commentary", {}).get("max_length", 100)

    def _load_config(self, config_path: Optional[str]) -> Dict:
        """加载配置文件"""
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config" / "config.yaml"

        config_file = Path(config_path)
        if config_file.exists():
            with open(config_file, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return {}

    def get_style_prompt(self, style: Optional[str] = None) -> str:
        """
        获取指定风格的提示词

        Args:
            style: 风格名称，不指定则使用默认风格

        Returns:
            风格提示词
        """
        if style is None:
            style = self.style

        if style not in self.STYLES:
            raise ValueError(f"不支持的风格: {style}，支持的风格: {list(self.STYLES.keys())}")

        base_prompt = self.STYLE_PROMPTS.get(style, self.STYLE_PROMPTS["humorous"])

        # 如果配置文件中有自定义提示词，优先使用
        custom_prompts = self.config.get("commentary", {}).get("style_prompts", {})
        if style in custom_prompts:
            base_prompt = custom_prompts[style]

        return base_prompt

    def generate_from_analysis_results(
        self,
        analysis_results: List[Dict],
        video_duration: float,
        style: Optional[str] = None
    ) -> FullCommentary:
        """
        从 GLM-4V 分析结果生成完整解说

        Args:
            analysis_results: GLM-4V 分析结果列表
                每个结果包含: {timestamp: float, commentary: str, frame_index: int}
            video_duration: 视频总时长
            style: 解说风格

        Returns:
            完整解说对象
        """
        if style is None:
            style = self.style

        segments = []
        total_results = len(analysis_results)

        for i, result in enumerate(analysis_results):
            timestamp = result.get("timestamp", 0)
            commentary = result.get("commentary", "")
            frame_index = result.get("frame_index", i)

            # 计算结束时间
            if i < total_results - 1:
                next_timestamp = analysis_results[i + 1].get("timestamp", timestamp + 10)
                end_time = (timestamp + next_timestamp) / 2  # 取中间点
            else:
                end_time = min(video_duration, timestamp + 15)  # 最后一段15秒

            segment = CommentarySegment(
                start_time=timestamp,
                end_time=end_time,
                text=commentary,
                frame_index=frame_index
            )
            segments.append(segment)

        # 生成纯文本
        raw_text = self._generate_raw_text(segments)

        return FullCommentary(
            segments=segments,
            total_duration=video_duration,
            style=style,
            raw_text=raw_text
        )

    def _generate_raw_text(self, segments: List[CommentarySegment]) -> str:
        """生成纯文本格式的解说"""
        lines = []
        for seg in segments:
            lines.append(seg.text)
        return " ".join(lines)

    def optimize_commentary_flow(self, commentary: FullCommentary) -> FullCommentary:
        """
        优化解说文案的流畅性

        Args:
            commentary: 原始解说

        Returns:
            优化后的解说
        """
        # 这里可以添加文案优化逻辑
        # 例如：去除重复内容、衔接不自然的句子等
        # 目前保持原样返回
        return commentary

    def merge_short_segments(
        self,
        commentary: FullCommentary,
        min_duration: float = 3.0
    ) -> FullCommentary:
        """
        合并过短的解说片段

        Args:
            commentary: 原始解说
            min_duration: 最小时长（秒）

        Returns:
            合并后的解说
        """
        new_segments = []
        i = 0

        while i < len(commentary.segments):
            current_seg = commentary.segments[i]
            duration = current_seg.end_time - current_seg.start_time

            # 如果片段过短且不是最后一个，尝试与下一个合并
            if duration < min_duration and i < len(commentary.segments) - 1:
                next_seg = commentary.segments[i + 1]
                merged_text = f"{current_seg.text} {next_seg.text}"
                merged_seg = CommentarySegment(
                    start_time=current_seg.start_time,
                    end_time=next_seg.end_time,
                    text=merged_text,
                    frame_index=current_seg.frame_index
                )
                new_segments.append(merged_seg)
                i += 2  # 跳过下一个
            else:
                new_segments.append(current_seg)
                i += 1

        commentary.segments = new_segments
        return commentary


def main():
    """测试解说生成器"""
    generator = CommentaryGenerator()

    # 模拟分析结果
    mock_results = [
        {"timestamp": 0.0, "commentary": "影片开场，主角正在匆忙赶路。", "frame_index": 0},
        {"timestamp": 10.0, "commentary": "他终于赶到了火车站，但火车已经开走了。", "frame_index": 1},
        {"timestamp": 20.0, "commentary": "主角无奈地叹了口气，看来只能想别的办法了。", "frame_index": 2},
    ]

    commentary = generator.generate_from_analysis_results(
        analysis_results=mock_results,
        video_duration=60.0,
        style="humorous"
    )

    print("=== 完整解说文案 ===")
    print(commentary.to_text())
    print("\n=== SRT 字幕格式 ===")
    print(commentary.to_srt_format())


if __name__ == "__main__":
    main()
