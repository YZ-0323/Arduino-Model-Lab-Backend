import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import SYSTEM,parse_plan
from circuitlab.inference import Generator
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',default='Qwen/Qwen2.5-Coder-1.5B-Instruct');p.add_argument('--adapter');p.add_argument('--prompt',required=True);p.add_argument('--out',default='outputs/circuit.json');p.add_argument('--cpu',action='store_true');a=p.parse_args()
    generator=Generator(a.model,a.adapter,cpu=a.cpu)
    text,_=generator.generate([{'role':'system','content':SYSTEM},{'role':'user','content':a.prompt}])
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    try:plan=parse_plan(text)
    except Exception as e:
        out.with_suffix('.invalid.txt').write_text(text,encoding='utf-8');raise SystemExit('Output rejected by validator: '+str(e))
    out.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8');print(out)
