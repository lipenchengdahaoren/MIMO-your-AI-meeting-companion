import mmap,struct,sys
from pathlib import Path
root=Path(sys.argv[1])
def imports(path):
 with path.open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
  if m[:2]!=b'MZ':return []
  pe=struct.unpack_from('<I',m,60)[0];nsec=struct.unpack_from('<H',m,pe+6)[0];opt=pe+24;size=struct.unpack_from('<H',m,pe+20)[0];magic=struct.unpack_from('<H',m,opt)[0];dd=opt+(112 if magic==0x20b else 96);rva=struct.unpack_from('<I',m,dd+8)[0]
  secs=[]
  for i in range(nsec):
   at=opt+size+i*40;vs,va,rawsize,ptr=struct.unpack_from('<IIII',m,at+8);secs.append((va,max(vs,rawsize),ptr))
  def off(r):
   for va,sz,ptr in secs:
    if va<=r<va+sz:return ptr+r-va
   return r
  result=[]
  if rva:
   at=off(rva)
   while any(m[at:at+20]):
    name=struct.unpack_from('<I',m,at+12)[0];s=off(name);result.append(m[s:m.find(b'\0',s)].decode('ascii'));at+=20
  return result
found={}
for pattern in ('*.dll','*.pyd','python.exe'):
 for p in root.rglob(pattern):
  try:
   needed=[d for d in imports(p) if any(s in d.lower() for s in ('msvcp','vcruntime','vcomp','concrt','libomp','libiomp'))]
   for d in needed:found.setdefault(d,[]).append(str(p.relative_to(root)))
  except (ValueError,struct.error):pass
for d,users in found.items():print(d,len(users),users[:2])
