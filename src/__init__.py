"""
影视解说自动生成工具
基于 GLM-4.6V 视觉理解，自动分析视频并生成解说
"""

__version__ = "1.0.0"
__author__ = "Movie Commentary Team"

from .video_processor import VideoProcessor, KeyFrame
from .glm_client import GLMVisionClient, AnalysisResult
from .commentary_generator import CommentaryGenerator, FullCommentary, CommentarySegment
from .tts_engine import EdgeTTSEngine, AudioSegment
from .video_assembler import VideoAssembler, SegmentAudio

__all__ = [
    "VideoProcessor",
    "KeyFrame",
    "GLMVisionClient",
    "AnalysisResult",
    "CommentaryGenerator",
    "FullCommentary",
    "CommentarySegment",
    "EdgeTTSEngine",
    "AudioSegment",
    "VideoAssembler",
    "SegmentAudio",
]
