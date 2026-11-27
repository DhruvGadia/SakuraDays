# Sakurada Fumiriya character source

Source character: **Sakurada Fumiriya**, a VRoid Studio beta sample by pixiv Inc.

License: **Creative Commons CC0 1.0 Universal**. The official publisher page identifies this specific sample as CC0 and permits editing and use. This permits redistribution of the source and derived game assets; attribution is recorded here for traceability even though CC0 does not require it.

- Publisher's model-specific license: https://vroid.pixiv.help/hc/en-us/articles/360014788554-Sakurada-Fumiriya
- CC0 legal instrument: https://creativecommons.org/publicdomain/zero/1.0/
- Download mirror: https://github.com/madjin/vrm-samples/blob/master/vroid/beta/Sakurada_Fumiriya.vrm
- Download URL: https://raw.githubusercontent.com/madjin/vrm-samples/master/vroid/beta/Sakurada_Fumiriya.vrm
- Retrieved: 2026-11-17
- Original SHA-256: `D8FB05F33E377DF028CB6B9D58C441CE68326C41FA23F6C735D40C65AE3DC710`
- Original size: 19,342,280 bytes

The embedded VRM metadata agrees with the official page: title `Sakurada Fumiriya`, `licenseName: CC0`, `allowedUserName: Everyone`, and `commercialUssageName: Allow`. `otherPermissionUrl` and `otherLicenseUrl` are empty. The unchanged original VRM is retained. This decision does **not** apply to newer VRoid presets, which have different terms.

## Conversion

`../prepare_fumiriya.py` uses Blender 5.2.3's bundled glTF importer and FBX exporter. No VRM addon or third-party runtime dependency is used. The original VRM is retained unchanged. The SakuraDays derivative removes the necktie faces, gives all hair materials a warm chestnut tint, and scales geometry, skeleton and facial shape keys together to 1.75 m. Skin weights, UVs and texture pixels are retained. A GLB intermediary removes VRM from the required-extension list while retaining its metadata. Only skinned meshes are exported, excluding the importer's bone-display helper meshes.

The source conversion synchronizes raw face vertices with the scaled neutral shape-key Basis before FBX export. `../validate_fumiriya_fbx.py` checks the exported FBX by reimporting it into Blender: all vertices weighted, one armature, 107 bones, 1.74986 m neutral height, 0.02522 m maximum Blink displacement and working forearm deformation. This is source-conversion validation, not Unreal gameplay validation.

The preview uses a rough diffuse surface interpretation of the source textures, not the original MToon runtime shader. VRM-specific spring-bone physics are not converted. Facial morph availability does not itself implement facial animation.

Generated outputs: `SK_SakuradaFumiriya.fbx`, `SakuradaFumiriya.blend`, `Textures/`, `conversion_report.json`, `vrm_metadata.json`. Previews are local inspection evidence, not in-engine gameplay captures.

## Prompt 14 integration

`../export_unreal_centimeters.py` creates the separate `SK_SakuradaFumiriyaCM.fbx` for the current Unreal workflow. It bakes a 100× data-space conversion and a 180° Z-axis facing correction into the armature, meshes and shape keys, then exports with the scene unit scale set to 0.01. The original meter-source `.blend` is not saved over by this step. Keep the two FBXs distinct and use the matching import workflow; do not add another arbitrary 100× placed-actor scale.

The current player candidate uses `/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya`, with a derived player Blueprint and retargeted Unreal Third Person locomotion. Earlier `/Fumiriya/` assets are retained development intermediates. Aoi uses the same licensed character base with an original HANA uniform texture produced by `../build_aoi_uniform.py`; the uniform report records that the base mesh/rig and player texture were not modified by that texture adaptation.

Import and retarget assets now exist; their presence does not establish a successful current PIE test. See [the slice-of-life guide](../../../Docs/SLICE_OF_LIFE.md) for integration scope and the latest validation status. Source-conversion reports above remain distinct from gameplay evidence. The pixiv model-specific CC0 statement was checked again on 24 November 2026. Unreal template animations and other project content are governed separately; this source credit does not declare the complete SakuraDays project CC0.
