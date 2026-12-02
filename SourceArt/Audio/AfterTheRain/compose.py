"""Render After the Rain, an original 16-bar street waltz. Python standard library."""
import array
import functools
import math
from pathlib import Path
import struct
import wave

RATE = 32000
STEP = 0.20  # eighth-note pulse, two groups of three per bar
LENGTH = round(16 * 6 * STEP * RATE)
left, right = (array.array("f", [0]) * LENGTH for _ in range(2))

# Bass, upper voicing and tune. Each melody entry is (eighths, MIDI pitch);
# zero is a rest. The answering phrase leaves space for the bell.
bars = [
    (50,(57,61,66),[(1,0),(2,69),(1,73),(2,71)]),
    (47,(57,62,66),[(3,66),(1,0),(1,64),(1,66)]),
    (43,(55,59,66),[(2,69),(1,67),(2,62),(1,64)]),
    (45,(55,59,64),[(4,64),(2,0)]),
    (54,(57,62,66),[(1,0),(1,66),(1,69),(2,74),(1,73)]),
    (47,(57,62,66),[(2,71),(1,66),(3,69)]),
    (52,(55,59,62),[(1,67),(2,64),(1,62),(2,59)]),
    (45,(57,61,67),[(3,61),(3,0)]),
    (55,(59,62,69),[(2,74),(1,76),(2,78),(1,0)]),
    (54,(57,61,64),[(1,73),(2,69),(2,68),(1,69)]),
    (47,(57,62,66),[(3,71),(1,74),(2,73)]),
    (52,(56,62,66),[(2,71),(1,68),(2,66),(1,0)]),
    (43,(55,59,66),[(1,0),(2,67),(1,69),(2,74)]),
    (50,(57,62,66),[(2,73),(1,69),(2,66),(1,64)]),
    (45,(55,61,64),[(1,62),(2,64),(1,69),(2,61)]),
    (50,(57,62,66),[(4,62),(2,0)]),
]


@functools.lru_cache(None)
def voice(kind, pitch, beats):
    sustain = beats * STEP
    release = {"reed": .095, "keys": .18, "bass": .08, "bell": .34, "tick": .035}[kind]
    freq = 440 * 2**((pitch-69)/12)
    samples = array.array("f")
    for n in range(round((sustain+release)*RATE)):
        t = n/RATE
        ph = math.tau*freq*t
        if kind == "reed":
            ph += .016 * math.sin(math.tau*4.7*t) * min(t/.32,1)
            v = (.75*math.sin(ph)+.16*math.sin(2*ph)+.12*math.sin(3*ph)) * (.73+.27*math.exp(-8*t))
        elif kind == "keys":
            v = math.sin(ph+.7*math.exp(-15*t)*math.sin(2*ph)) * math.exp(-5*t)
        elif kind == "bass":
            v = (.82*math.sin(ph)+.15*math.sin(2*ph)+.05*math.sin(3*ph))*math.exp(-1.6*t)
        elif kind == "bell":
            v = (.73*math.sin(ph)+.2*math.sin(2.01*ph)+.1*math.sin(3.97*ph))*math.exp(-5*t)
        else:
            v = (.55*math.sin(ph)+.45*math.sin(1.63*ph))*math.exp(-78*t)
        attack = .026 if kind == "reed" else .006
        env = min(1,t/attack) * max(0, 1-max(0,t-sustain)/release)**2
        samples.append(v*env)
    return samples


def note(kind, pitch, start, beats, gain, pan):
    data = voice(kind,pitch,beats)
    for delay, level, position in [(0,gain,pan),(.107,gain*.105,-pan)]:
        offset = round((start*STEP+delay)*RATE)
        gl = level * math.sqrt((1-position)/2)
        gr = level * math.sqrt((1+position)/2)
        for n, sample in enumerate(data):
            i = (offset+n) % LENGTH  # wrap release and echo across the loop seam
            left[i] += gl*sample
            right[i] += gr*sample


def render():
    for bar,(root,chord,melody) in enumerate(bars):
        start = bar*6
        assert sum(length for length,_ in melody)==6
        t = start
        for length,pitch in melody:
            if pitch:
                note("reed",pitch,t,length*.88,.34,-.09)
            t += length
        for beat,pitch in [(0,root-12),(3,root-5)]:
            note("bass",pitch,start+beat,1.9,.30,0)
        for beat,idx in [(0,0),(1,1),(2,2),(3.5,1),(5,2)]:
            note("keys",chord[idx],start+beat,.87,.18,-.46)
        if bar in (1,3,7,11,15):
            for beat,pitch in [(3.5,chord[1]+12),(4.5,chord[0]+12),(5.5,chord[2]+12)]:
                note("bell",pitch,start+beat,.47,.14,.55)
        for beat in (0,3,5):
            note("tick",81 if beat==3 else 87,start+beat,.14,.044,.28)
    peak = max(max(map(abs,left)),max(map(abs,right)))
    pcm = bytearray(LENGTH*4)
    for i,(l,r) in enumerate(zip(left,right)):
        struct.pack_into("<hh",pcm,i*4,round(l/peak*23000),round(r/peak*23000))
    with wave.open(str(Path(__file__).with_name("AfterTheRain.wav")),"wb") as output:
        output.setparams((2,2,RATE,LENGTH,"NONE","not compressed"))
        output.writeframes(pcm)


if __name__ == "__main__":
    render()
