"""Compare reference vs animated joint transforms on the two actual UE skeletons."""
import json
from pathlib import Path
import unreal as u

out = {}
for key, path in (
    ('source', '/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle'),
    ('target', '/Game/SakuraDays/Characters/FumiriyaCM/Animations/SD_MM_Idle'),
):
    lib = u.AnimPoseExtensions
    pose = lib.get_anim_pose_at_time(u.load_asset(path), 0.15, u.AnimPoseEvaluationOptions())
    out[key] = {}
    for bone in lib.get_bone_names(pose):
        name = str(bone)
        row = {}
        for label, getter in [('ref', lib.get_ref_bone_pose), ('idle', lib.get_bone_pose)]:
            for space, enum in [('world', u.AnimPoseSpaces.WORLD), ('local', u.AnimPoseSpaces.LOCAL)]:
                t = getter(pose, bone, enum)
                row[label+'_'+space] = dict(position=t.translation.to_tuple(), scale=t.scale3d.to_tuple())
        out[key][name] = row
(Path(u.Paths.project_saved_dir())/'Prompt14/skeleton_scale.json').write_text(json.dumps(out), encoding='utf8')
