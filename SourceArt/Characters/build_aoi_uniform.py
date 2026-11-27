"""Original HANA uniform texture/preview on the licensed, preserved base mesh.

Run with Blender --background --python. No new dependencies; uses bundled NumPy.
The existing atlas UVs and alpha are preserved. Recolors the sweater vest and
adds an original readable HANA badge, rather than altering the player texture.
"""
from pathlib import Path
import json
import math
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent
BASE = ROOT / 'SakuradaFumiriya'
OUT = ROOT / 'AoiCafe'
OUT.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(BASE / 'SakuradaFumiriya.blend'))
source = bpy.data.images.load(str(BASE / 'Textures/M00_001_Tops_01.png'), check_existing=False)
w, h = source.size
raw = np.empty(w * h * 4, dtype=np.float32)
source.pixels.foreach_get(raw)
rgba = raw.reshape((h, w, 4))
original_alpha = rgba[:, :, 3].copy()
# Work in top-origin atlas coordinates. The lower continuous island is the
# sweater vest; collar and sleeves remain in the upper region.
atlas = rgba[::-1]
rgb = atlas[:, :, :3]
lum = rgb[:, :, 0] * .2126 + rgb[:, :, 1] * .7152 + rgb[:, :, 2] * .0722
ys = np.arange(h)[:, None]
xs = np.arange(w)[None, :]
# The shirt's V-shaped centre sits between the two vest shoulder UV edges.
# Keep this inset white instead of accidentally filling the neckline green.
inset = np.maximum(0, ys-748) * .65
collar = (ys < 986) & (xs > 870+inset) & (xs < 1178-inset)
vest = (ys >= 748) & ~collar & (atlas[:, :, 3] > .001)
shade = np.clip(lum / .21, .16, 1.23)
target = np.array([.40, .56, .36], dtype=np.float32)
rgb[vest] = (shade[:, :, None] * target)[vest]
shirt = ~vest
rgb[shirt] *= np.array([1., .97, .88], dtype=np.float32)


def box(x, y, width, height, color):
    atlas[y:y+height, x:x+width, :3] = color


def ellipse(cx, cy, rx, ry, color):
    left, top = int(cx-rx), int(cy-ry)
    right, bottom = int(cx+rx)+1, int(cy+ry)+1
    xx, yy = np.meshgrid(np.arange(left, right), np.arange(top, bottom))
    mask = ((xx-cx)/rx)**2 + ((yy-cy)/ry)**2 <= 1
    atlas[top:bottom, left:right, :3][mask] = color


# Sewn cream badge on the left chest of the front torso UV island.
box(1172, 1088, 180, 76, (.18, .28, .16))
box(1175, 1091, 174, 70, (.91, .86, .71))
box(1179, 1095, 166, 62, (.97, .92, .80))
for angle in range(5):
    theta = angle * math.tau / 5 - math.pi/2
    ellipse(1199 + 9*math.cos(theta), 1126 + 9*math.sin(theta), 7, 7, (.82, .42, .50))
ellipse(1199, 1126, 4, 4, (.94, .74, .35))
glyphs = {
    'H': ['10001','10001','10001','11111','10001','10001','10001'],
    'A': ['01110','10001','10001','11111','10001','10001','10001'],
    'N': ['10001','11001','11001','10101','10011','10011','10001'],
}
for i, letter in enumerate('HANA'):
    for row, bits in enumerate(glyphs[letter]):
        for col, bit in enumerate(bits):
            if bit == '1':
                box(1220+i*28+col*4, 1113+row*4, 4, 4, (.13, .24, .15))

assert np.array_equal(rgba[:, :, 3], original_alpha), 'Alpha changed'
image = bpy.data.images.new('T_Aoi_HanaUniform', width=w, height=h, alpha=True)
image.pixels.foreach_set(rgba.ravel())
image.filepath_raw = str(OUT / 'T_Aoi_HanaUniform.png')
image.file_format = 'PNG'
image.save()
for mat in bpy.data.materials:
    if 'Tops' in mat.name and mat.use_nodes:
        mat.name = 'M_Aoi_HanaUniform'
        for node in mat.node_tree.nodes:
            if node.type == 'TEX_IMAGE' and node.image and 'Tops' in node.image.name:
                node.image = image
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs['Roughness'].default_value = .9
                node.inputs['Specular IOR Level'].default_value = .12
scene = bpy.context.scene
scene.render.resolution_x = 1000
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.cycles.samples = 20
scene.render.filepath = str(OUT / 'preview_uniform.png')
scene.camera = bpy.data.objects['PreviewFront']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'AoiCafeUniform.blend'))
bpy.ops.render.render(write_still=True)
(OUT / 'uniform_report.json').write_text(json.dumps({
    'source': 'CC0 pixiv VRoid beta Sakurada Fumiriya; see ../SakuradaFumiriya/PROVENANCE.md',
    'adaptation': 'Original HANA sage vest, warm cream sleeves and sewn flower/HANA badge',
    'texture_size': [w, h], 'alpha_identical': True,
    'mesh_and_rig_modified': False, 'player_texture_modified': False,
    'preview': 'Blender material preview; Unreal gameplay validation is separate',
}, indent=2), encoding='utf8')
print('AOI_UNIFORM_READY', OUT)
