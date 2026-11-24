"""Download only explicitly selected public repository files; preserve provenance.

Python standard library only. No GitHub account is required. GITHUB_TOKEN is
optional for the public metadata rate limit; never sent to raw download hosts.
"""
import argparse
import concurrent.futures
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

def fetch(url, max_bytes=20_000_000):
    headers = {'User-Agent':'CircuitModelLab/0.1 (public educational datasets)'}
    if urllib.parse.urlsplit(url).hostname == 'api.github.com' and os.getenv('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=40) as r:
                data = r.read(max_bytes + 1)
            if len(data)>max_bytes:
                raise ValueError('File exceeds configured size limit')
            return data
        except (TimeoutError, urllib.error.URLError) as e:
            if isinstance(e,urllib.error.HTTPError) and e.code in (401,403,404,429):
                raise RuntimeError(f'HTTP {e.code}: public source unavailable or rate limited; no retries') from e
            if attempt==2: raise
            time.sleep(attempt+1)

def safe_path(base, relative):
    p=PurePosixPath(relative)
    if p.is_absolute() or '..' in p.parts or '\\' in relative:
        raise ValueError('Unsafe repository path')
    return base.joinpath(*p.parts)

def run(config, out, workers=6):
    config=json.loads(Path(config).read_text(encoding='utf-8'))
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    records=[];repos=[];errors=[]
    for source in config['sources']:
        repo,ref=source['repo'],source['ref']
        cache=out/'catalogs'/(repo.replace('/','__')+'.json')
        tree=None
        if cache.exists():
            candidate=json.loads(cache.read_text())
            if candidate.get('sha')==ref: tree=candidate
        if tree is None:
            tree=json.loads(fetch(f'https://api.github.com/repos/{repo}/git/trees/{urllib.parse.quote(ref,safe="")}?recursive=1'))
        if tree.get('truncated'): raise RuntimeError(f'Tree truncated: {repo}; refusing incomplete source inventory')
        cache.parent.mkdir(parents=True,exist_ok=True);cache.write_text(json.dumps(tree),encoding='utf-8')
        revision=tree['sha'];base=out/'raw'/repo.replace('/','__')
        selected=[x for x in tree['tree'] if x['type']=='blob' and any(fnmatch.fnmatchcase(x['path'],g) for g in source['include'])]
        if source['license_path'] not in [x['path'] for x in selected]: raise RuntimeError(f'Missing license in {repo}')
        def download(entry):
            relative=entry['path'];dest=safe_path(base,relative)
            url=f'https://raw.githubusercontent.com/{repo}/{revision}/{urllib.parse.quote(relative,safe="/")}'
            data=dest.read_bytes() if dest.exists() else b''
            def git_hash(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
            if git_hash(data)!=entry['sha']:
                data=fetch(url,max_bytes=8_000_000)
                if git_hash(data)!=entry['sha']: raise RuntimeError('Git blob checksum mismatch: '+relative)
                dest.parent.mkdir(parents=True,exist_ok=True);tmp=dest.with_suffix(dest.suffix+'.part');tmp.write_bytes(data);tmp.replace(dest)
            return {'repo':repo,'revision':revision,'path':relative,'local_path':str(dest.relative_to(out)),
                    'source_url':f'https://github.com/{repo}/blob/{revision}/{urllib.parse.quote(relative,safe="/")}',
                    'download_url':url,'license':source['license'],'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'modified':False}
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures={pool.submit(download,e):e for e in selected}
            for future in concurrent.futures.as_completed(futures):
                try:records.append(future.result())
                except Exception as e:errors.append({'repo':repo,'path':futures[future]['path'],'error':str(e)})
        repos.append({**source,'resolved_revision':revision,'selected_files':len(selected)})
        print(f'{repo}: selected {len(selected)} files at {revision[:12]}',flush=True)
    records.sort(key=lambda r:(r['repo'],r['path']))
    (out/'sources.lock.json').write_text(json.dumps({'repositories':repos,'files':records,'errors':errors},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Downloaded/verified {len(records)} files; {len(errors)} failures',flush=True)
    if errors:raise RuntimeError('Some sources failed; inspect data/sources.lock.json and retry (verified files are reused).')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--config',default=str(ROOT/'configs/sources.json'));p.add_argument('--out',default=str(ROOT/'data'));p.add_argument('--workers',type=int,default=6);a=p.parse_args()
    try:run(a.config,a.out,a.workers)
    except Exception as e:print(str(e),file=sys.stderr);sys.exit(1)
