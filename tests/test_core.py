import copy,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import validate,ValidationError,compare
from circuitlab.seeds import make,FAMILIES
from circuitlab.training_data import encode_record,prepare
from circuitlab.thermal import wait_until_cool

def load_script(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

class CircuitTests(unittest.TestCase):
    def test_all_seed_families_and_parameters(self):
        for family in FAMILIES:
            for i in range(25):validate(make(family,i)['plan'])
    def test_missing_pin_rejected(self):
        p=make('blink')['plan'];p['wires'][0]['to']['pin']='999';self.assertRaises(ValidationError,validate,p)
    def test_duplicate_id_rejected(self):
        p=make('blink')['plan'];p['parts'][1]['id']='uno';self.assertRaises(ValidationError,validate,p)
    def test_supply_short_rejected(self):
        p=make('analog_read')['plan'];p['wires'].append({'from':{'part':'uno','pin':'5V'},'to':{'part':'uno','pin':'GND'}});self.assertRaises(ValidationError,validate,p)
    def test_missing_current_limiter_rejected(self):
        p=make('blink')['plan'];p['parts'][2]['value']='0';self.assertRaises(ValidationError,validate,p)
    def test_duplicate_wire_rejected(self):
        p=make('blink')['plan'];p['wires'].append(copy.deepcopy(p['wires'][0]));self.assertRaises(ValidationError,validate,p)
    def test_parallel_resistor_does_not_count_as_series_limiter(self):
        p=make('blink')['plan'];drive=copy.deepcopy(p['wires'][0]['from']);p['wires'].append({'from':drive,'to':{'part':'led1','pin':'A'}});self.assertRaises(ValidationError,validate,p)
    def test_edge_metric_reversal_invariant(self):
        a=make('blink')['plan'];b=copy.deepcopy(a)
        for w in b['wires']:w['from'],w['to']=w['to'],w['from']
        self.assertEqual(compare(a,b)['labeled_edge_f1'],1)
    def test_wokwi_pot_value_is_not_resistance(self):
        d=load_script('export_circuit').wokwi(make('pot_pwm')['plan']);self.assertEqual(next(p['attrs']['value'] for p in d['parts'] if p['id']=='pot1'),'0')
    def test_wokwi_buzzer_polarity_and_uno_ground(self):
        d=load_script('export_circuit').wokwi(make('tone')['plan']);ends=[e for w in d['connections'] for e in w[:2]];self.assertIn('bz1:2',ends);self.assertIn('bz1:1',ends);self.assertIn('uno:GND.1',ends)
    def test_unsupported_wokwi_3v3_rejected(self):
        p=make('analog_read')['plan'];p['wires'][0]['from']['pin']='3V3';self.assertRaises(ValueError,load_script('export_circuit').wokwi,p)
    def test_round_trip_project_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=make('blink')['plan'];load_script('export_circuit').export(p,d)
            self.assertEqual(json.loads((Path(d)/'circuit-plan.json').read_text())['plan'],p);self.assertIn('void setup',(Path(d)/'sketch.ino').read_text())

class FakeTokenizer:
    def apply_chat_template(self,messages,tokenize=True,add_generation_prompt=False):
        text=''.join('<'+m['role']+'>'+m['content']+'</end>' for m in messages)
        if add_generation_prompt:text+='<assistant>'
        return list(text.encode())
class TrainingTests(unittest.TestCase):
    def record(self):return {'id':'x','messages':[{'role':'user','content':'Make a circuit'},{'role':'assistant','content':'{"ok":true}'}]}
    def test_prompt_mask_and_target_tokens(self):
        r,length=encode_record(self.record(),FakeTokenizer(),1000)
        self.assertEqual(r['labels'][:len('<user>Make a circuit</end><assistant>')],[-100]*len('<user>Make a circuit</end><assistant>'))
        self.assertIn(ord('{'),r['labels']);self.assertEqual(len(r['labels']),length)
    def test_overlength_sample_dropped_not_truncated(self):
        r,n=encode_record(self.record(),FakeTokenizer(),8);self.assertIsNone(r);self.assertGreater(n,8)
    def test_prefix_mismatch_is_error(self):
        class Bad(FakeTokenizer):
            def apply_chat_template(self,messages,**kw):return [1,2] if len(messages)==1 else [3,4,5]
        self.assertRaises(ValueError,encode_record,self.record(),Bad(),100)
    def test_temperature_hysteresis(self):
        readings=iter([80,77,73,72]);waits=[]
        self.assertEqual(wait_until_cool(read=lambda:next(readings),sleep=lambda s:waits.append(s)),15);self.assertEqual(waits,[5,5,5])
    def test_temperature_ok_no_wait(self):self.assertEqual(wait_until_cool(read=lambda:70,sleep=lambda _:self.fail()),0)
    def test_temperature_timeout(self):self.assertRaises(RuntimeError,wait_until_cool,read=lambda:85,sleep=lambda _:None,max_wait=10)
    def test_safe_repository_path(self):
        mod=load_script('download_sources')
        with tempfile.TemporaryDirectory() as d:
            for path in ['../bad','/tmp/bad','a\\b']:self.assertRaises(ValueError,mod.safe_path,Path(d),path)

if __name__=='__main__':unittest.main()
