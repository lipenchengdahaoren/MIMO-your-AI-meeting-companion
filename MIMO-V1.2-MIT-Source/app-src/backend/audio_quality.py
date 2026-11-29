import math
import numpy as np
def resample(samples,source_rate,target_rate):
    if source_rate==target_rate:return np.asarray(samples,dtype=np.float32)
    from scipy.signal import resample_poly
    factor=math.gcd(int(source_rate),int(target_rate))
    return resample_poly(samples,int(target_rate)//factor,int(source_rate)//factor).astype(np.float32)
def headroom(samples):
    samples=np.asarray(samples,dtype=np.float32)
    if not np.isfinite(samples).all():raise ValueError('音色模型返回异常音频，请重新试听或更换录音')
    peak=float(np.max(np.abs(samples))) if samples.size else 0
    return samples*(.92/peak) if peak>.92 else samples
