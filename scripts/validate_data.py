import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import parse_plan
from circuitlab.training_data import rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(ROOT/'data'));a=p.parse_args();data=Path(a.data)
    lock=json.loads((data/'sources.lock.json').read_text())
    if lock['errors']:raise SystemExit('Source manifest contains failed downloads')
    for record in lock['files']:
        path=data/record['local_path']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:raise SystemExit('Source checksum mismatch: '+record['local_path'])
    groups={};targets={};count=0
    for split in ['train','validation','test']:
        for r in rows(data/'processed'/(split+'.jsonl')):
            if r['family'] in groups and groups[r['family']]!=split:raise SystemExit('Family leakage: '+r['family'])
            groups[r['family']]=split
            content=r['messages'][-1]['content'];digest=hashlib.sha256(content.encode()).hexdigest()
            if digest in targets and targets[digest]!=split:raise SystemExit('Duplicate target leakage')
            targets[digest]=split
            if r['kind']=='circuit':parse_plan(content);count+=1
    print(f'PASS: {len(lock["files"])} source checksums; {count} circuit records; no exact target/family overlap across splits.')
    print('This checks syntax and limited graph rules, not actual electrical operation.')
