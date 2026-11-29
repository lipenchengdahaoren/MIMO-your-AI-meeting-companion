"""Headless NDJSON bridge; reuses original offline recognition and WASAPI capture."""
import sys,json,threading,time,traceback
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8');sys.stdin.reconfigure(encoding='utf-8')
protocol_out=sys.stdout;lock=threading.Lock(); stop=threading.Event(); worker=None; muted=threading.Event()

def emit(kind,**kw):
    with lock: print(json.dumps(dict(kind=kind,**kw),ensure_ascii=False),flush=True,file=protocol_out)

def run_capture(index):
    from speaker_capture import SpeakerCapture,speaker_devices
    from open_asr import OpenASR
    asr=None
    try:
        device=next(d for d in speaker_devices() if d['index']==index)
        if 'cable' in device['name'].lower():raise ValueError('会议听觉请选择会议对方声音实际播放的耳机/扬声器，不能选择 CABLE')
        def notify(kind,value):
            if kind=='error':stop.set()
            emit('asr',event=kind,value=value)
        asr=OpenASR(notify)
        while not asr.ready.wait(.1):
            if stop.is_set():return
        with SpeakerCapture(device) as capture:
            emit('connected',name=device['name'])
            while not stop.is_set():
                samples=capture.read()
                asr.feed(samples*0 if muted.is_set() else samples,capture.rate)
    except Exception as e:emit('error',message=str(e))
    finally:
        if asr:asr.close()
        emit('disconnected')

from personal_voice import PersonalVoice
personal=PersonalVoice(emit)
import queue
profile_jobs=queue.Queue()
def profile_loop():
    while True:
        req=profile_jobs.get()
        if req is None:return
        try:
            op=req['cmd']
            if op=='profile_root':
                personal.configure(req['path'])
                if req.get('warm'):personal.warmup()
            elif op=='profile_warm':personal.warmup()
            elif op=='profile_status':personal.status()
            elif op=='profile_inputs':personal.inputs()
            elif op=='profile_prepare':personal.prepare(req['path'],req.get('consent',False))
            elif op=='profile_record':personal.start_record(req['device'],req.get('consent',False))
            elif op=='profile_save':
                personal.save(req.get('consent',False))
        except Exception as e:emit('profile_error',message=str(e))
threading.Thread(target=profile_loop,daemon=True).start()

voice=None
for line in sys.stdin:
    try:
        req=json.loads(line);cmd=req['cmd']
        if cmd.startswith('profile_'):
            if cmd=='profile_stop_record':personal.stop_record.set()
            else:profile_jobs.put(req)
        elif cmd.startswith('speech_') or cmd=='outputs':
            if voice is None:
                from voice import Voice
                voice=Voice(emit,personal)
            if cmd=='outputs':emit('outputs',items=voice.devices())
            elif cmd=='speech_start':voice.start(req)
            elif cmd=='speech_tone':voice.start(dict(req,text='',rate=1,tone=True))
            elif cmd=='speech_pause':voice.pause.set() if req['paused'] else voice.pause.clear()
            elif cmd=='speech_stop':voice.stop()
        elif cmd=='mute':
            muted.set() if req['value'] else muted.clear()
        elif cmd=='echo':emit('echo',text=req['text'])
        elif cmd=='devices':
            from speaker_capture import speaker_devices
            emit('devices',items=speaker_devices())
        elif cmd=='connect':
            stop.set()
            if worker:worker.join(4)
            if worker and worker.is_alive():raise RuntimeError('旧音频连接尚未停止，请稍后重试')
            stop.clear();worker=threading.Thread(target=run_capture,args=(req['index'],),daemon=True);worker.start()
        elif cmd=='disconnect':stop.set()
        elif cmd=='shutdown':stop.set();break
        elif cmd=='check':
            from open_asr import load_recognizer
            load_recognizer();emit('check',ok=True)
    except Exception as e:emit('error',message=str(e))
stop.set()
if voice:voice.stop()
personal.close()
if worker:worker.join(3)



