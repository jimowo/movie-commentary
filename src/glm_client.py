"""
GLM-4.6V API 客户端 - 调用智谱AI视觉模型进行图像分析
"""
import base64
import os
from typing import List, Dict, Optional, Any
from dataclasses import dataclass
import requests
import json


@dataclass
class AnalysisResult:
    """图像分析结果"""
    timestamp: float  # 对应视频时间戳
    frame_index: int  # 帧索引
    commentary: str  # 生成的解说文案
    raw_response: Optional[Dict] = None  # 原始响应


class GLMVisionClient:
    """GLM-4.6V 视觉模型客户端"""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://open.bigmodel.cn/api/paas/v4/",
        model: str = "glm-4v-plus",
        temperature: float = 0.7,
        max_tokens: int = 500
    ):
        """
        初始化 GLM-4V 客户端

        Args:
            api_key: 智谱AI API密钥
            base_url: API基础URL
            model: 模型名称 (glm-4v-plus, glm-4v, etc.)
            temperature: 温度参数
            max_tokens: 最大生成token数
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.api_endpoint = f"{self.base_url}/chat/completions"

    def _encode_image_to_base64(self, image_path: str) -> str:
        """
        将图片文件编码为 Base64

        Args:
            image_path: 图片文件路径

        Returns:
            Base64 编码的字符串
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"图片文件不存在: {image_path}")

        with open(image_path, "rb") as img_file:
            img_data = img_file.read()
            return base64.b64encode(img_data).decode("utf-8")

    def _create_message(self, image_path: str, prompt: str) -> Dict[str, Any]:
        """
        创建 API 消息

        Args:
            image_path: 图片路径
            prompt: 分析提示词

        Returns:
            消息字典
        """
        base64_image = self._encode_image_to_base64(image_path)

        return {
            "role": "user",
            "content": [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{base64_image}"
                    }
                },
                {
                    "type": "text",
                    "text": prompt
                }
            ]
        }

    def analyze_single_frame(
        self,
        image_path: str,
        prompt: str,
        timestamp: float = 0.0,
        frame_index: int = 0
    ) -> AnalysisResult:
        """
        分析单帧图像

        Args:
            image_path: 图片路径
            prompt: 分析提示词
            timestamp: 视频时间戳
            frame_index: 帧索引

        Returns:
            分析结果
        """
        message = self._create_message(image_path, prompt)

        payload = {
            "model": self.model,
            "messages": [message],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(
                self.api_endpoint,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()

            result = response.json()
            commentary = result["choices"][0]["message"]["content"]

            return AnalysisResult(
                timestamp=timestamp,
                frame_index=frame_index,
                commentary=commentary.strip(),
                raw_response=result
            )

        except requests.exceptions.RequestException as e:
            raise Exception(f"API 请求失败: {str(e)}")
        except (KeyError, IndexError) as e:
            raise Exception(f"API 响应解析失败: {str(e)}, 响应: {response.text}")

    def analyze_multiple_frames(
        self,
        image_paths: List[str],
        timestamps: List[float],
        prompt: str,
        callback=None
    ) -> List[AnalysisResult]:
        """
        批量分析多帧图像

        Args:
            image_paths: 图片路径列表
            timestamps: 对应的时间戳列表
            prompt: 分析提示词
            callback: 进度回调函数

        Returns:
            分析结果列表
        """
        if len(image_paths) != len(timestamps):
            raise ValueError("图片路径列表和时间戳列表长度必须一致")

        results = []
        total = len(image_paths)

        for i, (img_path, ts) in enumerate(zip(image_paths, timestamps)):
            try:
                result = self.analyze_single_frame(
                    image_path=img_path,
                    prompt=prompt,
                    timestamp=ts,
                    frame_index=i
                )
                results.append(result)

                if callback:
                    callback(i + 1, total, img_path)

            except Exception as e:
                print(f"警告: 分析第 {i} 帧失败: {str(e)}")
                # 添加一个失败结果
                results.append(AnalysisResult(
                    timestamp=ts,
                    frame_index=i,
                    commentary=f"[分析失败: {str(e)}]"
                ))

        return results

    def analyze_frames_with_context(
        self,
        image_paths: List[str],
        timestamps: List[float],
        style_prompt: str,
        max_length: int = 100
    ) -> List[AnalysisResult]:
        """
        带上下文的批量分析（考虑前后帧）

        Args:
            image_paths: 图片路径列表
            timestamps: 时间戳列表
            style_prompt: 风格提示词
            max_length: 每段最大字数

        Returns:
            分析结果列表
        """
        # 构建完整提示词
        full_prompt = f"""{style_prompt}

请分析这个影视画面，生成一段约 {max_length} 字左右的解说文案。
要求：
1. 描述画面中的人物、场景、动作
2. 推测剧情发展
3. 语言要口语化，适合朗读
4. 直接输出解说文案，不要有开头结尾"""

        def progress_callback(current: int, total: int, path: str):
            percent = (current / total) * 100
            print(f"\r分析进度: {current}/{total} ({percent:.1f}%) - {os.path.basename(path)}", end="")

        results = self.analyze_multiple_frames(
            image_paths=image_paths,
            timestamps=timestamps,
            prompt=full_prompt,
            callback=progress_callback
        )

        print()  # 换行
        return results


def main():
    """测试 GLM-4V 客户端"""
    # 测试配置
    API_KEY = os.getenv("GLM_API_KEY", "your-api-key-here")

    client = GLMVisionClient(
        api_key=API_KEY,
        model="glm-4v-plus"
    )

    # 测试图片
    test_image = "temp_frames/test_frame.jpg"

    if os.path.exists(test_image):
        prompt = """你是一位影视解说员。请描述这个画面中发生的事情，
        用生动有趣的语言解说，大约50字左右。"""

        result = client.analyze_single_frame(
            image_path=test_image,
            prompt=prompt,
            timestamp=10.5,
            frame_index=0
        )

        print(f"\n分析结果:")
        print(f"时间戳: {result.timestamp}s")
        print(f"解说: {result.commentary}")
    else:
        print(f"测试图片不存在: {test_image}")


if __name__ == "__main__":
    main()
