"""Offline Chinese streaming speech recognition using upstream sherpa-onnx.
Only final endpoint text is forwarded. Audio is kept in memory.
"""
import os, queue, threading, sys
from pathlib import Path
import numpy as np

MODEL_NAME='sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01'
MODEL_URL='https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/'+MODEL_NAME+'.tar.bz2'
MODEL_FILES=('model.int8.onnx','tokens.txt')

def user_model_dir():
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.cache')))/'VoiceBridge'/'models'/MODEL_NAME

def model_search_dirs():
    candidates=[Path(__file__).resolve().parent/'models'/MODEL_NAME]
    bundle=getattr(sys,'_MEIPASS',None)
    if bundle:candidates.append(Path(bundle)/'models'/MODEL_NAME)
    candidates.append(user_model_dir())
    return list(dict.fromkeys(candidates))

def find_model_dir():
    return next((p for p in model_search_dirs() if all((p/n).is_file() for n in MODEL_FILES)),None)

def model_dir():
    return find_model_dir() or user_model_dir()

def load_recognizer():
    p=find_model_dir()
    if p is None:
        locations='\n'.join(f' - {p}' for p in model_search_dirs())
        raise RuntimeError('未找到完整的中文听觉模型（需要 model.int8.onnx 和 tokens.txt），离线包不完整或尚未安装模型。已查找：\n'+locations+'\n请补齐离线包，或双击 install_asr.bat 安装（约25MB模型，另有运行库）。')
    import sherpa_onnx
    return sherpa_onnx.OnlineRecognizer.from_zipformer2_ctc(tokens=str(p/'tokens.txt'), model=str(p/'model.int8.onnx'), num_threads=2, sample_rate=16000, provider='cpu', enable_endpoint_detection=True, rule1_min_trailing_silence=2.4, rule2_min_trailing_silence=.6, rule3_min_utterance_length=18)

class OpenASR:
    def __init__(self,emit,loader=None):
        self.emit=emit;self.loader=loader or load_recognizer
        self.ready=threading.Event();self.stop_event=threading.Event();self.q=queue.Queue(maxsize=80);self.processing=False
        threading.Thread(target=self.run,daemon=True).start()
    def notify(self,kind,value):
        if not self.stop_event.is_set():self.emit(kind,value)
    def feed(self,samples,rate):
        if not self.ready.is_set() or self.stop_event.is_set():return
        x=np.asarray(samples,dtype=np.float32).reshape(-1).copy()
        if not x.size:return
        # Set pending synchronously before the audio is delivered to the worker.
        if float(np.sqrt(np.mean(x*x)))>=.012:self.processing=True
        try:self.q.put_nowait((x,int(rate)))
        except queue.Full:
            self.ready.clear();self.notify('error','本地听觉积压，已停止。请关闭占用 CPU 的程序后重新连接。');self.close()
    def close(self):self.stop_event.set();self.ready.clear();self.processing=False
    def run(self):
        try:
            r=self.loader();s=r.create_stream();pending=False;quiet=0.0;voiced=0.0;announced=False
            if self.stop_event.is_set():return
            self.ready.set();self.notify('status','开源本地听觉已就绪 · 无需百炼 Key')
            while not self.stop_event.is_set():
                try:x,rate=self.q.get(timeout=.2)
                except queue.Empty:continue
                active=float(np.sqrt(np.mean(x*x)))>=.012
                if active:
                    pending=True;quiet=0.0;voiced+=len(x)/rate
                    if voiced>=.3 and not announced:self.notify('speech_start','检测到对方说话');announced=True
                elif pending:quiet+=len(x)/rate
                s.accept_waveform(rate,x)
                while r.is_ready(s):
                    if self.stop_event.is_set():return
                    r.decode_stream(s)
                result=r.get_result(s).strip()
                if result:pending=True
                if r.is_endpoint(s) or (pending and quiet>=2.5):
                    if result:self.notify('text',result)
                    elif pending:self.notify('status','检测到声音，但没有可靠文字，等待下一次发言')
                    r.reset(s);pending=False;quiet=0.0;voiced=0.0;announced=False
                self.processing=pending or not self.q.empty()
        except Exception as exc:
            self.ready.clear();self.processing=False;self.notify('error',str(exc))

if __name__=='__main__':
    # Verify the actual model can load, not merely that files exist.
    load_recognizer();print('Local Chinese ASR model loaded successfully.')
