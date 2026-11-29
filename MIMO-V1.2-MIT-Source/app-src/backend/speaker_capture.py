"""Windows render-endpoint loopback via PyAudioWPatch, not microphone capture."""
import queue
import numpy as np


def speaker_devices():
    import pyaudiowpatch as pa
    with pa.PyAudio() as p:
        devices=[dict(d) for d in p.get_loopback_device_info_generator()
                 if 'cable' not in d['name'].lower() and d['maxInputChannels']>0]
        try: default=p.get_default_wasapi_loopback()['index']
        except (OSError,LookupError): default=None
        return sorted(devices,key=lambda d:d['index']!=default)


class SpeakerCapture:
    def __init__(self, device):
        self.device=device;self.rate=int(device['defaultSampleRate']);self.channels=int(device['maxInputChannels']);self.block=max(1,self.rate//20)
        self.frames=queue.Queue(maxsize=20);self.failed=False;self.stream=None;self.p=None
    def __enter__(self):
        import pyaudiowpatch as pa
        self.p=pa.PyAudio()
        def callback(data,count,info,status):
            if status:self.failed=True
            try:self.frames.put_nowait(data)
            except queue.Full:self.failed=True
            return (None,pa.paContinue)
        try:
            self.stream=self.p.open(format=pa.paInt16,channels=self.channels,rate=self.rate,input=True,input_device_index=self.device['index'],frames_per_buffer=self.block,stream_callback=callback)
        except Exception:
            self.p.terminate();raise
        return self
    def read(self):
        if self.failed or not self.stream.is_active():raise RuntimeError('播放声音回采中断或积压，请重新连接设备。')
        try:data=self.frames.get(timeout=.075)
        except queue.Empty:
            # WASAPI can provide no packets during silence. This is not evidence of audible speech.
            return np.zeros(self.block,dtype=np.float32)
        if not data:return np.zeros(self.block,dtype=np.float32)
        return np.frombuffer(data,dtype='<i2').reshape(-1,self.channels).astype(np.float32).mean(axis=1)/32768.0
    def __exit__(self,*_):
        try:
            if self.stream:self.stream.close()
        finally:
            if self.p:self.p.terminate()
