"""Build vertex-painted Japanese iris borders and a carved stone water basin in metres."""
import math
from pathlib import Path
import random

import bpy
from mathutils import Vector


OUT = Path(__file__).resolve().parent
RNG = random.Random(7193)


class PaintedMesh:
    def __init__(self):
        self.points = []
        self.faces = []
        self.colors = []

    def face(self, points, color):
        first = len(self.points)
        self.points.extend(tuple(p) for p in points)
        self.faces.append(tuple(range(first, len(self.points))))
        self.colors.append(color)

    def export(self, name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.points, [], self.faces)
        mesh.update()
        attr = mesh.color_attributes.new(name='Paint', type='BYTE_COLOR', domain='CORNER')
        for poly, color in zip(mesh.polygons, self.colors):
            rgb = tuple(int(color[i:i+2], 16)/255 for i in (0, 2, 4))
            for corner in poly.loop_indices:
                attr.data[corner].color_srgb = (*rgb, 1)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.export_scene.fbx(filepath=str(OUT / (name+'.fbx')), use_selection=True,
                                object_types={'MESH'}, axis_forward='-Y', axis_up='Z',
                                apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
                                colors_type='SRGB', mesh_smooth_type='FACE',
                                use_triangles=True, bake_anim=False)


def tube(mesh, a, b, r1, r2, sides, colors):
    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()
    side = axis.cross(Vector((.83, .5, .11))).normalized()
    up = axis.cross(side)
    loops = []
    for center, radius in ((a, r1), (b, r2)):
        loops.append([center+radius*(side*math.cos(i*math.tau/sides)+up*math.sin(i*math.tau/sides))
                      for i in range(sides)])
    for i in range(sides):
        j = (i+1) % sides
        mesh.face([loops[0][i], loops[0][j], loops[1][j], loops[1][i]], colors[i%len(colors)])
    mesh.face(loops[1], colors[-1])


def iris_border():
    mesh = PaintedMesh()
    # Each curled lance has a raised spine and two different painted faces.
    for i in range(17):
        root = Vector((RNG.uniform(-.78, .78), RNG.uniform(-.36, .36), 0))
        for _ in range(RNG.randint(6, 10)):
            angle = RNG.random()*math.tau
            run = Vector((math.cos(angle), math.sin(angle), 0))
            side = Vector((-run.y, run.x, 0))
            h, reach = RNG.uniform(.18, .49), RNG.uniform(.15, .32)
            width = RNG.uniform(.017, .037)
            mid = root + run*reach*.29 + Vector((0, 0, h*.71))
            tip = root + run*reach + Vector((0, 0, h))
            spine = mid + run*width*.29
            base = RNG.choice(['496C54', '557B57', '507557'])
            sun = RNG.choice(['8AAC68', '799E65', '94AD72'])
            mesh.face([root, mid-side*width, tip, spine], base)
            mesh.face([root, spine, tip, mid+side*width], sun)
        if i % 2:
            continue
        peak = root + Vector((.035, -.026, RNG.uniform(.44, .63)))
        tube(mesh, root, peak, .009, .006, 5, ['5C7955', '76905E'])
        offset = RNG.random()*math.tau
        for j in range(3):
            a = offset+j*math.tau/3
            out = Vector((math.cos(a), math.sin(a), 0))
            transverse = Vector((-out.y, out.x, 0))
            mid = peak+out*.051+Vector((0, 0, .011))
            tip = peak+out*.084-Vector((0, 0, .024))
            mesh.face([peak, mid-transverse*.026, tip, mid+transverse*.026], 'A397C4')
            mesh.face([peak+Vector((0, 0, .003)), mid-transverse*.006+Vector((0, 0, .003)),
                       mid+out*.009+Vector((0, 0, .004)), mid+transverse*.006+Vector((0, 0, .003))], 'E5C88C')
            tip = peak-out*.029+Vector((0, 0, .052))
            mesh.face([peak, peak-out*.026+transverse*.018+Vector((0, 0, .026)), tip,
                       peak-out*.026-transverse*.018+Vector((0, 0, .026))], 'C0B3D4')
    mesh.export('SM_IrisBorder')


def basin():
    mesh = PaintedMesh()
    sides = 30
    rough = [RNG.uniform(.95, 1.03) for _ in range(sides)]
    rings = []
    for radius, z in ((.39, .00), (.50, .08), (.53, .31), (.50, .42),
                      (.39, .43), (.365, .37), (.31, .15)):
        rings.append([(math.cos(i*math.tau/sides)*radius*rough[i],
                       math.sin(i*math.tau/sides)*radius*rough[i], z+(.009*math.sin(i*2) if z else 0))
                      for i in range(sides)])
    palette = [('535C55', '5F6C5D'), ('77847B', '738079', '849183'),
               ('919789', '93998C'), ('ABB0A1', '9CA591'), ('78857D',), ('62766E',)]
    for k, hues in enumerate(palette):
        for i in range(sides):
            j = (i+1) % sides
            mesh.face([rings[k][i], rings[k][j], rings[k+1][j], rings[k+1][i]], RNG.choice(hues))
    mesh.face(rings[-1], '536B63')
    # Bamboo riser and spout terminate over the centre of the water.
    tube(mesh, (0, .55, 0), (0, .55, .75), .043, .041, 12, ['737F56','A4A474','959567'])
    tube(mesh, (0, .58, .68), (0, 0, .63), .033, .032, 12, ['A6A97B','BEB48B','92936C'])
    for h in (.19, .42, .65):
        tube(mesh, (0, .55, h), (0, .55, h+.011), .046, .046, 12, ['737A54','858A64'])
    mesh.export('SM_GardenTsukubai')


iris_border()
basin()
