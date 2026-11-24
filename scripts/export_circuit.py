import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import validate

TYPES={'uno':'wokwi-arduino-uno','led':'wokwi-led','resistor':'wokwi-resistor','potentiometer':'wokwi-potentiometer','pushbutton':'wokwi-pushbutton','buzzer':'wokwi-buzzer'}
def wokwi(plan):
    validate(plan);parts=[];types={p['id']:p['type'] for p in plan['parts']}
    for i,p in enumerate(plan['parts']):
        attrs={}
        if p['type']=='resistor':attrs['value']=p['value']
        if p['type']=='led':attrs['color']=p['value'] or 'red'
        if p['type']=='potentiometer':attrs['value']='0' # Wokwi value is position, not resistance.
        parts.append({'type':TYPES[p['type']],'id':p['id'],'top':(i//4)*150,'left':(i%4)*180,'attrs':attrs})
    def endpoint(e):
        pin=e['pin'];typ=types[e['part']]
        if typ=='uno':
            if pin=='3V3':raise ValueError('Wokwi Uno does not simulate the 3.3V pin; cannot export this connection')
            pin='GND.1' if pin=='GND' else pin[1:] if pin.startswith('D') else pin
        elif typ=='pushbutton':pin={'1':'1.l','2':'2.l'}[pin]
        elif typ=='buzzer':pin={'+':'2','-':'1'}[pin]
        return e['part']+':'+pin
    return {'version':1,'author':'Circuit Model Lab','editor':'wokwi','parts':parts,'connections':[[endpoint(w['from']),endpoint(w['to']),w.get('color','green'),[]] for w in plan['wires']],'dependencies':{}}

def export(plan,out,task='Imported trained-model plan'):
    validate(plan);diagram=wokwi(plan) # Validate mapping before writing any files.
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    (out/'diagram.json').write_text(json.dumps(diagram,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'sketch.ino').write_text(plan['code'],encoding='utf-8')
    (out/'circuit-plan.json').write_text(json.dumps({'version':1,'task':task,'plan':plan},ensure_ascii=False,indent=2),encoding='utf-8')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('plan');p.add_argument('--out',default='outputs/project');a=p.parse_args()
    source=json.loads(Path(a.plan).read_text(encoding='utf-8'));print(export(source.get('plan',source),a.out))
