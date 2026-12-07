# Tạo .venv và cài đặt môi trường (Windows, GPU NVIDIA RTX 50-series dùng CUDA 12.8).
#   powershell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
# Đổi $TorchIndex nếu GPU/CUDA khác (cu121, cu124...; hoặc "cpu").
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$TorchIndex = "https://download.pytorch.org/whl/cu128"

python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install "torch==2.11.0" --index-url $TorchIndex   # bản CUDA; ~2.6 GB
& $py -m pip install -r requirements.txt
& $py -c "import torch; print('torch', torch.__version__, '| cuda:', torch.cuda.is_available())"
