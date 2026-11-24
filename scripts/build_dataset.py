import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import SYSTEM,validate
from circuitlab.seeds import FAMILIES,SPLITS,make

def write_jsonl(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')

def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]

def circuit_row(record):
    validate(record['plan'])
    return {**{k:v for k,v in record.items() if k not in ('plan','instruction')},
            'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':record['instruction']},
                        {'role':'assistant','content':json.dumps(record['plan'],ensure_ascii=False,separators=(',',':'))}]}

def build(data,variants=20,include_code=False):
    data=Path(data);processed=data/'processed';raw=data/'raw'/'arduino__arduino-examples'
    splits={k:[] for k in SPLITS};seen=set();seeds=[]
    for split,families in SPLITS.items():
        for family in families:
            for i in range(variants):
                r=make(family,i);fingerprint=hashlib.sha256(json.dumps([r['instruction'],r['plan']],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                if fingerprint in seen:continue
                seen.add(fingerprint);seeds.append(r);splits[split].append(circuit_row(r))
    # User annotations require explicit review state. Source siblings share a group.
    annotation=data/'annotations.jsonl'
    if annotation.exists():
        for record in read_jsonl(annotation):
            if record.get('reviewed') is not True:continue
            if record.get('split') not in splits:raise ValueError('Reviewed annotation requires explicit train/validation/test split')
            if not record.get('family') or not record.get('source_urls') or not record.get('license'):raise ValueError('Reviewed annotation requires family, source URLs and license')
            splits[record['split']].append(circuit_row(record))
    code_rows=[];image_pairs=[]
    for sketch in sorted(raw.rglob('*.ino')):
        code=sketch.read_text(encoding='utf-8',errors='replace')
        txt=sketch.with_suffix('.txt');brief=txt.read_text(encoding='utf-8').strip() if txt.exists() else sketch.stem
        match=re.match(r'\s*/\*(.*?)\*/',code,re.S)
        description=match.group(1).strip() if match else brief
        # Requirements come from the source comment, not invented behavior labels.
        prompt=f'Write the Arduino example "{sketch.stem}" described below. Keep the stated pin numbers and board/library requirements. Return the complete sketch only.\n{brief}\n{description}'
        relative=sketch.relative_to(raw).as_posix();source='https://github.com/arduino/arduino-examples/blob/50b66a3ce1e4e5e69cd96d3af5ca41a3383b311a/'+relative
        row={'id':'official-'+sketch.stem,'family':'official-'+sketch.parent.relative_to(raw).as_posix(), 'kind':'code', 'origin':'official_example', 'source_urls':[source],'license':'CC0-1.0',
             'messages':[{'role':'system','content':'You write Arduino sketches. Follow the hardware and pin requirements. Return code only.'},{'role':'user','content':prompt},{'role':'assistant','content':code}]}
        code_rows.append(row)
        for image in sorted(sketch.parent.glob('*.png')):
            image_pairs.append({'id':sketch.stem+'-'+image.stem,'image':image.relative_to(data).as_posix(), 'sketch':sketch.relative_to(data).as_posix(), 'tutorial_text':txt.relative_to(data).as_posix() if txt.exists() else None,
                                'source_url':source.rsplit('/',1)[0]+'/'+image.name,'license':'CC0-1.0','family':sketch.stem,'netlist':None,'annotation_status':'unlabeled_connectivity'})
    excluded_code=[]
    if include_code:
        # Keep the official Debounce project out of training because its derived
        # circuit family is held out for validation. Code needing companion local
        # headers cannot be represented faithfully by a single-sketch output.
        for row in code_rows:
            code=row['messages'][-1]['content']
            if row['id']=='official-Debounce' or re.search(r'#include\s*"',code):
                excluded_code.append(row['id']);continue
            splits['train'].append(row)
    memberships={}
    outputs={}
    for split,rows in splits.items():
        for r in rows:
            group=r['family']
            if group in memberships and memberships[group]!=split:raise ValueError('Family leakage: '+group)
            memberships[group]=split
            answer=r['messages'][-1]['content']
            digest=hashlib.sha256(answer.encode()).hexdigest()
            if digest in outputs and outputs[digest]!=split:raise ValueError('Identical target appears in multiple splits')
            outputs[digest]=split
        write_jsonl(processed/(split+'.jsonl'),rows)
    write_jsonl(processed/'official_code.jsonl',code_rows);write_jsonl(processed/'image_pairs_unlabeled.jsonl',image_pairs);write_jsonl(processed/'seed_records.jsonl',seeds)
    stats={'split_rows':{k:len(v) for k,v in splits.items()},'split_families':{k:sorted({r['family'] for r in v}) for k,v in splits.items()},
           'synthetic_circuit_rows':len(seeds),'unique_circuit_families':len(FAMILIES),'official_code_examples':len(code_rows),'official_image_pairs':len(image_pairs),
           'include_code':include_code,'excluded_auxiliary_examples':excluded_code,'warning':'Parameter variants are not independent circuit designs. Image pairs have no verified machine-readable netlists. Family-held-out tests measure new combinations, not proof of general engineering competence.'}
    (processed/'stats.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(stats,ensure_ascii=False,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(ROOT/'data'));p.add_argument('--variants',type=int,default=20);p.add_argument('--include-code',action='store_true');a=p.parse_args();build(a.data,a.variants,a.include_code)
