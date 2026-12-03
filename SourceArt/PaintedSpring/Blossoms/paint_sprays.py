"""Build four original blossom sprays for the tree kit's existing quadrant UVs.

Run with Python and numpy (Blender's bundled Python works). The separated
sprays, short stems and pink RGB padding are intentional for masked mipmaps.
"""
import math
from pathlib import Path
import random
import struct
import zlib

import numpy as np


TILE = 512
# Bud clusters and branch tips laid out in the four tiles, in drawing coordinates.
SPRAYS = (
    ((.34,.81), (.27,.62), (.44,.61), (.38,.43), (.57,.37), (.73,.24)),
    ((.22,.72), (.38,.61), (.54,.52), (.47,.31), (.70,.42), (.81,.27)),
    ((.35,.20), (.40,.39), (.58,.48), (.31,.55), (.52,.67), (.44,.82)),
    ((.19,.58), (.35,.47), (.51,.54), (.73,.64), (.61,.35), (.77,.24)),
)


def rgb(code):
    return np.array([int(code[i:i+2], 16) for i in (0, 2, 4)], dtype=float)


class Spray:
    def __init__(self, index):
        self.rng = random.Random(8135 + 59*index)
        self.tile = np.zeros((TILE, TILE, 4))
        self.tile[:, :, :3] = rgb('eac5cf')
        self.points = SPRAYS[index]

    def dab(self, x, y, rx, ry, angle, color, tip=0):
        """A pointed or round brush with a thin antialiased, irregular edge."""
        extent = rx + ry + 2
        x0, x1 = max(int(x-extent),0), min(int(x+extent)+1,TILE)
        y0, y1 = max(int(y-extent),0), min(int(y+extent)+1,TILE)
        yy, xx = np.mgrid[y0:y1,x0:x1]
        dx, dy = xx-x, yy-y
        a = (math.cos(angle)*dx + math.sin(angle)*dy)/rx
        b = (-math.sin(angle)*dx + math.cos(angle)*dy)/ry
        width = np.maximum(.3, 1-tip*np.abs(a))
        d = np.sqrt(a*a + (b/width)**2)
        edge = .018*np.sin(a*6 + b*2) + .025*np.sin(b*5-a*3)
        alpha = np.clip((1 + edge - d)*min(rx,ry)+.5,0,1)
        dst = self.tile[y0:y1,x0:x1]
        wash = .98 + .055*(1-d) + .014*np.sin(a*4-b*1.7)
        out = np.clip(wash[:,:,None]*color,0,255)
        dst[:,:,:3] += (out-dst[:,:,:3])*alpha[:,:,None]
        dst[:,:,3] = np.maximum(alpha, dst[:,:,3])

    def twig(self, start, end, radius, pigment):
        x0, y0 = start
        x1, y1 = end
        angle = math.atan2(y1-y0,x1-x0)
        self.dab((x0+x1)*.5,(y0+y1)*.5,math.dist(start,end)*.52,radius,angle,pigment,.18)

    def flower(self, x, y, radius, tone):
        angle = self.rng.uniform(0, math.tau)
        for n in range(5):
            theta = angle+n*math.tau/5 + self.rng.uniform(-.13,.13)
            length = radius*self.rng.uniform(.82,1.13)
            dx,dy = math.cos(theta)*length, math.sin(theta)*length
            # Two overlapping brush marks leave the slight cleft of a cherry petal.
            petal = tone + self.rng.uniform(-5,6) - dy/radius*5
            for side in (-1,1):
                self.dab(x+.52*dx-side*.104*dy, y+.52*dy+side*.104*dx,
                         length*.52, length*.235, theta+side*.15, petal,.15)
        self.dab(x,y,radius*.14,radius*.09,angle,rgb('bd8085'))
        if radius>15:
            self.dab(x+radius*.063,y-radius*.025,radius*.062,radius*.052,angle,rgb('f8ddad'))

    def draw(self):
        r = self.rng
        clusters = [(x*TILE,y*TILE) for x,y in self.points]
        flowers = []
        for i,(cx,cy) in enumerate(clusters):
            if i:
                join = min(clusters[:i],key=lambda p:math.dist(p,(cx,cy)))
                self.twig(join,(cx,cy),2.5,rgb('886b71'))
            reach = r.uniform(52,72) if i in (1,2,3) else r.uniform(35,51)
            # Alternate glazes by spray and by group; leave sky slivers between arms.
            for j in range(r.randrange(12,18)):
                theta = r.uniform(0,math.tau)
                distance = reach*math.sqrt(r.random())
                dx,dy = math.cos(theta)*distance,math.sin(theta)*distance*.78
                px,py = cx+dx,cy+dy
                radius = r.uniform(15,29)
                if j<3:
                    self.dab(px+dx*.46,py+dy*.46,radius*.80,radius*.32,theta,
                             rgb(r.choice(('889676','a7a682','b29e84'))),.75)
                # Lavender-rose shapes in the underside, pale apricot highlights at the shoulder.
                shade = .46 - .31*dy/reach - .15*dx/reach + r.uniform(-.14,.14)
                flowers.append((shade, px,py,radius))
            theta=r.uniform(0,math.tau)
            tx,ty=cx+math.cos(theta)*reach*1.25,cy+math.sin(theta)*reach
            self.twig((cx,cy),(tx,ty),1.5,rgb('94737b'))
            self.dab(tx,ty,7,4,theta,rgb('cd8e9b'),.32)
        shadow, middle, lit = rgb('ba839c'), rgb('ecc0c7'), rgb('fff0dc')
        for value,x,y,size in sorted(flowers):
            s = np.clip(value,0,1)
            t = np.clip(s*2,0,1)
            tone = shadow+(middle-shadow)*t
            tone += (lit-middle)*max(0,s*2-1)
            self.flower(x,y,size,tone)
        self.tile[:,:,3] *= 255
        return self.tile.clip(0,255).astype(np.uint8)


def save_atlas():
    atlas = np.zeros((TILE*2,TILE*2,4),dtype=np.uint8)
    for i in range(4):
        x,y = i%2*TILE,i//2*TILE
        atlas[y:y+TILE,x:x+TILE] = Spray(i).draw()

    def chunk(tag,data):
        return struct.pack('!I',len(data))+tag+data+struct.pack('!I',zlib.crc32(tag+data))

    raw = b''.join(b'\0'+row.tobytes() for row in atlas)
    content = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR',struct.pack('!2I5B',TILE*2,TILE*2,8,6,0,0,0))
               + chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))
    Path(__file__).with_name('T_SakuraPaintedSprays.png').write_bytes(content)


if __name__ == '__main__':
    save_atlas()
