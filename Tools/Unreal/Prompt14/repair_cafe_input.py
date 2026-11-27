"""Upgrade the existing café actor's four keyboard bindings in place.

Run with UnrealEditor-Cmd project.uproject -run=pythonscript -script=<this file>.
"""
from pathlib import Path
import json
import runpy
import unreal as u

directory = Path(u.Paths.project_dir()) / "Tools/Unreal/Prompt14"
source = runpy.run_path(str(directory / "build_cafe_gameplay.py"))
check = source["check"]
bp = check(u.load_asset(source["NPC_PATH"]), "Missing cafe interaction Blueprint")
graph = source["GE"].get_graph_editor_by_name(bp, "EventGraph")
eal = u.EditorAssetLibrary
marker = "SakuraDays.CafePressedBindings"
result = {"asset": bp.get_path_name(), "keys": ["E", "Q", "One", "Two"]}
try:
    version = str(eal.get_metadata_tag(bp, marker))
    if version not in ("1", "2"):
        calls = [node for node in graph.list_all_nodes()
                 if "CallFunction" in node.get_class().get_name()
                 and node.get_node_title().splitlines()[0].replace(" ", "").lower() == "handleinput"]
        check(len(calls) == 1, "Expected one tick call to HandleInput")
        old = calls[0]
        incoming = list(old.find_execute_pin().list_connected_pins())
        outgoing = list(old.find_then_pin().list_connected_pins())
        check(len(incoming) == len(outgoing) == 1, "Unexpected HandleInput execution wiring")
        source["add_cafe_key_events"](bp)
        graph.remove_nodes([old])
        source["link"](incoming[0], outgoing[0])
    if version != "2":
        source["latch_cafe_interact"](bp)
        source["compile_bp"](bp)
        defaults = u.get_default_object(source["BEL"].generated_class(bp))
        defaults.set_editor_property("auto_receive_input", u.AutoReceiveInput.PLAYER0)
        eal.set_metadata_tag(bp, marker, "2")
        check(eal.save_loaded_asset(bp, only_if_is_dirty=False), "Cafe actor save failed")
        result["status"] = "repaired"
    else:
        result["status"] = "already repaired"
except Exception as exc:
    result["error"] = str(exc)
    raise
finally:
    report = Path(u.Paths.project_saved_dir()) / "Prompt14/cafe_input_repair.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
