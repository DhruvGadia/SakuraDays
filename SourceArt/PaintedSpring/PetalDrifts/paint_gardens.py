"""Bake three single-section meshes for the edges of Sakura Street (Blender, metres)."""
import math
import random
from pathlib import Path
import bpy
from mathutils import Vector

OUT = Path(__file__).resolve().parent
rng = random.Random(40925)
TAU = math.tau


class BrushMesh:
    def __init__(self):
        self.xyz, self.faces, self.paint, self.soft = [], [], [], []

    def vertex(self, xyz, color):
        self.xyz.append(xyz)
        self.paint.append(color)
        return len(self.xyz)-1

    def face(self, indices, smooth=False):
        self.faces.append(indices)
        self.soft.append(smooth)

    def leaf(self, p, angle, length, width, rise, color):
        d = Vector((math.cos(angle), math.sin(angle), 0))
        side = Vector((-d.y,d.x,0))
        p = Vector(p)
        mid = p+d*length*.52+Vector((0,0,rise*.72))
        points = [p, mid-side*width, p+d*length+Vector((0,0,rise)), mid+side*width,
                  mid+Vector((0,0,width*.22))]
        vs = [self.vertex(q,color) for q in points]
        for i in range(4):
            self.face([vs[i],vs[(i+1)%4],vs[4]])

    def rings(self, rings, smooth=True):
        for lower,upper in zip(rings,rings[1:]):
            for j in range(len(lower)):
                k=(j+1)%len(lower)
                self.face((lower[j],lower[k],upper[k],upper[j]),smooth)

    def bush(self, centre, size, palette):
        rows=[]
        phase=rng.random()*TAU
        for i in range(7):
            t=-math.pi*.49+i*math.pi*.98/6
            height=math.sin(t)
            row=[]
            for j in range(12):
                a=j*TAU/12+phase
                r=math.cos(t)*(1+.12*math.sin(3*a+.9*i)+.06*math.cos(5*a-i))
                pt=(centre[0]+size[0]*r*math.cos(a),centre[1]+size[1]*r*math.sin(a),
                    centre[2]+size[2]*height)
                pigment=height+.33*math.cos(a+.5)+.12*math.sin(a*2+phase)
                row.append(self.vertex(pt,palette[0 if pigment<-.23 else 1 if pigment<.52 else 2]))
            rows.append(row)
        self.rings(rows)
        self.face(rows[-1])

    def export(self,name):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.xyz,[],self.faces)
        mesh.update()
        attr=mesh.color_attributes.new(name="Pigment",type="BYTE_COLOR",domain="CORNER")
        colors={h:tuple(int(h[i:i+2],16)/255. for i in (0,2,4))+(1.,) for h in set(self.paint)}
        for poly,smooth in zip(mesh.polygons,self.soft):
            poly.use_smooth=smooth
            for k in poly.loop_indices:
                attr.data[k].color_srgb=colors[self.paint[mesh.loops[k].vertex_index]]
        obj=bpy.data.objects.new(name,mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active=obj
        obj.select_set(True)
        bpy.ops.export_scene.fbx(filepath=str(OUT/(name+".fbx")),use_selection=True,
                object_types={'MESH'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,
                apply_scale_options='FBX_SCALE_UNITS',colors_type='SRGB',mesh_smooth_type='FACE',
                use_triangles=True,bake_anim=False)


def petals():
    mesh=BrushMesh()
    # Swept strands leave areas of exposed paving. Shallow bends catch the light.
    for _ in range(330):
        x=rng.uniform(-1.8,1.8)
        y=.20*math.sin(2.4*x)+rng.gauss(0,.065 if rng.random()<.70 else .20)
        if abs(y)>.53:
            continue
        hue=rng.choice(['F1C9D4','D99CAB','F9DDD9','C58B9C','E0A9B9','F4CCC7'])
        mesh.leaf((x,y,rng.uniform(0,.006)),rng.gauss(.35,.91),rng.uniform(.018,.048),
                  rng.uniform(.008,.017),rng.uniform(.001,.01),hue)
    mesh.export("SM_SweptPetals")


def hedge():
    mesh=BrushMesh()
    palette=['365A52','557A59','849852']
    mesh.bush((0,0,-.03),(.45,.43,.39),palette)
    for i in range(15):
        a=i*TAU/15
        r=rng.uniform(.21,.37)
        z=rng.uniform(-.14,.16)
        s=rng.uniform(.15,.25)
        mesh.bush((r*math.cos(a),r*math.sin(a),z),(s,s*.91,s*.84),palette)
    for _ in range(120):
        a=rng.uniform(0,TAU)
        z=rng.uniform(-.36,.37)
        r=.46*math.sqrt(max(0,1-(z/.42)**2))
        mesh.leaf((r*math.cos(a),r*math.sin(a),z),a+rng.uniform(-.75,.75),
                  rng.uniform(.055,.11),.022,rng.uniform(.008,.036),
                  rng.choice(['819853','6D9254','9BA960','5B8558']))
    mesh.export("SM_TeaGardenHedge")


def primroses():
    mesh=BrushMesh()
    rings=[]
    for r,z,c in [(.18,0,'955F4C'),(.195,.035,'AF7154'),(.24,.29,'CF936A'),
                  (.257,.30,'A96950'),(.257,.34,'D49872'),(.232,.343,'E2AC80'),(.224,.313,'7F5543')]:
        rings.append([mesh.vertex((r*math.cos(j*TAU/24),r*math.sin(j*TAU/24),z),c) for j in range(24)])
    mesh.rings(rings)
    mesh.face(rings[-1])
    for i in range(12):
        a=i*TAU/12
        p=(.12*math.cos(a),.12*math.sin(a),.35+rng.uniform(0,.025))
        mesh.bush(p,(.14,.14,.11),['3B6756','5C875C','88A661'])
    for _ in range(63):
        a=rng.random()*TAU
        r=.23*math.sqrt(rng.random())
        pos=Vector((r*math.cos(a),r*math.sin(a),.385+.14*(1-r/.32)+rng.uniform(0,.05)))
        tone=rng.choice(['F5C57D','FFF1BD','E7A679','F4D29C','E8AEA0'])
        for j in range(5):
            mesh.leaf(pos,a+j*TAU/5,.031,.014,rng.uniform(.002,.013),tone)
        mesh.leaf(pos+Vector((-.007,0,.003)),0,.014,.007,.003,'D19A46')
    mesh.export("SM_HanaPrimroses")


if __name__=="__main__":
    petals()
    hedge()
    primroses()
