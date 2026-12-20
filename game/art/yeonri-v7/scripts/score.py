"""1978, After Hours. Original 32-bar cue for Yeonri. Regenerate with Python, numpy, scipy and ffmpeg."""
import numpy as np
from scipy.signal import butter,sosfilt,fftconvolve
import subprocess
sr=32000
beat=.875
N=int(sr*beat*128)
out=np.zeros((N,2),np.float32)
rng=np.random.default_rng(1978)
def put(offset,data,pan):
 i=round(offset*beat*sr)%N
 d=data[:,None]*np.sqrt(np.array([[1-pan,1+pan]]))
 n=min(len(d),N-i)
 out[i:i+n]+=d[:n]
 if n<len(d):out[:len(d)-n]+=d[n:]
def note(at,m,mode,volume,length,pan=0):
 t=np.arange(int(sr*length*beat))/sr
 f=440*2**((m-69)/12)
 a=2*np.pi*f*t
 if mode=='felt':
  v=(np.sin(a+.15*np.sin(a*2)*np.exp(-6*t))+.29*np.sin(2.003*a)+.12*np.sin(3.01*a)*np.exp(-4*t)+.075*np.sin(5.014*a)*np.exp(-8*t))
  v*=np.exp(-1.95*t)*(1-np.exp(-180*t))
 elif mode=='chip':
  v=sum(np.sin((2*j+1)*a)/(2*j+1)**1.8 for j in range(5))
  v=np.round(v*23)/23*np.exp(-3.5*t)*(1-np.exp(-120*t))
 elif mode=='cell':
  v=(np.sin(a)+.38*np.sin(a*2)+.15*np.sin(a*3))*np.exp(-1.23*t)*(1-np.exp(-23*t))
 elif mode=='glass':
  v=(np.sin(a)+.33*np.sin(a*2.001)+.12*np.sin(a*4.03)*np.exp(-4*t))*np.exp(-1.14*t)*(1-np.exp(-90*t))
 else:
  v=.5*(np.sin(.998*a)+np.sin(1.002*a+.1*np.sin(4*t)))+.125*np.sin(2*a)
  v*=np.sin(np.pi*t/(length*beat))**1.6
 put(at,volume*v*np.minimum(1,(t[-1]-t)*14),pan)
chords=[(38,53,57,64),(34,53,57,62),(31,50,58,65),(33,52,55,61),
 (38,53,57,60),(36,52,55,62),(34,50,57,65),(33,52,58,61),
 (31,50,57,58),(36,52,55,62),(41,53,57,64),(37,52,55,58),
 (38,53,57,62),(34,53,57,64),(35,50,53,59),(33,52,55,61)]
mel=[[(.5,76),(1.5,77),(2,69),(3.5,74)],[(0,72),(2.5,69)],[(1,67),(1.5,69),(2,70),(3,65)],[(0,64),(2,61)],
 [(0,69),(1.5,72),(2,76),(3,77)],[(0,79),(1,76),(2.5,72)],[(.5,74),(2,69),(3,65)],[(1,64),(2.5,70),(3,69)],
 [(0,67),(1,74),(2,77),(3.5,76)],[(0,72),(1.5,67),(2,64)],[(.5,69),(1.5,72),(2.5,76)],[(0,73),(2,70),(3,67)],
 [(0,65),(1,69),(2.5,74)],[(1,72),(2,69),(3,65)],[(0,62),(1.5,65),(2,71)],[(0,70),(1.5,64),(2.5,61)]]
for bar in range(32):
 i=bar%16;b=4*bar;root,x,y,z=chords[i]
 note(b,root,'cell',.29,3.9,-.06)
 if 4<=bar<30:note(b+2.5,root+12,'cell',.108,1.44,.09)
 for k,m in enumerate([x,y,z]):
  note(b-.48,m,'pad',.078,4.94,[-.54,.18,.5][k])
  note(b+[0,.51,1.02][k],m,'felt',.15-k*.016,2.7,-.27)
 if bar not in [0,3,15,16,31]:
  for j,m in enumerate([y,z,x,z]):note(b+2+j/2,m,'chip',.053 if bar<16 else .082,1,.44)
 if bar not in [0,1,16,31]:
  for j,(offset,m) in enumerate(mel[i]):
   note(b+offset,m,'felt' if bar<16 else 'glass',.195 if bar<16 else .127,3.3,.12)
   if j==0 and bar>=8:note(b+offset+.75,m+12,'chip',.051,1.6,-.45)
 if 7<=bar<30:
  for j in range(4):
   t=np.arange(2400)/sr
   v=(np.sin(2*np.pi*(1340+370*(j%2))*t)+rng.normal(0,.64,len(t)))*np.exp(-112*t)
   put(b+j,v*.032,(-1)**j*.55)
# Circular delays and short stereo room response allow the tail to cross the loop point.
dry=out.copy()
for delay,gain in [(.75,.13),(1.5,.069),(2.25,.033)]:out+=gain*np.roll(dry[:,::-1],int(sr*beat*delay),axis=0)
for c in range(2):
 t=np.arange(sr*3)/sr
 h=sosfilt(butter(2,2900,fs=sr,output='sos'),rng.normal(size=len(t)))*np.exp(-2.5*t)
 h[:800]=0;h/=np.linalg.norm(h)
 wet=fftconvolve(dry[:,c],h)
 out[:,c]+=.205*wet[:N];out[:len(wet)-N,c]+=.205*wet[N:]
out=np.tanh(out*1.24)*.84
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(sr),'-ac','2','-i','-','-metadata','title=연리마을 · 마지막 당직','-b:a','128k','score.mp3'],input=out.astype('f').tobytes(),check=True)
