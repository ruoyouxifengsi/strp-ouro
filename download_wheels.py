import requests,pathlib,hashlib,concurrent.futures as cf
from packaging.tags import cpython_tags,compatible_tags
from packaging.utils import parse_wheel_filename
plat=['manylinux_2_'+str(i)+'_x86_64' for i in range(35,4,-1)]+['manylinux2014_x86_64','manylinux2010_x86_64','manylinux1_x86_64','linux_x86_64']
tags=list(cpython_tags((3,11),abis=['cp311'],platforms=plat))+list(compatible_tags((3,11),interpreter='cp311',platforms=plat))
rank={t:i for i,t in enumerate(tags)}
p=pathlib.Path('wheels');p.mkdir(exist_ok=True)
def fetch(line):
 name,v=line.split('==')
 for i in range(5):
  try:
   j=requests.get(f'https://pypi.org/pypi/{name}/{v}/json',timeout=30).json()
   a=min((a for a in j['urls'] if a['filename'].endswith('.whl') and parse_wheel_filename(a['filename'])[3]&rank.keys()),key=lambda a:min(rank.get(t,100000) for t in parse_wheel_filename(a['filename'])[3]))
   f=p/a['filename']
   if not f.exists() or f.stat().st_size!=a['size']:
    with requests.get(a['url'],stream=True,timeout=90) as r:
     r.raise_for_status()
     with f.open('wb') as w:
      for b in r.iter_content(1048576):w.write(b)
   h=hashlib.file_digest(f.open('rb'),'sha256').hexdigest()
   assert h==a['digests']['sha256']
   print(name,a['size']);return h+'  '+f.name
  except Exception as e:
   if i==4:print('FAIL',name,str(e)[:130]);raise
with cf.ThreadPoolExecutor(8) as t:
 lines=list(t.map(fetch,[l for l in open('requirements.txt').read().splitlines() if l and not l.startswith('#')]))
if sorted(lines)!=sorted(pathlib.Path('wheels.sha256').read_text().splitlines()): raise ValueError('Wheel manifest mismatch')
