"""Downloads the CC0 models and ground photos the scenes use (polyhaven.com).
python fetch_assets.py <folder> [m:<model> | t1k:<texture> ...]   no list = everything scenes.py names
"""
import json,sys,os,urllib.request,concurrent.futures as cf
OUT=sys.argv[1]; H={'User-Agent':'asset-fetch/1.0'}
def get(u,t=60): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=t).read()
def one(a):
    kind,i=a.split(':'); d=os.path.join(OUT,i); os.makedirs(d,exist_ok=True)
    if os.path.exists(d+'/ok'): return a+' cached'
    f=json.loads(get('https://api.polyhaven.com/files/'+i)); n=0
    if kind=='m':
        al=[v['url'] for k,v in f['blend']['1k']['blend']['include'].items() if 'alpha' in k.lower()]
        g=f['gltf']['1k']['gltf']; fl={i+'.gltf':g['url']}; fl.update({k:v['url'] for k,v in g['include'].items()}); fl.update({'alpha.png':al[0]} if al else {})
    else:
        r=kind[1:] or '2k'; fl={'diff.jpg':f['Diffuse'][r]['jpg']['url'],'nor.jpg':f['nor_gl'][r]['jpg']['url'],'disp.png':f['Displacement'][r]['png']['url']} if 'Displacement' in f else {'diff.jpg':f['Diffuse'][r]['jpg']['url']}
    for k,u in fl.items():
        p=os.path.normpath(os.path.join(d,k))
        if not p.startswith(os.path.normpath(d)): raise Exception('path')
        os.makedirs(os.path.dirname(p),exist_ok=True); b=get(u,300); n+=len(b); open(p,'wb').write(b)
    open(d+'/ok','w').close(); return f'{a} {n//1024}K'
def safe(a):
    try: return one(a)
    except Exception as e: return f'{a} FAIL {e}'
L=sys.argv[2:]
if not L:
    import re; s=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'scenes.py'),encoding='utf-8').read()
    L=['m:'+x for x in sorted(set(re.findall(r"(?:asset|scatter)\('([a-z_0-9]+)'",s)))]
    L+=['t1k:'+x for x in sorted({y for t in re.findall(r"(?:ground|mat_box)\('([a-z_0-9]+)'|tex2='([a-z_0-9]+)'",s) for y in t if y})]
    L+=['t1k:gingham_check','t1k:dark_rock_02','t1k:leafy_grass']
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(safe,L): print(r)
