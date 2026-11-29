"""Numerical/model runtime isolated from PortAudio Windows DLLs. No microphone/network I/O."""
import sys,json,contextlib,uuid
from pathlib import Path
import soundfile as sf
sys.stdin.reconfigure(encoding='utf-8');sys.stdout.reconfigure(encoding='utf-8');out=sys.stdout
from voice_model import VoiceModel

def emit(kind,**kw):print(json.dumps(dict(kind=kind,**kw),ensure_ascii=False),file=out,flush=True)
core=VoiceModel(Path(sys.argv[1]),lambda kind,**kw:emit('info',message=kw.get('message','')))
for line in sys.stdin:
    try:
        req=json.loads(line)
        if req['op']=='warm':
            ref=core.root/'reference.wav'
            if not ref.is_file():raise ValueError('请先保存本人音色')
            core.embedding(ref);samples,rate=sf.read(str(ref),dtype='float32');core.convert(samples[:rate*3],rate);emit('ok')
        elif req['op']=='embed':core.embedding(req['path']);emit('ok')
        elif req['op']=='convert':
            samples,rate=sf.read(req['path'],dtype='float32')
            converted,sr=core.convert(samples,rate,req.get('draft',False),req.get('session'));path=core.root/('output-'+uuid.uuid4().hex+'.wav');sf.write(str(path),converted,sr,subtype='FLOAT');emit('ok',path=str(path))
        elif req['op']=='detect':
            audio,_=sf.read(req['path'],dtype='float32');emit('ok',watermark=core.engine().detect_watermark(audio,req['n_repeat']))
    except Exception as e:emit('error',message=str(e))
