import sys,json,os
from pathlib import Path
import numpy as np
base=Path.cwd();app=base/'work/fixes-v1.2/app'
sys.path.insert(0,str(app/'backend'))
from audio_quality import resample,headroom
source=np.sin(2*np.pi*18000*np.arange(48000)/48000).astype(np.float32)
old=np.interp(np.arange(22050)*48000/22050,np.arange(len(source)),source)
new=resample(source,48000,22050)
ratio=float(np.sqrt(np.mean(new[100:-100]**2))/np.sqrt(np.mean(old[100:-100]**2)))
assert ratio<.01,ratio
assert len(resample(np.zeros(24000,dtype=np.float32),24000,48000))==48000
assert abs(float(np.max(np.abs(headroom(np.array([-1.7,0,1.8],dtype=np.float32)))))-.92)<1e-5
try:headroom(np.array([np.nan],dtype=np.float32));raise AssertionError('accepted NaN')
except ValueError:pass
os.environ['NUMBA_CACHE_DIR']=str(base/'work/fixes-v1.2/numba-cache')
import soundfile as sf
from personal_voice import PersonalVoice
p=PersonalVoice(lambda *a,**k:None);p.configure(base/'work/fixes-v1.2/test-profile')
try:
 p.prepare(base/'outputs/MIMO-WPF-V3.5.1/qa/clone-test/synthetic-reference.wav',True);p.save(True)
 source,rate=sf.read(str(base/'outputs/MIMO-WPF-V3.5.0/qa/clone-test/profile/source-current.wav'),dtype='float32')
 audio,rate=p.convert(source,rate,session='qa-utterance');audio=headroom(resample(audio,rate,48000))
 assert np.isfinite(audio).all() and np.max(np.abs(audio))<=.93
 sf.write(str(base/'work/fixes-v1.2/synthetic-converted.wav'),audio,48000,subtype='FLOAT')
 result=dict(passed=True,alias_rms_ratio=ratio,converted_peak=float(np.max(np.abs(audio))),seconds=len(audio)/48000,synthetic_only=True,subjective_quality_and_remote_call_not_verified=True)
 (base/'work/fixes-v1.2/audio-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
finally:p.close()
