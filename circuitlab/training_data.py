import json
from pathlib import Path

def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]

def encode_record(record,tokenizer,max_length):
    messages=record['messages']
    if len(messages)<2 or messages[-1]['role']!='assistant':raise ValueError('Last message must be assistant')
    prompt=tokenizer.apply_chat_template(messages[:-1],tokenize=True,add_generation_prompt=True)
    full=tokenizer.apply_chat_template(messages,tokenize=True,add_generation_prompt=False)
    if full[:len(prompt)]!=prompt:raise ValueError('Chat template prefix mismatch; refusing an incorrect loss mask')
    if len(full)>max_length:return None,len(full)
    if len(full)<=len(prompt):raise ValueError('No assistant tokens')
    return {'input_ids':full,'attention_mask':[1]*len(full),'labels':[-100]*len(prompt)+full[len(prompt):]},len(full)

def prepare(records,tokenizer,max_length):
    encoded=[];skipped=[];lengths=[]
    for r in records:
        item,length=encode_record(r,tokenizer,max_length);lengths.append(length)
        if item is None:skipped.append({'id':r.get('id'),'tokens':length})
        else:encoded.append(item)
    return encoded,{'total':len(records),'kept':len(encoded),'skipped':skipped,'max_tokens':max(lengths,default=0),
                    'median_tokens':sorted(lengths)[len(lengths)//2] if lengths else 0}

class PadCollator:
    def __init__(self,pad_token_id):self.pad_token_id=pad_token_id
    def __call__(self,items):
        import torch
        width=max(len(r['input_ids']) for r in items)
        batch={k:[] for k in ('input_ids','attention_mask','labels')}
        for r in items:
            n=width-len(r['input_ids'])
            batch['input_ids'].append(r['input_ids']+[self.pad_token_id]*n)
            batch['attention_mask'].append(r['attention_mask']+[0]*n)
            batch['labels'].append(r['labels']+[-100]*n)
        return {k:torch.tensor(v,dtype=torch.long) for k,v in batch.items()}
