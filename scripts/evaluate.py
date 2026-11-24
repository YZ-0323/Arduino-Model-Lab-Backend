import argparse,json,sys,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import parse_plan,compare
from circuitlab.training_data import rows
from circuitlab.inference import Generator

def compile_code(code):
    with tempfile.TemporaryDirectory() as d:
        sketch=Path(d)/'sketch';sketch.mkdir();(sketch/'sketch.ino').write_text(code,encoding='utf-8')
        result=subprocess.run(['arduino-cli','compile','--fqbn','arduino:avr:uno',str(sketch)],capture_output=True,text=True,timeout=120)
        return {'compiled':result.returncode==0,'compile_error':result.stderr[-2000:] if result.returncode else ''}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',default='Qwen/Qwen2.5-Coder-1.5B-Instruct');p.add_argument('--adapter');p.add_argument('--test',default=str(ROOT/'data/processed/test.jsonl'));p.add_argument('--out',required=True);p.add_argument('--limit',type=int,default=0);p.add_argument('--compile',action='store_true');p.add_argument('--cpu',action='store_true');a=p.parse_args()
    records=[r for r in rows(a.test) if r['kind']=='circuit'];records=records[:a.limit] if a.limit else records
    if not records:raise SystemExit('No circuit test records')
    gen=Generator(a.model,a.adapter,cpu=a.cpu);results=[];out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    for i,r in enumerate(records):
        result={'id':r['id'],'family':r['family'],'valid':False,'labeled_edge_f1':0.0,'same_part_types':False,'compiled':False if a.compile else None}
        try:
            text,tokens=gen.generate(r['messages'][:-1]);result.update(raw=text,generated_tokens=tokens)
            pred=parse_plan(text);gold=json.loads(r['messages'][-1]['content']);result.update(valid=True,**compare(pred,gold))
            if a.compile:result.update(compile_code(pred['code']))
        except Exception as e:result['error']=str(e)
        results.append(result)
        # Checkpoint after each sample to avoid losing a long baseline run.
        report={'model':a.model,'adapter':a.adapter,'completed':len(results),'requested':len(records),'results':results,
                'valid_rate':sum(x['valid'] for x in results)/len(results),'mean_labeled_edge_f1':sum(x['labeled_edge_f1'] for x in results)/len(results),
                'compile_rate':sum(x['compiled'] is True for x in results)/len(results) if a.compile else None,
                'note':'Labeled-edge F1 depends on component IDs. Compilation is not electrical or behavioral simulation.'}
        out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(f'{i+1}/{len(records)} {r["id"]}: valid={result["valid"]}',flush=True)
