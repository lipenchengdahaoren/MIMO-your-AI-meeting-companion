"""Headless extraction of the original Edge TTS -> miniaudio -> sounddevice path."""
import asyncio, threading, time, queue
import numpy as np
from audio_quality import resample,headroom
import sounddevice as sd
import miniaudio
import edge_tts

class Voice:
    def __init__(self, emit, personal=None):
        self.emit=emit;self.personal=personal; self.cancel=threading.Event();self.pause=threading.Event();self.thread=None
    def devices(self):
        all_devices=[(i,d) for i,d in enumerate(sd.query_devices()) if d['max_output_channels']>0]
        preferred=[(i,d) for i,d in all_devices if sd.query_hostapis(d['hostapi'])['name']=='Windows WASAPI']
        selected=preferred or all_devices;seen=set();out=[]
        for i,d in selected:
            name=d['name']
            if name.casefold() in seen:continue
            seen.add(name.casefold())
            cable='cable input' in name.lower()
            out.append(dict(index=i,name=name+('（会议发言）' if cable else '（本机试听）')))
        return sorted(out,key=lambda d:'cable input' not in d['name'].lower())
    def stop(self):
        self.cancel.set();self.pause.clear()
    def start(self, req):
        self.stop()
        previous=self.thread
        cancel=threading.Event();pause=threading.Event();self.cancel=cancel;self.pause=pause
        def serial():
            if previous:previous.join(15)
            if cancel.is_set():return
            if previous and previous.is_alive():self.emit('speech_error',id=req['id'],message='上一条声音仍在释放，请停止后重试');return
            self.run(req,cancel,pause)
        self.thread=threading.Thread(target=serial,daemon=True);self.thread.start()
    def run(self, req, cancel, pause):
        job=req['id'];text=req['text'];began=time.monotonic();boundaries=[];ready=queue.Queue(maxsize=2)
        compressed=queue.Queue();playing=threading.Event();duration=[0.0];network_done=threading.Event();received_audio=[False]
        def put(item):
            while not cancel.is_set():
                try:ready.put(item,timeout=.05);return True
                except queue.Full:pass
            return False
        class Source(miniaudio.StreamableSource):
            def __init__(self):self.buffer=bytearray();self.ended=False
            def read(self,n):
                while not self.buffer and not self.ended:
                    if cancel.is_set():return b''
                    try:item=compressed.get(timeout=.05)
                    except queue.Empty:continue
                    if item is None:self.ended=True
                    elif isinstance(item,Exception):raise item
                    else:self.buffer.extend(item)
                data=bytes(self.buffer[:n]);del self.buffer[:n];return data
        async def synth():
            cursor=0
            comm=edge_tts.Communicate(text,req.get('voice','zh-CN-XiaoxiaoNeural'),rate=f"{round((req.get('rate',1)-1)*100):+d}%",boundary='WordBoundary',connect_timeout=10,receive_timeout=30)
            async for part in comm.stream():
                if cancel.is_set():return
                if part['type']=='audio':received_audio[0]=True;compressed.put(part['data'])
                elif part['type']=='WordBoundary':
                    word=part['text'];pos=text.find(word,cursor)
                    if pos<0:pos=cursor
                    cursor=pos+len(word);boundaries.append((part['offset']/1e7,pos,part.get('duration',0)/1e7))
        async def network():
            async def retry():
                for attempt in range(2):
                    try:await synth();return
                    except Exception:
                        if attempt or received_audio[0] or cancel.is_set():raise
                        boundaries.clear();await asyncio.sleep(.35)
            task=asyncio.create_task(retry())
            try:
                limit=time.monotonic()+55
                while not task.done():
                    if cancel.is_set():task.cancel();break
                    if time.monotonic()>limit:task.cancel();raise TimeoutError()
                    await asyncio.sleep(.03)
                try:await task
                except asyncio.CancelledError:pass
            except Exception as exc:compressed.put(exc)
            finally:compressed.put(None);network_done.set()
        def prepare():
            try:
                if req.get('tone'):
                    samples=(np.sin(np.arange(14400)*2*np.pi*660/24000)*.15).astype(np.float32)
                    duration[0]=.6;put((samples,24000,.6));return
                threading.Thread(target=lambda:asyncio.run(network()),daemon=True).start()
                personal=bool(req.get('personal'))
                if personal and self.personal is None:raise RuntimeError('本人音色引擎尚未连接')
                # One unchanged TTS request. Decode while receiving; never synthesize unsent drafts.
                frames=48000 if personal else 4800
                decoder=miniaudio.stream_any(Source(),source_format=miniaudio.FileFormat.MP3,output_format=miniaudio.SampleFormat.FLOAT32,nchannels=1,sample_rate=24000,frames_to_read=max(96000,frames))
                carry=np.empty(0,dtype=np.float32);held=None;first=True;total=0;found=False
                try:
                    block=decoder.send(frames)
                    while True:
                        if cancel.is_set():return
                        raw=np.frombuffer(block,dtype=np.float32).copy();found=found or len(raw)>0;total+=len(raw)
                        if not len(raw):break
                        final=len(raw)<frames
                        if personal:
                            joined=np.concatenate((carry,raw)) if len(carry) else raw
                            if not playing.is_set():self.emit('speech_state',id=job,state='正在生成你的声音')
                            converted,sr=self.personal.convert(joined,24000,req.get('draft',False),session=job)
                            if cancel.is_set():return
                            # Overlapping context avoids cutting phonemes at the conversion boundary.
                            ratio=len(converted)/len(joined);prefix=0 if first else round(2880*ratio)
                            suffix=0 if final else round(2880*ratio)
                            end=len(converted)-suffix
                            output=converted[prefix:end]
                            source_seconds=(len(joined)-(0 if first else 2880)-(0 if final else 2880))/24000
                            held=(converted[end:],sr,.12) if suffix else None
                            carry=joined[-5760:];first=False
                            if not put((output,sr,source_seconds)):return
                            frames=76800
                        else:
                            if not put((raw,24000,len(raw)/24000)):return
                        if final:held=None;break
                        try:block=decoder.send(frames)
                        except StopIteration:break
                finally:decoder.close()
                if not found and not cancel.is_set():raise RuntimeError('语音服务未返回音频')
                duration[0]=total/24000
                if held is not None:put(held)
            except Exception as exc:put(exc)
            finally:put(None)
        self.emit('speech_state',id=job,state='正在合成')
        threading.Thread(target=prepare,daemon=True).start()
        try:
            device=req.get('device',-1);device=None if device<0 else device
            info=sd.query_devices(device,'output');rate=int(info['default_samplerate']);channels=min(2,int(info['max_output_channels']))
            elapsed=0.0;first_audio=True;last_percent=0
            # Opening the endpoint overlaps synthesis; a single stream spans every converted block.
            with sd.OutputStream(device=device,samplerate=rate,channels=channels,dtype='float32',latency='low') as stream:
                while not cancel.is_set():
                    try:item=ready.get(timeout=.05)
                    except queue.Empty:continue
                    if item is None:break
                    if isinstance(item,Exception):raise item
                    samples,sr,source_seconds=item
                    samples=headroom(samples)
                    if rate!=sr:
                        samples=resample(samples,sr,rate)
                    chunk=max(1,rate//25)
                    for start in range(0,len(samples),chunk):
                        if cancel.is_set():stream.abort();return
                        while pause.is_set():
                            if cancel.wait(.03):stream.abort();return
                        x=samples[start:start+chunk]
                        if channels==2:x=np.repeat(x[:,None],2,axis=1)
                        stream.write(np.ascontiguousarray(x))
                        if first_audio:
                            first_audio=False;playing.set();self.emit('speech_state',id=job,state='正在朗读')
                            self.emit('speech_metrics',id=job,first_audio_seconds=round(time.monotonic()-began,3))
                        seconds=elapsed+(start+len(x))*source_seconds/max(1,len(samples));word=0
                        for offset,pos,_ in boundaries:
                            if offset<=seconds:word=pos
                            else:break
                        known=duration[0] or (boundaries[-1][0]+boundaries[-1][2] if boundaries and network_done.is_set() else 0)
                        percent=max(last_percent,min(99,round(seconds*100/known) if known>0 else round(word*100/max(1,len(text)))))
                        last_percent=percent
                        self.emit('speech_progress',id=job,word=word,percent=percent)
                    elapsed+=source_seconds
            if not cancel.is_set():self.emit('speech_done',id=job)
        except Exception as exc:
            if not cancel.is_set():self.emit('speech_error',id=job,code=type(exc).__name__,message=('语音合成超时，请检查网络' if isinstance(exc,TimeoutError) else str(exc) or type(exc).__name__))
        finally:cancel.set();pause.clear()
