import requests,hashlib,pathlib
rev="574fa66cb8bf5abdc979642d01cf2b79b16bfab1"
p=pathlib.Path("model");p.mkdir(exist_ok=True)
j=requests.get('https://huggingface.co/api/models/ByteDance/Ouro-1.4B/revision/'+rev+'?blobs=true').json()
assert j['sha']==rev
for a in sorted(j['siblings'],key=lambda a:a['size']):
 n=a['rfilename']
 if '/' in n or n.startswith('.'):continue
 f=p/n
 for i in range(4):
  try:
   if not f.exists() or f.stat().st_size!=a['size']:
    with requests.get('https://huggingface.co/ByteDance/Ouro-1.4B/resolve/'+rev+'/'+n,stream=True,timeout=60) as r:
     r.raise_for_status()
     with f.open('wb') as w:
      for b in r.iter_content(1048576):w.write(b)
   if 'lfs' in a: assert hashlib.file_digest(f.open('rb'),'sha256').hexdigest()==a['lfs']['sha256']
   else: assert hashlib.sha1(f'blob {a["size"]}\0'.encode()+f.read_bytes()).hexdigest()==a['blobId']
   print(n,flush=True);break
  except Exception as e:
   if i==3: raise
for line in pathlib.Path('model.sha256').read_text().splitlines():
 h,n=line.split('  ',1)
 with open(n,'rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=h: raise ValueError(n)
