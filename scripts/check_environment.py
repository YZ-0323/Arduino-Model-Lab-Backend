import sys,subprocess,importlib.metadata
print('Python:',sys.version.split()[0])
for name in ['torch','transformers','peft','accelerate','bitsandbytes','jinja2']:
    try:print(name,importlib.metadata.version(name))
    except importlib.metadata.PackageNotFoundError:print(name,'NOT INSTALLED')
try:
    import torch
    print('CUDA usable:',torch.cuda.is_available(),'PyTorch CUDA:',torch.version.cuda)
    if torch.cuda.is_available():
        p=torch.cuda.get_device_properties(0);print('GPU:',p.name,'VRAM GB:',round(p.total_memory/1024**3,2));print('bf16:',torch.cuda.is_bf16_supported())
except ImportError:pass
try:
    r=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,temperature.gpu,power.draw','--format=csv'],capture_output=True,text=True,timeout=10)
    print(r.stdout or r.stderr)
except (FileNotFoundError,subprocess.TimeoutExpired):print('nvidia-smi is not available; training thermal guard requires it.')
