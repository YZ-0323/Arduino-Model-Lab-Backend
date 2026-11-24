"""Optional teacher labeling from official sketches/images; never auto-approved.

Does NOT run unless the user explicitly invokes this script with their endpoint.
The default limit is five projects to keep initial API usage bounded.
"""
import argparse,base64,json,os,sys,urllib.request,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from circuitlab.schema import SYSTEM,validate
from circuitlab.training_data import rows

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--base-url',required=True);p.add_argument('--model',required=True);p.add_argument('--limit',type=int,default=5);p.add_argument('--out',default=str(ROOT/'data/draft_annotations.jsonl'));a=p.parse_args()
    if not 1<=a.limit<=81:raise SystemExit('--limit must be 1..81')
    url=a.base_url.rstrip('/');url=url if url.endswith('/chat/completions') else url+'/chat/completions'
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme not in ('http','https') or parsed.username or parsed.password or parsed.query:raise SystemExit('Use a clean HTTP(S) endpoint; put keys in MODEL_API_KEY')
    if parsed.scheme=='http' and parsed.hostname not in ('localhost','127.0.0.1','::1'):raise SystemExit('Use HTTPS for remote teacher services')
    prompt=SYSTEM+'\nAnnotate the original Arduino tutorial using only the supplied code, text, and images. Do not treat unclear connections as confirmed. Return JSON: {"instruction":"natural task description without revealing the full answer","plan":{complete circuit plan},"uncertain":["items requiring human review"]}. If the components are unsupported or cannot be reconstructed reliably, return {"skip":"reason"}.'
    images=rows(ROOT/'data/processed/image_pairs_unlabeled.jsonl');projects={}
    for row in images:projects.setdefault(row['sketch'],[]).append(row)
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists():raise SystemExit('Output already exists; choose a new --out to preserve previous drafts')
    with out.open('w',encoding='utf-8') as dest:
        for sketch,assets in list(sorted(projects.items()))[:a.limit]:
            first=assets[0];code=(ROOT/'data'/sketch).read_text();content=[{'type':'text','text':json.dumps({'source_code':code,'source_project':first['family']},ensure_ascii=False)}]
            for asset in assets[:2]:
                content.append({'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode((ROOT/'data'/asset['image']).read_bytes()).decode()}})
            request={'model':a.model,'messages':[{'role':'system','content':prompt},{'role':'user','content':content}],'stream':False}
            headers={'Content-Type':'application/json'}
            if os.getenv('MODEL_API_KEY'):headers['Authorization']='Bearer '+os.environ['MODEL_API_KEY']
            row={'id':'draft-'+first['family'],'family':'official-'+first['family'],'origin':'teacher_draft','kind':'circuit','reviewed':False,'split':'train','license':first['license'],'source_urls':[x['source_url'] for x in assets],'images':[x['image'] for x in assets]}
            try:
                req=urllib.request.Request(url,data=json.dumps(request).encode(),headers=headers)
                class NoRedirect(urllib.request.HTTPRedirectHandler):
                    def redirect_request(self,*args,**kwargs):return None
                with urllib.request.build_opener(NoRedirect()).open(req,timeout=180) as response:data=json.load(response)
                raw=data['choices'][0]['message']['content'].strip();raw=raw.removeprefix('```json').removeprefix('```').removesuffix('```').strip();label=json.loads(raw)
                if 'plan' in label:validate(label['plan'])
                row.update(label)
            except Exception as e:row['error']=type(e).__name__
            dest.write(json.dumps(row,ensure_ascii=False)+'\n');dest.flush();print(row['id'],'saved as unreviewed',flush=True)
    print('Review exact pins/code/source image. Only copy audited records with reviewed=true into data/annotations.jsonl. Keep all variants of a source project in one split.')
