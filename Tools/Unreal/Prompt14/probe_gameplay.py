"""Read-only UE 5.8 scripting capability probe; run in the existing editor."""
import json
from pathlib import Path
import unreal

report = {}
for name in ("BlueprintGraphEditor", "BlueprintGraphPin", "BlueprintEditorLibrary", "WidgetBlueprintFactory", "WidgetBlueprint", "WidgetTree", "CanvasPanel", "CanvasPanelSlot", "TextBlock", "Border", "SubobjectDataSubsystem", "EditorAssetLibrary"):
    cls = getattr(unreal, name, None)
    report[name] = sorted(x for x in dir(cls) if not x.startswith("_")) if cls else None
bp = unreal.load_asset("/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter")
if bp:
    editor = unreal.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")
    report["template_nodes"] = [n.get_node_title() for n in editor.list_all_nodes()]
    report["available_nodes"] = list(editor.list_available_nodes([]))
report["umg_reflected_properties"] = {}
for cls, name, props in ((unreal.WidgetTree, "WidgetTree", ("root_widget",)), (unreal.TextBlock, "TextBlock", ("text", "font", "is_variable"))):
    obj = unreal.new_object(cls)
    for prop in props:
        try:
            value = obj.get_editor_property(prop)
            obj.set_editor_property(prop, value)
            report["umg_reflected_properties"][name + "." + prop] = "read/write supported on transient object"
        except Exception as exc:
            report["umg_reflected_properties"][name + "." + prop] = str(exc)
out = Path(unreal.Paths.project_saved_dir()) / "Prompt14" / "capabilities.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
unreal.log("PROMPT14 gameplay capability report: " + str(out))
