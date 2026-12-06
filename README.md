# Arduino Model Lab - Local AI Backend

A local Arduino text-generation backend with a bundled LoRA adapter, a command-line interface, and an OpenAI-compatible HTTP API.

## Quick start on Windows

Download and extract this repository, then double-click `start.bat`.

The launcher automatically prepares Python 3.12, installs the runtime dependencies, loads the adapter and its base model, and starts the API at `http://127.0.0.1:8000/v1`. No separate Python installation or environment activation is required.

The first run requires internet access to download Python, packages, and the approximately 3 GB base model. Allow several minutes and at least 12 GB of free disk space. Setup tools, the environment, and package caches are stored in `.tools`, `.venv`, and `.cache`. Model files use the standard Hugging Face cache. Keep the terminal open while using the API; press Ctrl+C to stop it.

The Windows launcher uses [uv](https://docs.astral.sh/uv/) to manage Python and dependencies. It installs the CUDA 12.6 PyTorch build when an NVIDIA driver is detected, otherwise the CPU build. GPU inference requires a compatible NVIDIA GPU and driver; CPU inference is also available and uses more system memory.

```powershell
.\start.bat -SetupOnly
.\start.bat -Cpu
.\start.bat -Port 8080
.\start.bat -Offline
```

`-SetupOnly` installs dependencies, loads the model, generates one token to verify inference, and exits. `-Offline` uses previously downloaded files and requires a completed initial setup.

## Command-line generation

After the first setup, run:

```powershell
.\.venv\Scripts\python.exe scripts/infer.py --prompt "Write an Arduino LED blink sketch."
.\.venv\Scripts\python.exe scripts/infer.py --prompt "Explain digitalWrite." --max-new-tokens 256 --out outputs/answer.txt
```

Add `--cpu` to force CPU inference. Responses are returned as raw text. The backend does not inject circuit instructions, force JSON output, or validate circuits.

## HTTP API

The model ID is `arduino-lora`. The API supports `GET /v1/models` and `POST /v1/chat/completions`.

```powershell
$body = @{
    model = 'arduino-lora'
    messages = @(@{ role = 'user'; content = 'Write an Arduino LED blink sketch.' })
    max_tokens = 256
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri 'http://127.0.0.1:8000/v1/chat/completions' -Method Post -ContentType 'application/json' -Body $body
```

Client-provided system messages are passed through unchanged. Requests are text-only and non-streaming; images and tool calls are not supported. Input is limited to 4096 tokens and output to 2048 tokens. The service accepts one generation request at a time and listens only on the local computer.

Set `CIRCUITLAB_API_KEY` before launching to require an `Authorization: Bearer <key>` header.

## Manual installation

With Python 3.11 or 3.12, create a virtual environment and install `requirements.txt`. Run `python scripts/serve.py` to start the service or `python scripts/serve.py --check` to verify model loading and generation. On Windows, use `start.bat` for automatic CUDA package selection.

## Model and licenses

`models/arduino-lora` contains the trained adapter and tokenizer. It requires `Qwen/Qwen2.5-Coder-1.5B-Instruct`; the exact base-model revision is pinned in `adapter_config.json`. Base-model weights are downloaded on first use and are not included in the repository. Removing external rules does not alter what the model learned during training.

See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
