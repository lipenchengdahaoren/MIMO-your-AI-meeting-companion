# MIMO integration of MIT-licensed OpenVoice V2; original watermark is retained.
import contextlib,hashlib,threading,sys,os
from pathlib import Path
import numpy as np
class VoiceModel:
    def __init__(self,root,emit):
        self.source_embeddings={};self.root=Path(root);self.emit=emit;self.converter=None;self.model_lock=threading.RLock();self.model_dir=Path(__file__).parent/'models/openvoice-v2'

    def engine(self):
        with self.model_lock:
            if self.converter is None:
                self.emit('profile_info',message='正在准备声音，首次使用需要稍等…')
                import torch
                torch.set_num_threads(max(1,min(4,os.cpu_count() or 2)))
                with contextlib.redirect_stdout(sys.stderr):
                    from openvoice.api import ToneColorConverter
                    import wavmark
                    # Use the original watermark model from the bundled file, not a network download.
                    original=wavmark.load_model
                    wavmark.load_model=lambda:original(str(self.model_dir/'wavmark.pkl'))
                    try:
                        converter=ToneColorConverter(str(self.model_dir/'config.json'),device='cpu')
                        converter.load_ckpt(str(self.model_dir/'checkpoint.pth'))
                    finally:wavmark.load_model=original
                self.converter=converter
            return self.converter

    def embedding(self,path):
        converter=self.engine();key=hashlib.sha256(Path(path).read_bytes()).hexdigest();cache=self.root/(key+'.npy')
        import torch
        if cache.is_file():return torch.from_numpy(np.load(cache,allow_pickle=False)).to('cpu')
        with contextlib.redirect_stdout(sys.stderr):se=converter.extract_se(str(path))
        np.save(cache,se.detach().cpu().numpy(),allow_pickle=False);return se

    def convert(self,samples,rate,draft=False,session=None):
        with self.model_lock:
            path=self.root/('pending.wav' if draft else 'reference.wav')
            if not path.is_file():raise ValueError('请先录制、试听并保存本人音色；未自动切换其他声音')
            import soundfile as sf
            converter=self.engine();target=self.embedding(path);source=self.root/'source-current.wav';sf.write(str(source),samples,rate,subtype='PCM_16')
            with contextlib.redirect_stdout(sys.stderr):
                if session and session in self.source_embeddings:src=self.source_embeddings[session]
                else:
                    src=converter.extract_se(str(source))
                    if session:
                        if len(self.source_embeddings)>=4:self.source_embeddings.pop(next(iter(self.source_embeddings)))
                        self.source_embeddings[session]=src
                converted=converter.convert(str(source),src,target,message='MIMO')
            return np.asarray(converted,dtype=np.float32),int(converter.hps.data.sampling_rate)

