"""Paint three continuous woodland panoramas and export their shaped ridgelines in metres.

Run with Blender background Python. The near mesh keeps the existing village, orchards
and terraced ground from the town horizon. Only the far terrain is replaced.
"""
import math
from pathlib import Path
import struct
import zlib

import bpy
import bmesh
import numpy as np


OUT = Path(__file__).resolve().parent
OLD = OUT.parents[1] / 'Environment/TownHorizon/SM_SakuraTownHorizon.fbx'
W, H = 4096, 256
PALETTES = [
    ((54,99,88),(114,155,104),(99,134,111)),
    ((81,120,134),(140,165,148),(131,155,160)),
    ((127,156,174),(174,187,192),(158,176,191)),
]


def skyline(a, band):
    phases = ((3, .6), (4, -1.3), (3, 2.25))
    n, p = phases[band]
    base, relief = [(18, 4.3), (38, 7.5), (62, 13.5)][band]
    shape = (np.sin(n*a+p)+.56*np.cos((n+4)*a-.4)+.28*np.sin(13*a+p)
             +.15*np.cos(27*a+1.7)+.055*np.sin(69*a-.2))
    crowns = (.40 + .19*np.sin(a*91+p)) * np.abs(np.cos(a*(167-band*21)+p))
    return base+relief*shape+crowns


def stamp(im, x, y, rx, ry, tilt, pigment, opacity):
    """Tapered strokes have one softer edge, as a brush meeting a darker wash."""
    if y+ry<0 or y-ry>=H:
        return
    xs = np.arange(int(x-rx)-2,int(x+rx)+3)
    spread = abs(tilt)*rx+ry
    ys = np.arange(max(0,int(y-spread)-1),min(H,int(y+spread)+2))
    if not len(ys):
        return
    dx = (xs[None,:]-x)/rx
    dy = (ys[:,None]-y-(xs[None,:]-x)*tilt)/ry
    a = np.clip((1-dx*dx-dy*dy)*3.,0,1)[:,:,None]*opacity
    ix = np.ix_(ys, xs%W)
    im[ix] += a*(pigment-im[ix])


def paint(band):
    rng = np.random.default_rng(6811+band)
    a = np.arange(W)[None,:] * math.tau/W
    v = (np.arange(H)[:,None]+.5)/H  # zero on the skyline
    shade, sun, haze = map(lambda c: np.array(c,dtype=np.float32),PALETTES[band])
    # Interlocking spurs descend from individual summits. Twist the surface
    # horizontally through height so gullies taper instead of forming stripes.
    t = a+v*(.095*np.sin(4*a+band)+.04*np.cos(9*a+.7))
    turn = np.sin(13*t+.72*np.sin(5*t)+band)+.55*np.sin(23*t-.7)+.15*np.sin(46*t)
    wash = .08*np.sin(62*t+v*6.2)+.055*np.sin(31*t-v*11)
    sunlight = np.clip(.45+.27*turn+wash,0,1)[:,:,None]
    im = (shade+(sun-shade)*sunlight).astype(np.float32)
    mist = (.12+.30*v**1.4)[:,:,None]
    im += (haze-im)*mist
    # Forest stands and sunlit edges form broad marks at a distance and finer
    # leaf-shaped dabs toward the nearer terraces.
    for i in range([2200,1400,600][band]):
        x,y = rng.uniform(0,W),rng.uniform(-5,H*.96)
        base = im[min(H-1,max(0,round(y))),round(x)%W].copy()
        tint = rng.choice([-1.,1.]) * rng.uniform(5,18) * (1-.16*band)
        if band==0 and i%39==0:
            brush = base*.39+np.array([174,155,150])*.61
        else:
            brush = base+tint*np.array([1,.87,.58])
        rx = rng.uniform(3.,14.)*(1.+.22*band)
        ry = rng.uniform(1.1,4.8)
        tilt = rng.uniform(-.20,.21)
        for j in range(rng.integers(3,9)):
            stamp(im,x+j*rx*.62,y+math.sin(j*.7)*ry+rng.uniform(-2,2),
                  rx*rng.uniform(.55,1.2),ry*rng.uniform(.58,1.3),tilt,brush,.72)
    return np.uint8(np.clip(im,0,255).round())


def atlas():
    rows = [paint(k) for k in range(3)]
    pixels = np.concatenate(rows+[np.tile(rows[-1][-1:],(H,1,1))],axis=0)
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    raw = b''.join(b'\0'+row.tobytes() for row in pixels)
    (OUT/'T_WoodlandGouache.png').write_bytes(
        b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',W,H*4,8,2,0,0,0))
        +chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))


def export(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(OUT/(obj.name+'.fbx')),use_selection=True,
        object_types={'MESH'},axis_forward='-Y',axis_up='Z',use_triangles=True,
        apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',colors_type='SRGB',
        mesh_smooth_type='FACE',bake_anim=False)


def build():
    atlas()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(OLD))
    village = bpy.context.selected_objects[0]
    bm = bmesh.new()
    bm.from_mesh(village.data)
    beyond = [v for v in bm.verts if math.hypot(v.co.x,v.co.y)>118]
    bmesh.ops.delete(bm,geom=beyond,context='VERTS')
    bm.to_mesh(village.data)
    bm.free()
    village.name='SM_SatoyamaVillage'
    export(village)

    pts, faces, uvs = [], [], []
    count = 1408
    for band,r in enumerate((117.,181.,246.)):
        first=len(pts)
        for i in range(count+1):
            a = (i%count)*math.tau/count
            # A gentle depth offset separates the ridges when walking across town.
            radius = r+3*math.sin(6*a+band)
            for top in (False,True):
                pts.append((radius*math.cos(a),radius*math.sin(a),
                            float(skyline(a,band)) if top else -7.))
                # Four rows, top-down in the PNG. Inset the bands for mip filtering.
                row = 2. if top else H-2.
                uvs.append((i/count,1-(band*H+row)/(4*H)))
        for i in range(count):
            v=first+i*2
            faces.append((v,v+2,v+3,v+1))
    mesh=bpy.data.meshes.new('Painted woodland ridges')
    mesh.from_pydata(pts,[],faces)
    mesh.update()
    uv=mesh.uv_layers.new(name='Paint')
    for loop in mesh.loops:
        uv.data[loop.index].uv=uvs[loop.vertex_index]
    ridges=bpy.data.objects.new('SM_PaintedForestRidges',mesh)
    bpy.context.collection.objects.link(ridges)
    export(ridges)


if __name__=='__main__':
    build()
