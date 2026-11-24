import json
import math
from collections import Counter

PINS={
 'uno':{f'D{i}' for i in range(14)}|{f'A{i}' for i in range(6)}|{'5V','3V3','GND'},
 'led':{'A','C'},'resistor':{'1','2'},'potentiometer':{'VCC','SIG','GND'},
 'pushbutton':{'1','2'},'buzzer':{'+','-'},
}
SYSTEM = '''You are an Arduino circuit planner. Respond in English with one complete JSON object and no Markdown.
Target Arduino Uno R3. Supported component types: uno, led, resistor, potentiometer, pushbutton, buzzer.
Fields: title, summary, parts (each with id,type,name,value), wires (each with from:{part,pin},to:{part,pin},color), steps (string array), code (complete Arduino sketch), checks (string array).
Pins: uno uses D0..D13,A0..A5,5V,3V3,GND; led A/C; resistor 1/2; potentiometer VCC/SIG/GND; pushbutton 1/2; buzzer +/-.
Connections must reference existing components and pins. External LEDs require current limiting. Never short supply rails. Crossing wires are not connected unless their endpoints share a node.
Use clear IDs such as uno, led1, r1, pot1, btn1, bz1. Do not claim the circuit has passed simulation.
If a task requires unsupported components, return {"unsupported":"specific missing component or specification"} instead of substituting another part.'''

class ValidationError(ValueError): pass

def validate(plan):
    """Structural rules plus limited net checks. Not an electrical simulator."""
    if not isinstance(plan,dict):raise ValidationError('Plan must be a JSON object')
    for k in ('title','summary','code'):
        if not isinstance(plan.get(k),str) or not plan[k].strip():raise ValidationError(f'Missing text field: {k}')
    for k in ('steps','checks'):
        if not isinstance(plan.get(k),list) or not plan[k] or any(not isinstance(x,str) or not x.strip() for x in plan[k]):raise ValidationError(f'Invalid {k}')
    if not isinstance(plan.get('parts'),list) or not 1<=len(plan['parts'])<=40:raise ValidationError('Invalid parts')
    parts={}
    for part in plan['parts']:
        if not isinstance(part,dict):raise ValidationError('Invalid part')
        pid=part.get('id');typ=part.get('type')
        if not isinstance(pid,str) or not pid or pid in parts or ':' in pid:raise ValidationError('Missing/duplicate/invalid part ID')
        if typ not in PINS:raise ValidationError(f'Unknown part type: {typ}')
        if not isinstance(part.get('name'),str) or not isinstance(part.get('value'),str):raise ValidationError('Missing part name/value')
        if typ=='resistor':
            try:v=float(part['value'])
            except ValueError:raise ValidationError('Resistance must be numeric ohms')
            if not math.isfinite(v) or v<=0:raise ValidationError('Resistance must be positive finite ohms')
        parts[pid]=part
    if sum(p['type']=='uno' for p in parts.values())!=1:raise ValidationError('Exactly one Uno is supported')
    if not isinstance(plan.get('wires'),list) or len(plan['wires'])>100:raise ValidationError('Invalid wires')
    parent={}
    def find(x):
        parent.setdefault(x,x)
        if parent[x]!=x:parent[x]=find(parent[x])
        return parent[x]
    seen=set()
    for wire in plan['wires']:
        ends=[]
        for key in ('from','to'):
            e=wire.get(key,{})
            if e.get('part') not in parts:raise ValidationError('Wire references missing component')
            if e.get('pin') not in PINS[parts[e['part']]['type']]:raise ValidationError('Invalid pin')
            ends.append((e['part'],e['pin']))
        if ends[0]==ends[1]:raise ValidationError('Wire connects pin to itself')
        edge=tuple(sorted(ends))
        if edge in seen:raise ValidationError('Duplicate wire')
        seen.add(edge);parent[find(ends[0])]=find(ends[1])
    uno=next(p['id'] for p in parts.values() if p['type']=='uno')
    for power in ('5V','3V3'):
        if find((uno,power))==find((uno,'GND')):raise ValidationError('Direct supply-to-ground short')
    if find((uno,'5V'))==find((uno,'3V3')):raise ValidationError('5V and 3V3 shorted together')
    for pid,p in parts.items():
        if p['type']=='led':
            if find((pid,'A'))==find((pid,'C')):raise ValidationError('LED is bypassed by a wire')
            limited=False
            for rid,r in parts.items():
                if r['type']!='resistor' or float(r['value'])<150:continue
                r1,r2=find((rid,'1')),find((rid,'2'))
                for pin in ('A','C'):
                    node=find((pid,pin))
                    directly_driven=any(find((uno,upin))==node for upin in PINS['uno'])
                    other=r2 if node==r1 else r1
                    if r1!=r2 and node in (r1,r2) and not directly_driven and any(find((uno,upin))==other for upin in PINS['uno']):limited=True
            if not limited:raise ValidationError('External LED has no detected >=150 ohm series resistor')
    return plan

def parse_plan(text):
    text=text.strip()
    if text.startswith('```'):
        text=text.split('\n',1)[1].rsplit('```',1)[0].strip()
    return validate(json.loads(text))

def edges(plan):
    return {tuple(sorted((w['from']['part']+':'+w['from']['pin'],w['to']['part']+':'+w['to']['pin']))) for w in plan['wires']}

def compare(pred,gold):
    """Labeled-edge metric: ID/pin naming matters; not graph isomorphism."""
    a,b=edges(pred),edges(gold);intersection=len(a&b)
    precision=intersection/len(a) if a else float(not b)
    recall=intersection/len(b) if b else float(not a)
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.
    return {'edge_precision':precision,'edge_recall':recall,'labeled_edge_f1':f1,
            'same_part_types':Counter(p['type'] for p in pred['parts'])==Counter(p['type'] for p in gold['parts'])}
