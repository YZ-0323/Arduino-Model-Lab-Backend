"""Best-effort temperature pauses between optimizer steps; not a power limiter."""
import subprocess
import time

def gpu_temperature(index='0'):
    r=subprocess.run(['nvidia-smi',f'--id={index}','--query-gpu=temperature.gpu','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
    try:return float(r.stdout.strip().splitlines()[0])
    except (ValueError,IndexError) as e:raise RuntimeError('No readable NVIDIA GPU temperature') from e

def wait_until_cool(max_temp=78,resume_temp=72,read=gpu_temperature,sleep=time.sleep,max_wait=600):
    if not 30<resume_temp<max_temp<95:raise ValueError('Invalid temperature thresholds')
    temperature=read();waited=0
    if temperature<max_temp:return 0
    print(f'GPU {temperature:.0f} C; pausing until <= {resume_temp} C',flush=True)
    while temperature>resume_temp:
        if waited>=max_wait:raise RuntimeError('GPU did not cool within 10 minutes; stop and check cooling')
        sleep(5);waited+=5;temperature=read()
    return waited
