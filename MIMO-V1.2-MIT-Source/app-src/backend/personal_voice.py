"""MIMO local OpenVoice V2 adapter. User references never leave this machine.
OpenVoice code/model: MIT, MyShell.ai. The upstream watermark remains enabled.
The base Edge TTS text request is unchanged; this module only converts tone color.
"""
import contextlib,hashlib,io,json,os,threading,time,wave,sys
from pathlib import Path
import numpy as np
from audio_quality import resample,headroom

class PersonalVoice:
    def __init__(self, emit):
        self.emit=emit;self.root=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'MIMO-WPF/personal-voice'
        self.model_dir=Path(__file__).parent/'models/openvoice-v2'
        self.worker=None;self.io_lock=threading.RLock();self.converter=None;self.model_lock=threading.RLock();self.stop_record=threading.Event();self.record_thread=None
    def configure(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.status()
    def _call(self,request):
        with self.io_lock:
            import subprocess
            if self.worker is None or self.worker.poll() is not None:
                env=os.environ.copy();env['OPENBLAS_NUM_THREADS']='1';env['OMP_NUM_THREADS']='4'
                self.worker=subprocess.Popen([sys.executable,'-u',str(Path(__file__).parent/'voice_model_worker.py'),str(self.root)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=env)
            self.worker.stdin.write(json.dumps(request,ensure_ascii=False)+'\n');self.worker.stdin.flush()
            while True:
                line=self.worker.stdout.readline()
                if not line:raise RuntimeError('本机音色模型进程意外退出，请重新尝试')
                result=json.loads(line)
                if result.get('kind')=='info':self.emit('profile_info',message=result['message']);continue
                if result.get('kind')=='error':raise RuntimeError(result['message'])
                return result
    def warmup(self):
        if not (self.root/'reference.wav').is_file():return
        self.emit('profile_warming',message='正在准备你的声音，可以先输入发言内容…')
        self._call(dict(op='warm'))
        self.emit('profile_warm_ready',message='声音已准备好，可以开始发言。')
    def status(self):
        self.emit('profile_status',ready=(self.root/'profile.json').is_file() and (self.root/'reference.wav').is_file(),pending=(self.root/'pending.wav').is_file())
    def engine(self):
        return self
    def detect_watermark(self,audio,n_repeat):
        import soundfile as sf
        path=self.root/'detect-test.wav';sf.write(str(path),audio,22050,subtype='FLOAT')
        return self._call(dict(op='detect',path=str(path),n_repeat=n_repeat))['watermark']
    def inputs(self):
        import sounddevice as sd
        devices=[(i,d) for i,d in enumerate(sd.query_devices()) if d['max_input_channels']>0 and 'cable' not in d['name'].lower()]
        preferred=[(i,d) for i,d in devices if sd.query_hostapis(d['hostapi'])['name']=='Windows WASAPI']
        seen=set();out=[]
        for i,d in preferred or devices:
            if d['name'] in seen:continue
            seen.add(d['name']);out.append(dict(index=i,name=d['name']))
        self.emit('profile_inputs',items=out)
    def prepare(self,path,consent):
        if not consent:raise ValueError('请先确认录音为本人声音')
        import soundfile as sf
        file=Path(path)
        if not file.is_file() or file.stat().st_size>30*1024*1024:raise ValueError('请选择 30MB 以内的本人录音')
        try:audio,rate=sf.read(str(file),dtype='float32',always_2d=True);audio=audio[:,int(np.argmax(np.mean(audio*audio,axis=0)))]
        except Exception:
            import miniaudio
            decoded=miniaudio.decode_file(str(file),output_format=miniaudio.SampleFormat.FLOAT32,nchannels=1,sample_rate=24000)
            audio=np.frombuffer(decoded.samples,dtype=np.float32);rate=24000
        seconds=len(audio)/rate
        if not 3<=seconds<=30:raise ValueError('请提供 3–30 秒的录音，建议 5–15 秒')
        if not np.isfinite(audio).all() or float(np.sqrt(np.mean(audio*audio)))<.008:raise ValueError('录音声音太小或没有有效声音，请重新录制')
        if float(np.mean(np.abs(audio)>=.995))>.001:raise ValueError('录音有明显削波，请降低麦克风增益后重录')
        if rate!=22050:audio=resample(audio,rate,22050)
        audio=headroom(audio)
        self.root.mkdir(parents=True,exist_ok=True);sf.write(str(self.root/'pending.wav'),audio,22050,subtype='PCM_16')
        self.emit('profile_prepared',seconds=round(seconds,1),message='录音已准备好，点击“试听我的声音”听听效果。')
    def start_record(self,device,consent):
        if not consent:raise ValueError('请先确认录制本人声音')
        if self.record_thread and self.record_thread.is_alive():raise ValueError('录音正在进行，请先结束')
        self.stop_record.clear()
        def run():
            import sounddevice as sd
            import soundfile as sf
            try:
                info=sd.query_devices(device,'input');rate=int(info['default_samplerate']);parts=[]
                with sd.InputStream(device=device,samplerate=rate,channels=min(2,int(info['max_input_channels'])),dtype='float32') as stream:
                    self.emit('profile_recording',message='正在录音，正常说话即可；完成后点结束，最多录制 15 秒')
                    total=0
                    while not self.stop_record.is_set() and total<rate*15:
                        block,_=stream.read(rate//10);parts.append(block.copy());total+=len(block)
                if not parts:raise ValueError('没有录到声音')
                self.root.mkdir(parents=True,exist_ok=True);path=self.root/'recording.wav';sf.write(str(path),np.concatenate(parts),rate,subtype='PCM_16');self.prepare(path,True)
            except Exception as exc:self.emit('profile_error',message=str(exc))
        self.record_thread=threading.Thread(target=run,daemon=True);self.record_thread.start()
    def embedding(self,path):
        return self._call(dict(op='embed',path=str(path)))
    def save(self,consent):
        if not consent:raise ValueError('请先确认录音为本人声音')
        with self.model_lock:
            pending=self.root/'pending.wav'
            if not pending.is_file():raise ValueError('请先录制或导入本人声音')
            self.embedding(pending)
            import shutil
            if (self.root/'reference.wav').is_file():shutil.copyfile(self.root/'reference.wav',self.root/'reference.previous.wav')
            temp=self.root/'reference.new.wav';shutil.copyfile(pending,temp);os.replace(temp,self.root/'reference.wav')
            meta=self.root/'profile.new.json';meta.write_text(json.dumps(dict(engine='OpenVoice-V2',created=time.time(),consent=True)),encoding='utf-8');os.replace(meta,self.root/'profile.json')
            self.warmup()
            self.emit('profile_saved',ready=True,message='你的声音已保存并启用，可以开始发言。')
    def convert(self,samples,rate,draft=False,session=None):
        import uuid,soundfile as sf
        source=self.root/('input-'+uuid.uuid4().hex+'.wav');sf.write(str(source),samples,rate,subtype='PCM_16')
        try:
            result=self._call(dict(op='convert',path=str(source),draft=draft,session=session));target=Path(result['path'])
            try:audio,sr=sf.read(str(target),dtype='float32');return audio,sr
            finally:target.unlink(missing_ok=True)
        finally:source.unlink(missing_ok=True)
    def close(self):
        if self.worker is not None and self.worker.poll() is None:
            self.worker.kill()
            try:self.worker.wait(timeout=1)
            except Exception:pass
        self.stop_record.set()
        if self.record_thread:self.record_thread.join(2)

