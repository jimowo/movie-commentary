# 影视解说自动生成工具

基于 GLM-4.6V 视觉理解能力，自动分析视频内容并生成影视解说的 Python 工具。

## 功能特点

- **智能视频分析**: 使用 GLM-4.6V 视觉模型分析视频关键帧，生成解说文案
- **多种解说风格**: 支持搞笑吐槽、剧情解说、深度分析三种风格
- **免费语音合成**: 集成 Edge-TTS，无需 API Key 即可生成高质量中文语音
- **自动视频合成**: 将原视频与解说音频自动合成为最终视频
- **字幕生成**: 自动生成 SRT 格式字幕文件

## 项目结构

```
movie-commentary/
├── config/
│   └── config.yaml           # 配置文件
├── src/
│   ├── video_processor.py    # 视频处理模块（关键帧提取）
│   ├── glm_client.py         # GLM-4.6V API 客户端
│   ├── commentary_generator.py # 解说文案生成器
│   ├── tts_engine.py         # Edge-TTS 语音合成
│   └── video_assembler.py    # 视频合成模块
├── main.py                   # 主入口
├── requirements.txt          # 依赖包
└── README.md                 # 使用说明
```

## 安装步骤

### 1. 克隆项目

```bash
git clone <项目地址>
cd movie-commentary
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 安装 FFmpeg

MoviePy 依赖 FFmpeg，请确保系统已安装：

**Windows:**
```bash
# 使用 chocolatey
choco install ffmpeg

# 或从官网下载: https://ffmpeg.org/download.html
```

**macOS:**
```bash
brew install ffmpeg
```

**Linux:**
```bash
sudo apt install ffmpeg
```

### 4. 配置 API Key

编辑 `config/config.yaml`，填入你的智谱 AI API Key：

```yaml
glm:
  api_key: "your-glm-api-key-here"  # 在这里填入你的 API Key
```

或者设置环境变量：

```bash
export GLM_API_KEY="your-glm-api-key-here"
```

获取 API Key: [智谱AI开放平台](https://open.bigmodel.cn/)

## 使用方法

### 基本用法

```bash
python main.py --input video.mp4
```

### 指定风格

```bash
# 搞笑吐槽风格（默认）
python main.py --input video.mp4 --style humorous

# 剧情解说风格
python main.py --input video.mp4 --style narrative

# 深度分析风格
python main.py --input video.mp4 --style analytical
```

### 指定输出路径

```bash
python main.py --input video.mp4 --output result.mp4
```

### 指定语音角色

```bash
python main.py --input video.mp4 --voice yunxi
```

可用的语音角色：
- `xiaoxiao` - 女声，温柔（默认）
- `yunxi` - 男声，温暖
- `yunjian` - 男声，稳重
- `xiaoyi` - 女声，活泼
- `xiaobei` - 女声，可爱
- `xiaohan` - 女声，成熟

### 只生成解说文案和音频

```bash
python main.py --input video.mp4 --skip-assembly
```

## 配置说明

`config/config.yaml` 配置文件说明：

```yaml
# GLM-4.6V API 配置
glm:
  api_key: ""              # API 密钥（必填）
  base_url: "https://open.bigmodel.cn/api/paas/v4/"
  model: "glm-4v-plus"     # 模型名称
  temperature: 0.7         # 温度参数
  max_tokens: 500          # 最大生成 token 数

# 视频处理配置
video:
  frame_interval: 10       # 关键帧提取间隔（秒）
  output_fps: 30          # 输出视频帧率
  max_frames: 50          # 最大分析帧数

# TTS 语音合成配置
tts:
  voice: "zh-CN-XiaoxiaoNeural"  # 语音角色
  rate: "+0%"            # 语速调整
  volume: "+0%"          # 音量调整
  pitch: "+0Hz"          # 音调调整

# 解说风格配置
commentary:
  style: "humorous"      # 默认风格
  max_length: 100        # 每段解说最大字数
```

## 工作流程

```
输入视频
    ↓
[1] 提取关键帧 (每10秒)
    ↓
[2] GLM-4.6V 分析画面
    ↓
[3] 生成解说文案
    ↓
[4] Edge-TTS 语音合成
    ↓
[5] 视频音频合成
    ↓
输出视频 + 字幕
```

## 输出文件

运行后会生成以下文件：

- `<视频名>_with_commentary.mp4` - 带解说的完整视频
- `<视频名>_commentary.txt` - 解说文案纯文本
- `<视频名>_subtitles.srt` - SRT 格式字幕文件
- `<视频名>_commentary.mp3` - 解说音频文件

## 依赖包

- `opencv-python` - 视频处理
- `ffmpeg-python` - FFmpeg 封装
- `moviepy` - 视频合成
- `edge-tts` - 微软 Edge TTS
- `zhipuai` - 智谱 AI SDK
- `pyyaml` - 配置文件解析
- `requests` - HTTP 请求
- `tqdm` - 进度条显示

## 注意事项

1. **API 配额**: GLM-4.6V API 有调用配额限制，请注意使用量
2. **视频时长**: 建议处理短视频（< 30 分钟），长视频可能需要较长时间
3. **网络要求**: 需要稳定的网络连接以调用 GLM API 和 Edge-TTS
4. **FFmpeg 要求**: 必须安装 FFmpeg 才能进行视频合成

## 常见问题

### Q: 提示 "GLM API Key 未配置"
A: 请在 `config/config.yaml` 中填入 API Key，或设置环境变量 `GLM_API_KEY`

### Q: 提示 "MoviePy 未安装"
A: 请运行 `pip install moviepy`，并确保系统已安装 FFmpeg

### Q: 生成的视频没有声音
A: 请检查 FFmpeg 是否正确安装，运行 `ffmpeg -version` 测试

### Q: API 调用失败
A: 检查 API Key 是否正确，网络连接是否正常

## 开发计划

- [ ] 支持批量处理多个视频
- [ ] 添加字幕自动嵌入视频功能
- [ ] 支持自定义提示词模板
- [ ] 添加视频裁剪功能
- [ ] 支持更多 TTS 服务

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！
