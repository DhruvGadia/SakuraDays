"""Blender background asset for the walkable town. Run with blender -b -P this_file."""

import math
import random
from pathlib import Path

import bpy


OUT = Path(__file__).resolve().parent / 'SM_SakuraTownHorizon.fbx'
rng = random.Random(612)
vertices, faces, colors = [], [], []


def rgb(hex_color):
    def linear(v):
        return v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4
    return tuple(linear(int(hex_color[i:i+2], 16) / 255) for i in (0, 2, 4)) + (1.,)


def polygon(points, color):
    index = len(vertices)
    vertices.extend(points)
    faces.append(tuple(range(index, index + len(points))))
    colors.append(color)


def elevation(angle, row):
    # Broad landmarks and smaller linked shoulders. Each band wraps around the whole street.
    s = lambda n, phase: math.sin(angle * n + phase)
    return [-1., 1.4 + 1.1*s(3,1), 6.8+2.7*s(5,.2)+1.4*s(11,.5),
            16+6*s(3,.9)+3*s(8,1.2)+1.7*s(15,.8), 3.,
            35+10*s(4,-.2)+5*s(7,.1)+3*s(12,.9), 7.,
            65+14*s(3,2)+9*s(8,.5)+4*s(19,1.6), 4.][row]


radii = (58, 68, 82, 108, 130, 167, 191, 244, 274)
land = [('788F72','78916D'), ('78946C','81996E'), ('73936E','779473'),
        ('759175','799279'), ('74948B','76988D'), ('799C94','809D9A'),
        ('8CA4AC','89A5B0'), ('94ACB5','91AAB4')]
sections = 96


def sample(angle, radius, z):
    return (math.cos(angle)*radius, math.sin(angle)*radius, z)


for row in range(len(radii)-1):
    for i in range(sections):
        a, b = math.tau*i/sections, math.tau*(i+1)/sections
        pts = [sample(t, radii[j], elevation(t,j))
               for t,j in [(a,row),(a,row+1),(b,row+1),(b,row)]]
        polygon((pts[0],pts[1],pts[2]), land[row][(i//3+row)%2])
        polygon((pts[0],pts[2],pts[3]), land[row][(i//3+row)%2])


def ground(angle, radius):
    for i in range(len(radii)-1):
        if radii[i] <= radius <= radii[i+1]:
            t = (radius-radii[i]) / (radii[i+1]-radii[i])
            return elevation(angle,i)*(1-t) + elevation(angle,i+1)*t
    raise ValueError(radius)


def cottage(angle, radius, yaw):
    cx,cy,base = sample(angle,radius,ground(angle,radius)-.6)
    w,d = rng.uniform(3,4.4),rng.uniform(2.5,4)
    height = rng.choice([3.1, 5.6, 6.2])
    roof_height = rng.uniform(1,2)
    wall = rng.choice(['CCC5B6','B4BDAD','D7C7AB','C7C4B6','B5C1BA'])
    roof = rng.choice(['546675','637780','757887','736E6A','5F7A7C'])
    def p(x,y,z):
        c,s = math.cos(yaw), math.sin(yaw)
        return (cx+x*c-y*s,cy+x*s+y*c,base+z)
    def side(pts, shade):
        polygon([p(*xyz) for xyz in pts],shade)
    for y in (-d,d):
        side([(-w,y,0),(w,y,0),(w,y,height),(-w,y,height)],wall)
        for x in (-w*.47,w*.47):
            face_y = y*1.004
            side([(x-.63,face_y,height-1.65),(x+.63,face_y,height-1.65),
                  (x+.63,face_y,height-.52),(x-.63,face_y,height-.52)],'687982')
    for x in (-w,w):
        side([(x,-d,0),(x,d,0),(x,d,height),(x,0,height+roof_height),(x,-d,height)],wall)
    for y in (-d-.29,d+.29):
        side([(-w-.28,y,height-.05),(w+.28,y,height-.05),
              (w+.28,0,height+roof_height),(-w-.28,0,height+roof_height)],roof)


for count,radius in ((56,74),(69,90)):
    for i in range(count):
        angle = (i+rng.uniform(-.16,.16))*math.tau/count
        if math.sin(angle*5+radius) < -.62:
            continue
        cottage(angle, radius+rng.uniform(-2,2), angle+math.pi/2+rng.uniform(-.12,.12))


def woodland(angle, radius):
    x,y,z = sample(angle,radius,ground(angle,radius)-.65)
    h = rng.uniform(3.1,6.8)
    w = h*rng.uniform(.42,.78)
    rot = rng.random()*math.tau
    rings = []
    for size,height in ((.42,.09),(.99,.41),(.72,.76),(.18,1.0)):
        rings.append([(x+math.cos(j*math.tau/7+rot)*w*size,
                       y+math.sin(j*math.tau/7+rot)*w*size,z+h*height) for j in range(7)])
    base,light = rng.choice([('648667','819B6E'),('688C72','85A17A'),
                            ('68856F','78947B'),('9B899A','BE9DAC')])
    for k in range(3):
        for j in range(7):
            n=(j+1)%7
            polygon([rings[k][j],rings[k][n],rings[k+1][n],rings[k+1][j]],
                    light if k==2 else base)
    polygon(rings[-1],light)


for i in range(530):
    a = rng.random()*math.tau
    r = rng.choice([69,82,103,108])+rng.uniform(-2.6,2.6)
    if abs(r-74)>3 and abs(r-90)>3:
        woodland(a,r)

# Closed foliage and inside-facing gables are viewed from both sides. Set the UE material two-sided.
bpy.ops.wm.read_factory_settings(use_empty=True)
mesh = bpy.data.meshes.new('TownHorizon')
mesh.from_pydata(vertices,[],faces)
mesh.update()
attribute = mesh.color_attributes.new(name='TownColor',type='BYTE_COLOR',domain='CORNER')
palette = {shade:rgb(shade) for shade in set(colors)}
for face,shade in zip(mesh.polygons,colors):
    for corner in face.loop_indices:
        attribute.data[corner].color = palette[shade]
obj = bpy.data.objects.new('SM_SakuraTownHorizon',mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.export_scene.fbx(filepath=str(OUT),use_selection=True,object_types={'MESH'},
    global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
    axis_forward='-Y',axis_up='Z',use_triangles=True,mesh_smooth_type='FACE',colors_type='SRGB',
    bake_anim=False)
