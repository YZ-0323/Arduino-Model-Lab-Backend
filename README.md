# Arduino Model Lab - Local AI Backend

本地 Arduino 文本 AI 后端，保留已训练的 LoRA 权重、分词器、命令行推理和 HTTP API。
直接返回模型生成的文本，不注入项目电路规则，不强制 JSON，也不进行电路校验。

## 安装

在项目根目录执行（Python 3.11 或 3.12）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

仓库内的 `models/arduino-lora` 是 LoRA 适配器，需要配合
`Qwen/Qwen2.5-Coder-1.5B-Instruct` 基础模型使用。首次运行会从 Hugging Face
下载基础模型；已有缓存时会复用缓存。基础模型版本固定在 `adapter_config.json` 中。

## 使用

默认加载仓库内的适配器：

```powershell
python scripts/infer.py --prompt "Write an Arduino LED blink sketch."
python scripts/infer.py --prompt "Explain digitalWrite." --out outputs/answer.txt
python scripts/serve.py
```

有 CUDA 支持的 PyTorch 和可用 NVIDIA GPU 时使用 4-bit GPU 推理；否则使用 CPU。
可添加 `--cpu` 强制使用 CPU。

API 地址为 `http://127.0.0.1:8000/v1`，模型名为 `arduino-lora`，支持
`GET /v1/models` 和 `POST /v1/chat/completions`：

```json
{
  "model": "arduino-lora",
  "messages": [{"role": "user", "content": "Write an Arduino LED blink sketch."}],
  "max_tokens": 512
}
```

客户端传入的 `system` 消息会原样交给模型。API 仅支持文本、非流式响应，
不支持图片或工具调用；输入最多 4096 tokens，API 输出上限为 2048 tokens。
可用 `--port` 指定端口，设置环境变量 `CIRCUITLAB_API_KEY` 后须提供
`Authorization: Bearer <key>` 请求头。

本仓库不包含训练流程、数据集或电路导出工具。模型已有的学习结果保留在权重中，
删除外部规则不会改变这些权重。

## 许可

项目代码许可见 [LICENSE](LICENSE)，第三方来源见
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
