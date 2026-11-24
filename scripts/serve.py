"""Small local-only OpenAI-compatible text endpoint. No vision or streaming."""
import argparse,json,os,sys,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.inference import Generator
from circuitlab.schema import SYSTEM, parse_plan
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--model',default='Qwen/Qwen2.5-Coder-1.5B-Instruct');p.add_argument('--adapter');p.add_argument('--port',type=int,default=8000);p.add_argument('--cpu',action='store_true');a=p.parse_args()
    gen=Generator(a.model,a.adapter,cpu=a.cpu);lock=threading.Lock();key=os.getenv('CIRCUITLAB_API_KEY');model_id='arduino-lora' if a.adapter else 'arduino-base'
    class Handler(BaseHTTPRequestHandler):
        def send(self,status,payload):
            raw=json.dumps(payload,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
        def authorized(self):
            if key and self.headers.get('Authorization')!='Bearer '+key:self.send(401,{'error':{'message':'Invalid API key'}});return False
            return True
        def do_GET(self):
            if not self.authorized():return
            if self.path!='/v1/models':self.send(404,{'error':{'message':'Not found'}});return
            self.send(200,{'object':'list','data':[{'id':model_id,'object':'model','owned_by':'local'}]})
        def do_POST(self):
            if not self.authorized():return
            if self.path!='/v1/chat/completions':self.send(404,{'error':{'message':'Not found'}});return
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=200_000:raise ValueError('Invalid request size')
                data=json.loads(self.rfile.read(size));messages=data.get('messages')
                if data.get('model')!=model_id:raise ValueError('Unknown model; query /v1/models')
                if data.get('stream'):raise ValueError('Streaming is not implemented')
                if data.get('tools'):raise ValueError('Tool calls are not implemented')
                if not isinstance(messages,list) or not messages:raise ValueError('Messages required')
                if any(m.get('role') not in ['system','user','assistant'] or not isinstance(m.get('content'),str) for m in messages):raise ValueError('This is a text-only model. Images are not supported.')
                count=data.get('max_completion_tokens',data.get('max_tokens',1800))
                if type(count)!=int or not 1<=count<=2048:raise ValueError('max_tokens must be 1..2048')
                if not lock.acquire(blocking=False):self.send(429,{'error':{'message':'Model is busy; one request at a time'}});return
                try:
                    messages = [
                        {'role': 'system', 'content': SYSTEM}
                    ] + [
                        m for m in messages
                        if m['role'] != 'system'
                    ]

                    text, used = gen.generate(messages, count)

                    try:
                        plan = parse_plan(text)
                    except Exception as e:
                        print("Invalid circuit:", str(e))
                        print(text)
                        self.send(422, {
                            'error': {
                                'message': 'Invalid circuit: ' + str(e)
                            }
                        })
                        return

                    text = json.dumps(plan, ensure_ascii=False)

                finally:
                    lock.release()
                self.send(200,{'id':f'chatcmpl-local-{time.time_ns()}','object':'chat.completion','created':int(time.time()),'model':model_id,'choices':[{'index':0,'message':{'role':'assistant','content':text},'finish_reason':'length' if used>=count else 'stop'}]})
            except ValueError as e:self.send(400,{'error':{'message':str(e)}})
            except Exception as e:print(type(e).__name__,file=sys.stderr);self.send(500,{'error':{'message':'Local generation failed; inspect terminal'}})
        def log_message(self,format,*args):pass
    print(f'Local text API: http://127.0.0.1:{a.port}/v1 | model={model_id}',flush=True)
    ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
