"""Import, retarget and compile the centimeter-authored player in a single editor session."""
import runpy
import json
from pathlib import Path
import unreal as u

folder = Path(__file__).parent
saved = Path(u.Paths.project_saved_dir()) / 'Prompt14'
if not u.EditorAssetLibrary.does_asset_exist('/Game/SakuraDays/Characters/FumiriyaCM/SK_SakuradaFumiriya'):
    runpy.run_path(str(folder/'import_character.py'))
    if json.loads((saved/'character_import.json').read_text())['status'] == 'error':
        raise RuntimeError('Character import failed. See character_import.json.')
if not u.EditorAssetLibrary.does_asset_exist('/Game/SakuraDays/Characters/FumiriyaCM/Animations/SD_ABP_Unarmed'):
    runpy.run_path(str(folder/'retarget_character.py'))
    if json.loads((saved/'character_retarget.json').read_text())['status'] == 'error':
        raise RuntimeError('Animation retarget failed. See character_retarget.json.')
runpy.run_path(str(folder/'inspect_skeleton_scale.py'))
runpy.run_path(str(folder/'prepare_player.py'))
