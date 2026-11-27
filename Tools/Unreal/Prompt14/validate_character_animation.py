"""Read-only animation data checks. These supplement, never replace, PIE QA."""
import json
import math
import traceback
from pathlib import Path
import unreal

DEST='/Game/SakuraDays/Characters/FumiriyaCM'
OUT=Path(unreal.Paths.project_dir())/'Saved/Prompt14'
OUT.mkdir(parents=True,exist_ok=True)
report={'status':'running','sequences':{}}
try:
    mesh=unreal.load_asset(DEST+'/SK_SakuradaFumiriya')
    skeleton=mesh.get_editor_property('skeleton')
    bp=unreal.load_asset(DEST+'/Animations/SD_ABP_Unarmed')
    if bp.get_editor_property('target_skeleton')!=skeleton:
        raise RuntimeError('Animation Blueprint uses a different skeleton')
    report['blueprint_status']=str(bp.get_editor_property('status'))
    if 'ERROR' in report['blueprint_status'].upper():
        raise RuntimeError('Animation Blueprint compile error')
    library=unreal.AnimPoseExtensions
    options=unreal.AnimPoseEvaluationOptions()
    options.set_editor_property('optional_skeletal_mesh',mesh)
    options.set_editor_property('evaluation_type',unreal.AnimDataEvalType.COMPRESSED)
    bones=['J_Bip_C_Hips','J_Bip_C_Head','J_Bip_L_Hand','J_Bip_R_Hand','J_Bip_L_Foot','J_Bip_R_Foot']
    names=['SD_MM_Idle','SD_MF_Unarmed_Walk_Fwd','SD_MF_Unarmed_Jog_Fwd','SD_MM_Jump','SD_MM_Fall_Loop','SD_MM_Land']
    all_paths=unreal.EditorAssetLibrary.list_assets(DEST+'/Animations',recursive=True)
    for name in names:
        candidates=[p for p in all_paths if p.rsplit('.',1)[-1]==name]
        if not candidates:raise RuntimeError('Missing expected sequence '+name)
        seq=unreal.load_asset(candidates[0])
        if seq.get_editor_property('skeleton')!=skeleton:
            raise RuntimeError('Sequence skeleton mismatch '+name)
        length=unreal.AnimationLibrary.get_sequence_length(seq)
        samples=[]
        for fraction in [0,.2,.4,.6,.8]:
            pose=library.get_anim_pose_at_time(seq,length*fraction,options)
            available={str(n) for n in library.get_bone_names(pose)}
            if not set(bones)<=available:raise RuntimeError('Missing humanoid bone in '+name)
            row={}
            for bone in bones:
                transform=library.get_bone_pose(pose,bone,unreal.AnimPoseSpaces.WORLD)
                xyz=transform.translation
                row[bone]=[xyz.x,xyz.y,xyz.z]
                if not all(math.isfinite(n) and abs(n)<10000 for n in row[bone]):
                    raise RuntimeError('Invalid bone position '+name+' '+bone)
            samples.append(row)
        variation=max(math.dist(row[bone],samples[0][bone]) for row in samples for bone in bones)
        if 'Walk' in name or 'Jog' in name:
            if variation<1:raise RuntimeError('Locomotion has no measurable movement '+name)
        report['sequences'][name]={'duration_s':length,'max_bone_movement_cm':variation,'samples_cm':samples}
    report['status']='animation_data_pass_pending_PIE_visual_validation'
except Exception:
    report.update(status='error',error=traceback.format_exc())
    unreal.log_error(report['error'])
finally:
    (OUT/'character_animation_validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    unreal.log('P14_ANIMATION_VALIDATION '+json.dumps(report))
