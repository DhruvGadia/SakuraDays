"""Extend the original near end of L_SakuraStreet into a quiet residential lane."""

import math
from pathlib import Path
import sys

import unreal


ROOT = Path(__file__).resolve().parents[3]
MAP = '/Game/SakuraDays/Maps/L_SakuraStreet'
DESTINATION = '/Game/SakuraDays/Environment/ResidentialLane'
TAG = 'SakuraDaysResidentialLane'
WALK_ROUTE = [(0,-320), (-430,-320), (-600,150), (-1050,150),
              (-2000,150), (-2920,150), (-3680,105)]


class Lane:
    def __init__(self):
        self.actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.existing = {a.get_actor_label(): a for a in self.actors.get_all_level_actors()}

    def mesh(self, name, mesh, materials, position, scale=(1,1,1), yaw=0,
             collision=False, folder='Lane', shadows=True):
        label = 'Residential_' + name
        actor = self.existing.get(label)
        if actor and not actor.actor_has_tag(TAG):
            raise RuntimeError('Actor name already in use: ' + label)
        if not actor:
            actor = self.actors.spawn_actor_from_class(unreal.StaticMeshActor,unreal.Vector())
            actor.set_actor_label(label)
            actor.set_editor_property('tags',[TAG])
            self.existing[label] = actor
        actor.set_folder_path('SakuraDays/ResidentialNeighborhood/' + folder)
        component = actor.static_mesh_component
        component.set_static_mesh(mesh)
        component.set_collision_profile_name('BlockAll' if collision else 'NoCollision')
        component.set_cast_shadow(shadows)
        for index, material in enumerate(materials):
            component.set_material(index, material)
        actor.set_actor_location(unreal.Vector(*position),False,False)
        actor.set_actor_rotation(unreal.Rotator(yaw=yaw),False)
        actor.set_actor_scale3d(unreal.Vector(*scale))
        return actor

    def reuse(self, name, source, position, scale=(1,1,1), yaw=0, **options):
        comp = self.existing[source].static_mesh_component
        return self.mesh(name,comp.static_mesh,comp.get_materials(),position,scale,yaw,**options)

    def box(self, name, source, position, dimensions, **options):
        return self.reuse(name,source,position,tuple(length/100 for length in dimensions),**options)


def lane_shell(lane):
    # Split the original hidden 34 m wall so its ends still enclose the adjoining lots.
    boundary = lane.existing['Prototype_NearBoundary']
    loc = boundary.get_actor_location()
    scale = boundary.get_actor_scale3d()
    original = abs(loc.y-150) < .1 and abs(scale.y-34) < .01
    opened = abs(loc.y+855) < .1 and abs(scale.y-13.9) < .01
    if abs(loc.x+950) > .1 or not (original or opened):
        raise RuntimeError('Near boundary has a different layout. Review the opening before running.')
    boundary.modify()
    boundary.set_actor_location(unreal.Vector(-950,-855,140),False,False)
    boundary.set_actor_scale3d(unreal.Vector(1,13.9,3))
    other = lane.box('NorthEntranceBoundary','Prototype_NearBoundary',(-950,1160,140),
                     (100,1380,300),collision=True)
    other.static_mesh_component.set_visibility(False,True)
    other.static_mesh_component.set_cast_shadow(False)

    # Ramp rises gently from the existing carriageway to the height of the residential plots.
    x0,x1 = -880.,-980.
    ramp = lane.box('EntryRamp','Prototype_Road',((x0+x1)/2,150,2.6),
                    (math.hypot(x1-x0,17),600,12),collision=True)
    ramp.set_actor_rotation(unreal.Rotator(pitch=-math.degrees(math.atan2(17,x0-x1))),False)
    lane.box('SharedSurface','Prototype_Road',(-2015,150,8),(2070,440,20),collision=True)
    lane.box('GardenApron','Prototype_LeftSidewalk',(-3530,150,8),(960,576,20),collision=True)
    # A solid underlay also supports each doorstep and all grass between the verge and the lots.
    lane.box('LotTerrain','JP_TownGroundNear',(-2540,150,3),(3090,2400,26),collision=True)
    for side,y in [('South',-110),('North',410)]:
        lane.box(side+'Verge','Prototype_LeftSidewalk',(-2130,y,11),(1840,80,15),collision=True)
        lane.box(side+'Drain','JP_DrainChannelL',(-2130,y,19),(1840,13,1.1),shadows=False)
        for i,x in enumerate((-1440,-1950,-2460,-2850)):
            lane.box(side+'Grate'+str(i),'JP_DrainGrateL00',(x,y,19.7),(49,17,1),shadows=False)

    # Solid foundations continue beneath the gardens. Hidden perimeter physics sit behind
    # the boundary walls so jumping a low wall cannot lead to the non-walkable diorama.
    for name,pos,size in [
        ('South',(-2530,-1030,175),(3070,24,350)),
        ('North',(-2530,1330,175),(3070,24,350)),
        ('West',(-4022,150,175),(24,2380,350))]:
        a = lane.box(name+'LotLimit','SD_GardenWall00',pos,size,collision=True)
        a.static_mesh_component.set_visibility(False,True)
        a.static_mesh_component.set_cast_shadow(False)


def gardens(lane):
    # Keep the two original near-background homes; their façades now stand on the new lane.
    houses = [('SouthHip','SD_House04',-2760,-805,90,.90),
              ('NorthGable','SD_House03',-2840,1000,-90,.92),
              ('WestHouse','SD_House05',-4540,270,0,.98),
              ('GardenHome','SD_House01',-3950,-832,85,.83)]
    for name,source,x,y,yaw,size in houses:
        lane.reuse(name,source,(x,y,16),(size,)*3,yaw,collision=True,folder='Homes')

    for i,(x,y,length) in enumerate([(-1330,-282,575),(-2075,-282,430),(-2590,-305,370),
                                      (-3100,-305,440),(-1280,625,475),(-2010,625,510),
                                      (-2580,640,380),(-3200,640,510),(-3690,640,430)]):
        height = 85 if i%3 else 109
        lane.box('GardenWall%02d'%i,'SD_GardenWall00',(x,y,16+height/2),
                 (length,21,height),collision=True,folder='Gardens')
        lane.box('Copestone%02d'%i,'SD_GardenCap00',(x,y,19+height),
                 (length+5,29,6),collision=True,folder='Gardens')
        for j in range(2):
            lane.reuse('Hedge%02d_%d'%(i,j),'SD_EndHedge0',
                       (x+(j-.5)*length*.47,y+(-54 if y<0 else 54),height+14),
                       (length*.0055,1.08,.82+j*.17),yaw=(i%3)*6,folder='Gardens')
    for i,(x,y,width) in enumerate([(-1730,-443,178),(-2825,-424,130),
                                     (-1620,644,180),(-2840,649,133)]):
        lane.box('GenkanPath%d'%i,'Prototype_RightSidewalk',(x,y,17.5),(width,580,4),
                 collision=True,folder='Gardens')
    for index,(x,y,angle) in enumerate([(-1635,-290,90),(-2750,-312,90),(-1706,625,-90),(-2764,640,-90)]):
        lane.reuse('Postbox%d'%index,'JP_Mailbox0',(x,y,18),yaw=angle,folder='Gardens')

    for name,source,p,s,yaw in [
        ('EntranceBlossom','SD_Sakura_NearLeft',(-1240,705,16),.74,-24),
        ('CourtyardBlossom','SD_Sakura_GardenWeeping',(-3590,-285,16),.83,134),
        ('BackCherry','SD_Sakura_LeftMiddle',(-4570,1060,15),.95,164),
        ('Bench','SD_Bench00',(-3770,-110,18),1,93),
        ('CityBicycle','JP_BicycleHouse',(-2260,580,16),1,-9),
        ('BenchPlanter','SD_Planter00',(-3895,-90,18),.85,92),
        ('EntryPot','SD_PotBench00',(-1685,-330,16),.86,13),
        ('DoorPlanter','SD_Planter01',(-2905,700,20),.93,174),
        ('LaneLight','SD_Lamp01',(-2140,482,16),.95,90)]:
        lane.reuse(name,source,p,(s,)*3,yaw,
                   collision=name in ('Bench','CityBicycle','BenchPlanter','LaneLight','EntranceBlossom','CourtyardBlossom'),
                   folder='Gardens')
    # The shared lane closes on a garden seat, a tiled forecourt and a private garden gate.
    for i,(y,w) in enumerate([(-569,930),(302,748),(1008,649)]):
        lane.box('GardenEnd%d'%i,'SD_GardenWall00',(-3996,y,78),(30,w,124),
                 collision=True,folder='Gardens')
        lane.box('GardenEndCap%d'%i,'SD_GardenCap00',(-3996,y,142),(39,w+4,7),folder='Gardens')
    for i,y in enumerate(range(-99,-72,6)):
        lane.box('GateSlat%d'%i,'JP_ToriiTablet',(-3996,y,81),(14,5,127),
                 collision=True,folder='Gardens')


def horizon(lane):
    # One batched, vertex-coloured mesh holds the complete ring of stepped terrain, ridges,
    # gabled rooflines and woodland. Mid-distance houses reuse the authored town palette.
    tools_dir = str(ROOT / 'Tools/Unreal')
    if tools_dir not in sys.path:
        sys.path.insert(0,tools_dir)
    from town_common import import_fbx
    path = ROOT / 'SourceArt/Environment/TownHorizon/SM_SakuraTownHorizon.fbx'
    mesh = import_fbx(path,DESTINATION,'SM_SakuraTownHorizon')
    eal = unreal.EditorAssetLibrary
    mat_name = 'M_TownHorizon'
    if eal.does_asset_exist(DESTINATION+'/'+mat_name):
        mat = eal.load_asset(DESTINATION+'/'+mat_name)
    else:
        mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(mat_name,DESTINATION,unreal.Material,unreal.MaterialFactoryNew())
    lib = unreal.MaterialEditingLibrary
    if not lib.get_material_property_input_node(mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR):
        # The palette supplies atmospheric depth across each distant band. Per-face
        # sunlight on the large terrain triangles would turn whole slopes white.
        mat.modify()
        mat.set_editor_property('two_sided',True)
        color = lib.get_material_property_input_node(mat,unreal.MaterialProperty.MP_BASE_COLOR)
        if not color:
            color = lib.create_material_expression(mat,unreal.MaterialExpressionVertexColor,-450,0)
        mat.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
        tint = lib.create_material_expression(mat,unreal.MaterialExpressionMultiply,-230,0)
        assert lib.connect_material_expressions(color,'',tint,'A')
        assert lib.connect_material_property(tint,'',unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    tint = lib.get_material_property_input_node(mat,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    source = lib.get_inputs_for_material_expression(mat,tint)[0]
    if not isinstance(source,unreal.MaterialExpressionPower):
        mat.modify()
        # Recover the darker midtones in the FBX colour palette at the street's fixed exposure.
        curve = lib.create_material_expression(mat,unreal.MaterialExpressionPower,-350,-100)
        curve.set_editor_property('const_exponent',2.15)
        assert lib.connect_material_expressions(source,'',curve,'Base')
        assert lib.connect_material_expressions(curve,'',tint,'A')
        tint.set_editor_property('const_b',0.375)
        lib.recompile_material(mat)
    if not eal.save_loaded_asset(mesh) or not eal.save_loaded_asset(mat):
        raise RuntimeError('Failed to save the horizon mesh or material')
    extent = mesh.get_bounds().box_extent
    if not 26000 < extent.x < 28500 or not 26000 < extent.y < 28500:
        raise RuntimeError('Unexpected town horizon import size: ' + str(extent))
    lane.mesh('TownHorizon',mesh,[mat],(780,150,0),folder='Background',shadows=False)
    for i,(x,y,angle,size,source) in enumerate([
            (-4100,2870,-85,.91,'SD_House02'),(-2300,2680,-85,.78,'SD_House04'),
            (-1240,3850,-95,.89,'SD_House01'),(1230,3840,-90,.91,'SD_House02'),
            (3070,3750,-100,.84,'SD_House04'),(5160,3550,-88,.88,'SD_House03'),
            (-3850,-2570,87,.88,'SD_House03'),(-2580,-3030,92,.91,'SD_House01'),
            (-980,-3040,82,.89,'SD_House05'),(1610,-3770,95,.9,'SD_House02'),
            (3460,-3510,83,.94,'SD_House01'),(5670,-3160,101,.86,'SD_House04'),
            (-5720,-1400,6,.84,'SD_House05'),(-5780,1540,-4,.83,'SD_House03')]):
        z = 15 if -5000 <= x <= 5000 else -15
        lane.reuse('Backstreet%02d'%i,source,(x,y,z),(size,)*3,angle,folder='Background',shadows=False)

    # Through the gaps beside the playable homes, show another lane and enclosed yards.
    for side,y in [('East',2550),('West',-2350)]:
        outward = 1 if y > 0 else -1
        lane.box(side+'BackLane','Prototype_Road',(600,y,16),(10200,360,5),
                 folder='Background',shadows=False)
        for i,x in enumerate((-3300,-1950,-450,1320,2980,4630)):
            edge = y+outward*210
            lane.box(side+'BackFence'+str(i),'SD_GardenWall00',(x,edge,52),
                     (872,22,76),folder='Background',shadows=False)
            lane.reuse(side+'BackHedge'+str(i),'SD_EndHedge0',(x-125,edge+80*outward,88),
                       (4.8,1.5,1.05),folder='Background',shadows=False)


def build():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if unreal.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Save current editor changes before authoring the lane.')
    if not levels.load_level(MAP):
        raise RuntimeError('Could not load ' + MAP)
    lane = Lane()
    lane_shell(lane)
    gardens(lane)
    horizon(lane)
    if not levels.save_current_level() or not levels.load_level(MAP):
        raise RuntimeError('Failed to save and reopen Sakura Street')
    result = Lane()
    for label in ('Residential_SharedSurface','Residential_GardenApron','Residential_NorthEntranceBoundary'):
        if str(result.existing[label].static_mesh_component.get_collision_profile_name()) != 'BlockAll':
            raise RuntimeError(label + ' lost collision after reload')
    labels = [label for label in result.existing if label.startswith('Residential_')]
    if 'Residential_TownHorizon' not in labels:
        raise RuntimeError('Horizon missing after reload')
    unreal.log('RESIDENTIAL_SAVED: %d owned actors on %s' % (len(labels),MAP))


if __name__ == '__main__':
    build()
