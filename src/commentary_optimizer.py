"""
解说内容优化器 - 根据视频时长智能精简解说内容
"""
from typing import List, Dict
from dataclasses import dataclass


@dataclass
class SegmentBudget:
    """分段预算"""
    start_time: float
    end_time: float
    duration: float
    max_chars: int  # 最大字符数


class CommentaryOptimizer:
    """解说内容优化器"""

    def __init__(self, target_chars_per_second: float = 8.0):
        """
        初始化优化器

        Args:
            target_chars_per_second: 目标语速（字/秒）
                - 默认 8.0 字/秒（考虑 +50% 语速）
                - 可根据实际测试调整
        """
        self.target_chars_per_second = target_chars_per_second

    def calculate_segment_budgets(
        self,
        video_duration: float,
        segment_count: int,
        timestamps: List[float]
    ) -> List[SegmentBudget]:
        """
        计算每个分段的时间预算和字数预算

        Args:
            video_duration: 视频总时长
            segment_count: 分段数量
            timestamps: 每个分段的时间戳列表

        Returns:
            分段预算列表
        """
        budgets = []

        for i in range(segment_count):
            start_time = timestamps[i]

            # 计算结束时间
            if i < segment_count - 1:
                end_time = timestamps[i + 1]
            else:
                end_time = video_duration

            duration = end_time - start_time

            # 计算该分段的最大字符数
            max_chars = int(duration * self.target_chars_per_second)

            budgets.append(SegmentBudget(
                start_time=start_time,
                end_time=end_time,
                duration=duration,
                max_chars=max_chars
            ))

        return budgets

    def truncate_text(self, text: str, max_chars: int) -> str:
        """
        智能截断文本，尽量保持句子完整

        Args:
            text: 原始文本
            max_chars: 最大字符数

        Returns:
            截断后的文本
        """
        if len(text) <= max_chars:
            return text

        # 在接近 max_chars 的句号、问号、感叹号处截断
        truncation_points = ['。', '！', '？', '.', '!', '?']

        # 从 max_chars - 10 开始查找截断点
        search_start = max(0, max_chars - 20)

        for i in range(max_chars, search_start, -1):
            if i < len(text) and text[i] in truncation_points:
                return text[:i + 1]

        # 如果找不到合适的截断点，在逗号处截断
        for i in range(max_chars, search_start, -1):
            if i < len(text) and text[i] in ['，', ',']:
                return text[:i + 1]

        # 最后才直接截断
        return text[:max_chars] + "..."

    def optimize_commentary(
        self,
        commentary_segments: List[Dict],
        video_duration: float
    ) -> List[Dict]:
        """
        优化解说内容，确保总时长不超过视频时长

        Args:
            commentary_segments: 原始解说分段列表
                每个包含: {timestamp, commentary, frame_index}
            video_duration: 视频总时长

        Returns:
            优化后的解说分段列表
        """
        # 边界情况：极短视频只保留第一段
        if video_duration < 5.0 and len(commentary_segments) > 1:
            print(f"  [提示] 极短视频({video_duration:.1f}s)，只保留第一帧解说")
            commentary_segments = [commentary_segments[0]]

        # 提取时间戳
        timestamps = [seg.get("timestamp", 0) for seg in commentary_segments]

        # 计算每个分段的预算
        budgets = self.calculate_segment_budgets(
            video_duration=video_duration,
            segment_count=len(commentary_segments),
            timestamps=timestamps
        )

        # 优化每个分段
        optimized_segments = []

        for i, (seg, budget) in enumerate(zip(commentary_segments, budgets)):
            original_text = seg.get("commentary", "")
            truncated_text = self.truncate_text(
                original_text,
                budget.max_chars
            )

            optimized_segments.append({
                "timestamp": seg.get("timestamp", 0),
                "commentary": truncated_text,
                "frame_index": seg.get("frame_index", i),
                "original_length": len(original_text),
                "optimized_length": len(truncated_text),
                "time_budget": budget.duration,
                "char_budget": budget.max_chars
            })

        return optimized_segments

    def print_optimization_report(self, optimized_segments: List[Dict]):
        """打印优化报告"""
        total_original = sum(seg.get("original_length", 0) for seg in optimized_segments)
        total_optimized = sum(seg.get("optimized_length", 0) for seg in optimized_segments)
        total_budget = sum(seg.get("char_budget", 0) for seg in optimized_segments)

        print("\n=== 内容精简报告 ===")
        print(f"分段数量: {len(optimized_segments)}")
        print(f"原始总字数: {total_original}")
        print(f"精简后字数: {total_optimized}")
        print(f"字数预算: {total_budget}")

        if total_original > 0:
            reduction_ratio = (1 - total_optimized / total_original) * 100
            print(f"精简比例: {reduction_ratio:.1f}%")

        print("\n分段详情:")
        for i, seg in enumerate(optimized_segments):
            print(f"  [{i+1}] {seg.get('timestamp', 0):.1f}s - "
                  f"预算:{seg.get('char_budget', 0)}字, "
                  f"原始:{seg.get('original_length', 0)}字, "
                  f"精简:{seg.get('optimized_length', 0)}字")


def main():
    """测试解说优化器"""
    optimizer = CommentaryOptimizer(target_chars_per_second=8.0)

    # 模拟分析结果
    mock_segments = [
        {"timestamp": 0.0, "commentary": "这是第一段非常长的解说内容，包含了大量的文字描述，需要被精简处理。", "frame_index": 0},
        {"timestamp": 5.0, "commentary": "这是第二段解说内容，同样包含了很多详细的描述性文字。", "frame_index": 1},
        {"timestamp": 10.0, "commentary": "这是第三段解说内容，也是需要被精简的。", "frame_index": 2},
    ]

    video_duration = 15.0

    print("=== 优化前 ===")
    for seg in mock_segments:
        print(f"{seg['timestamp']}s: {seg['commentary']}")

    # 执行优化
    optimized = optimizer.optimize_commentary(mock_segments, video_duration)

    # 打印报告
    optimizer.print_optimization_report(optimized)

    print("\n=== 优化后 ===")
    for seg in optimized:
        print(f"{seg['timestamp']}s: {seg['commentary']}")


if __name__ == "__main__":
    main()
