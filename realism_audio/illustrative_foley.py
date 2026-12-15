"""Original illustrative mechanism sound, not recorded engine audio or physics simulation."""
import math, random, wave, array, sys
from pathlib import Path
RATE=48000
DURATION=6.0
CYCLE=3.0

def generate(path):
    rng=random.Random(421); buf=array.array('h'); low=0.; prev=0.
    for k in range(round(RATE*DURATION)):
        t=k/RATE; theta=2*math.pi*t/CYCLE
        # Subtle drive hum and sliding texture modulated by piston velocity proxy.
        speed=abs(math.sin(theta)); noise=rng.uniform(-1,1); low=.96*low+.04*noise
        friction=(noise-low)*(.018+.024*speed)
        hum=.055*math.sin(2*math.pi*83*t)+.022*math.sin(2*math.pi*166*t)
        # Stylized, low-level transitions aligned to stroke endpoints, not combustion events.
        u=t%(CYCLE/2); click=.035*math.exp(-u*32)*math.sin(2*math.pi*630*u)
        fade=min(1,t/.08,(DURATION-t)/.10)
        x=max(-.95,min(.95,(hum+friction+click)*fade))
        buf.append(round(x*32767))
    if sys.byteorder!='little':buf.byteswap()
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(buf.tobytes())
if __name__=='__main__':generate(Path(sys.argv[1]))
