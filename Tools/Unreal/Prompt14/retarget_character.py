"""Build isolated IK rigs and retarget existing unarmed animation assets.

Run after import_character.py. Does not modify templates, maps or player defaults.
The produced animation still requires visual/gameplay validation in the editor.
"""
import json
import traceback
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()); OUT=ROOT/'Saved/Prompt14'; OUT.mkdir(parents=True,exist_ok=True)
DEST='/Game/SakuraDays/Characters/FumiriyaCM'
AT=unreal.AssetToolsHelpers.get_asset_tools(); EAL=unreal.EditorAssetLibrary
REPORT={'status':'running','assets':[]}

SOURCE_CHAINS=[('Spine','spine_01','spine_05'),('Neck','neck_01','neck_02'),('Head','head','head')]
TARGET_CHAINS=[('Spine','J_Bip_C_Spine','J_Bip_C_UpperChest'),('Neck','J_Bip_C_Neck','J_Bip_C_Neck'),('Head','J_Bip_C_Head','J_Bip_C_Head')]
for side,word in [('l','Left'),('r','Right')]:
    s=side.upper()
    SOURCE_CHAINS += [(word+'Clavicle','clavicle_'+side,'clavicle_'+side),(word+'Arm','upperarm_'+side,'hand_'+side),(word+'Leg','thigh_'+side,'ball_'+side)]
    TARGET_CHAINS += [(word+'Clavicle',f'J_Bip_{s}_Shoulder',f'J_Bip_{s}_Shoulder'),(word+'Arm',f'J_Bip_{s}_UpperArm',f'J_Bip_{s}_Hand'),(word+'Leg',f'J_Bip_{s}_UpperLeg',f'J_Bip_{s}_ToeBase')]
    for finger,dstfinger in [('thumb','Thumb'),('index','Index'),('middle','Middle'),('ring','Ring'),('pinky','Little')]:
        SOURCE_CHAINS.append((word+dstfinger,f'{finger}_01_{side}',f'{finger}_03_{side}'))
        TARGET_CHAINS.append((word+dstfinger,f'J_Bip_{s}_{dstfinger}1',f'J_Bip_{s}_{dstfinger}3'))

def rig(name,mesh,pelvis,chains):
    path=DEST+'/Rig/'+name
    asset=unreal.load_asset(path) if EAL.does_asset_exist(path) else AT.create_asset(name,DEST+'/Rig',unreal.IKRigDefinition,unreal.IKRigDefinitionFactory())
    ctrl=unreal.IKRigController.get_controller(asset)
    if not ctrl.set_skeletal_mesh(mesh):raise RuntimeError('Unable to assign mesh '+mesh.get_path_name())
    if not ctrl.set_retarget_root(pelvis):raise RuntimeError('Missing pelvis '+pelvis)
    existing={str(c.chain_name) for c in ctrl.get_retarget_chains()}
    for chain,start,end in chains:
        if chain not in existing:ctrl.add_retarget_chain(chain,start,end,'')
    EAL.save_loaded_asset(asset);REPORT['assets'].append(asset.get_path_name())
    return asset

try:
    source=unreal.load_asset('/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple')
    target=unreal.load_asset(DEST+'/SK_SakuradaFumiriya')
    if not source or not target:raise RuntimeError('Source or imported target mesh missing')
    src_rig=rig('IK_Manny_P14',source,'pelvis',SOURCE_CHAINS)
    tgt_rig=rig('IK_Fumiriya',target,'J_Bip_C_Hips',TARGET_CHAINS)
    rtpath=DEST+'/Rig/RTG_Manny_Fumiriya'
    rt=unreal.load_asset(rtpath) if EAL.does_asset_exist(rtpath) else AT.create_asset('RTG_Manny_Fumiriya',DEST+'/Rig',unreal.IKRetargeter,unreal.IKRetargetFactory())
    ctrl=unreal.IKRetargeterController.get_controller(rt)
    S=unreal.RetargetSourceOrTarget.SOURCE; T=unreal.RetargetSourceOrTarget.TARGET
    ctrl.set_ik_rig(S,src_rig);ctrl.set_ik_rig(T,tgt_rig)
    ctrl.set_preview_mesh(S,source);ctrl.set_preview_mesh(T,target)
    if ctrl.get_num_retarget_ops()==0:ctrl.add_default_ops()
    ctrl.assign_ik_rig_to_all_ops(S,src_rig);ctrl.assign_ik_rig_to_all_ops(T,tgt_rig)
    for chain,_,_ in TARGET_CHAINS:
        if not ctrl.set_source_chain(chain,chain):
            raise RuntimeError('Unable to map retarget chain '+chain)
    ctrl.auto_align_all_bones(T,unreal.RetargetAutoAlignMethod.CHAIN_TO_CHAIN)
    EAL.save_loaded_asset(rt)
    REPORT['assets'].append(rt.get_path_name())
    REPORT['chain_mapping']={chain:str(ctrl.get_source_chain(chain)) for chain,_,_ in TARGET_CHAINS}
    inputs=unreal.IKRetargetBatchOperationInputs()
    inputs.assets_to_retarget=[EAL.find_asset_data('/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed'),EAL.find_asset_data('/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run')]
    inputs.source_mesh=source;inputs.target_mesh=target;inputs.ik_retarget_asset=rt
    inputs.target_path=DEST+'/Animations';inputs.prefix='SD_';inputs.include_referenced_assets=True
    inputs.overwrite_existing_files=False;inputs.use_source_path=False
    result=unreal.IKRetargetBatchOperation.run_batch_retarget(inputs)
    if not result:
        raise RuntimeError('Retarget batch produced no assets; inspect IK Rig log')
    REPORT['retargeted']=[a.get_asset().get_path_name() for a in result]
    for a in result:
        asset=a.get_asset()
        if asset:EAL.save_loaded_asset(asset)
    # UE5.8 RunBatchRetarget returns AnimationAssetsToRetarget only; the
    # duplicated AnimBlueprints are created/compiled but omitted from results.
    anim_bp=unreal.load_asset(DEST+'/Animations/SD_ABP_Unarmed')
    if not isinstance(anim_bp,unreal.AnimBlueprint):
        raise RuntimeError('Retarget batch did not produce an animation Blueprint')
    EAL.save_loaded_asset(anim_bp)
    REPORT['animation_blueprint']=anim_bp.get_path_name()
    REPORT['status']='retargeted_pending_visual_and_PIE_validation'
except Exception:
    REPORT.update(status='error',error=traceback.format_exc());unreal.log_error(REPORT['error'])
finally:
    (OUT/'character_retarget.json').write_text(json.dumps(REPORT,indent=2),encoding='utf8')
    unreal.log('P14_CHARACTER_RETARGET '+json.dumps(REPORT))
