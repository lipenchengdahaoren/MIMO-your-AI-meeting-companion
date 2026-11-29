from pathlib import Path
import sys,time,threading,types,asyncio,json
import numpy as np
sys.path.insert(0,str(Path('outputs/MIMO-V1.0-BuildKit/app-src/backend').resolve()))
from open_asr import OpenASR
class Stream:
 def __init__(self):self.count=0
 def accept_waveform(self,*args):self.count+=1
class Recognizer:
 def create_stream(self):return Stream()
 def is_ready(self,s):return False
 def get_result(self,s):return '下一步怎么安排' if s.count>=6 else ''
 def is_endpoint(self,s):return s.count>=6
 def reset(self,s):s.count=0
events=[];asr=OpenASR(lambda k,v:events.append((k,v)),loader=Recognizer)
assert asr.ready.wait(3)
for _ in range(6):asr.feed(np.ones(1600,dtype=np.float32)*.05,16000)
limit=time.time()+3
while not any(k=='text' for k,v in events) and time.time()<limit:time.sleep(.02)
asr.close();assert [k for k,v in events].count('speech_start')==1 and any(k=='text' for k,v in events),events
from voice import Voice
active=[0,0]
v=Voice(lambda *a,**k:None)
def run(req,cancel,pause):
 active[0]+=1;active[1]=max(active[1],active[0]);cancel.wait(.1);active[0]-=1
v.run=run
for n in range(25):v.start({'id':str(n),'text':'test'})
v.thread.join(5);assert active[1]==1,active
# Simulate network failures before and after the first audio byte, using no real audio endpoint.
import voice
class Output:
 def __init__(self,**kw):pass
 def __enter__(self):return self
 def __exit__(self,*a):pass
 def write(self,*a):pass
voice.sd.query_devices=lambda *a:dict(default_samplerate=24000,max_output_channels=1)
voice.sd.OutputStream=Output
def decoder(source,**kw):
 yield b''
 while source.read(4096):pass
 return
def primed(source,**kw):
 g=decoder(source,**kw);next(g);return g
voice.miniaudio.stream_any=primed
for audio_first,expected in [(False,2),(True,1)]:
 calls=[0];result=[]
 class Communicate:
  def __init__(self,*a,**kw):calls[0]+=1
  async def stream(self):
   if audio_first:yield dict(type='audio',data=b'fake')
   raise RuntimeError('simulated network failure')
 voice.edge_tts.Communicate=Communicate
 engine=Voice(lambda kind,**kw:result.append(kind));engine.start(dict(id='failure',text='test'));engine.thread.join(5)
 assert calls[0]==expected and 'speech_error' in result,(calls,result)
report=dict(passed=True,asr_voice_start_before_final=True,serialized_25_starts=True,retry_before_audio=2,no_retry_after_audio=1,real_network_or_audio=False)
Path('work/fixes-v1.2/backend-results.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report)
