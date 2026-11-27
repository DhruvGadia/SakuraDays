"""Author cookable cafe gameplay using UE 5.8's built-in graph editing API.

Run inside Unreal Editor. Creates new SakuraDays assets only; refuses to overwrite
an existing asset. Does not load/save a level or change project settings.
"""
from pathlib import Path
import json
import unreal as u

ROOT = "/Game/SakuraDays"
UI_PATH = ROOT + "/UI/WBP_CafeDialogue"
NPC_PATH = ROOT + "/NPC/BP_CafeInteraction"
BEL = u.BlueprintEditorLibrary
GE = u.BlueprintGraphEditor
REPORT = {"created": [], "compiled": [], "errors": []}


def check(value, message):
    if not value:
        raise RuntimeError(message)
    return value


def type_of(kind):
    return BEL.get_basic_type_by_name(kind)


def pin(node, name, output=False):
    value = node.find_output_pin(name) if output else node.find_input_pin(name)
    check(value.is_valid(), "Missing pin %s on %s" % (name, node.get_node_title()))
    return value


def link(source, destination):
    check(source.try_create_connection(destination), "Cannot connect %s -> %s" % (source.get_pin_name(), destination.get_pin_name()))


def value(destination, data):
    if isinstance(data, u.BlueprintGraphPin):
        link(data, destination)
    else:
        literal = "true" if data is True else "false" if data is False else str(data)
        check(destination.set_pin_value(literal), "Cannot set %s = %s" % (destination.get_pin_name(), literal))


class Graph:
    def __init__(self, bp, name):
        self.bp = bp
        self.ed = GE.get_graph_editor_by_name(bp, name)
        self.index = 0

    def place(self, node):
        check(node, "Node creation failed")
        node.set_node_pos(u.IntPoint((self.index % 8) * 360, (self.index // 8) * 260))
        self.index += 1
        return node

    def call(self, path, args=None, target=None):
        node = self.place(self.ed.add_call_function_node(path))
        if target is not None:
            value(node.find_self_pin(), target)
        for name, data in (args or {}).items():
            value(pin(node, name), data)
        return node

    def pure(self, path, args=None, target=None):
        return self.call(path, args, target).find_result_pin()

    def get(self, name, class_path="", target=None):
        node = self.place(self.ed.add_get_member_variable_node(name, class_path))
        if target is not None:
            value(node.find_self_pin(), target)
        return node.find_result_pin()

    def set(self, start, name, data):
        node = self.place(self.ed.add_set_member_variable_node(name))
        value(pin(node, name), data)
        link(start, node.find_execute_pin())
        return node.find_then_pin()

    def do(self, start, path, args=None, target=None):
        node = self.call(path, args, target)
        link(start, node.find_execute_pin())
        return node.find_then_pin()

    def own(self, start, name):
        # The engine explicitly resolves unqualified local function names against
        # SkeletonGeneratedClass, avoiding subobject-path spelling assumptions.
        return self.do(start, name)

    def branch(self, start, condition):
        node = self.place(self.ed.add_branch_node())
        value(node.find_condition_pin(), condition)
        link(start, node.find_execute_pin())
        return node.find_then_pin(), node.find_else_pin()

    def entry(self):
        return self.ed.find_graph_entry_pin()


MATH = "/Script/Engine.KismetMathLibrary."
STRING = "/Script/Engine.KismetStringLibrary."
TEXT = "/Script/Engine.KismetTextLibrary."
ACTOR = "/Script/Engine.Actor."
PC = "/Script/Engine.PlayerController."
CTRL = "/Script/Engine.Controller."
GAME = "/Script/Engine.GameplayStatics."
SYS = "/Script/Engine.KismetSystemLibrary."
WIDGET = "/Script/UMG.Widget."


def eq(g, name, number):
    return g.pure(MATH + "EqualEqual_IntInt", {"A": g.get(name), "B": number})


def gt(g, left, right):
    return g.pure(MATH + "Greater_DoubleDouble", {"A": left, "B": right})


def lt(g, left, right):
    return g.pure(MATH + "Less_DoubleDouble", {"A": left, "B": right})


def player_controller(g):
    return g.pure(GAME + "GetPlayerController", {"PlayerIndex": 0})


def player_pawn(g):
    return g.pure(GAME + "GetPlayerPawn", {"PlayerIndex": 0})


def and_bool(g, a, b):
    return g.pure(MATH + "BooleanAND", {"A": a, "B": b})


def text_value(g, content):
    return g.pure(TEXT + "Conv_StringToText", {"InString": content})


def ui_ref(g, name):
    return g.get(name, UI_PATH + ".WBP_CafeDialogue_C", g.get("DialogueWidget"))


def ui_text(g, start, name, content):
    return g.do(start, "/Script/UMG.TextBlock.SetText", {"InText": text_value(g, content)}, ui_ref(g, name))


def ui_visible(g, start, name, visible):
    return g.do(start, WIDGET + "SetVisibility", {"InVisibility": "Visible" if visible else "Collapsed"}, ui_ref(g, name))


def compile_bp(bp):
    check(BEL.compile_blueprint(bp), "Blueprint compilation failed: " + bp.get_path_name())
    REPORT["compiled"].append(bp.get_path_name())


def new_bp(path, parent):
    check(not u.EditorAssetLibrary.does_asset_exist(path), "Refusing to overwrite existing asset " + path)
    bp = check(BEL.create_blueprint_asset_with_parent(path, parent), "Cannot create " + path)
    REPORT["created"].append(path)
    return bp


def make_ui():
    bp = new_bp(UI_PATH, u.UserWidget)
    canvas = check(u.EditorUtilityLibrary.add_source_widget(bp, u.CanvasPanel, "CafeCanvas", "None"), "UMG root creation")

    def widget(cls, name, parent, x, y, width, height, anchor=(0, 0), align=(0, 0)):
        w = check(u.EditorUtilityLibrary.add_source_widget(bp, cls, name, parent.get_name()), "UMG child " + name)
        # bIsVariable is reflected without Edit flags, so the general property
        # editor rejects it. The engine's reflected setter sets the authoring
        # flag before compiling the ordinary runtime widget class.
        u.get_default_object(u.SystemLibrary).call_method("SetBoolPropertyByName", (w, "bIsVariable", True))
        slot = w.get_editor_property("slot")
        slot.set_anchors(u.Anchors(u.Vector2D(*anchor), u.Vector2D(*anchor)))
        slot.set_alignment(u.Vector2D(*align))
        slot.set_position(u.Vector2D(x, y))
        slot.set_size(u.Vector2D(width, height))
        return w

    def label(name, parent, x, y, width, height, content, size=22, color=(0.96, 0.91, 0.86, 1), anchor=(0, 0), align=(0, 0)):
        w = widget(u.TextBlock, name, parent, x, y, width, height, anchor, align)
        w.set_text(content)
        font = w.get_editor_property("font")
        font.set_editor_property("size", size)
        w.set_font(font)
        w.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*color)))
        w.set_auto_wrap_text(True)
        return w

    panel = widget(u.Border, "DialoguePanel", canvas, 0, -42, 1010, 244, (0.5, 1), (0.5, 1))
    panel.set_brush_color(u.LinearColor(0.035, 0.052, 0.064, 0.96))
    panel.set_padding(u.Margin(0))
    inner = check(u.EditorUtilityLibrary.add_source_widget(bp, u.CanvasPanel, "DialogueLayout", panel.get_name()), "UMG inner canvas")
    label("SpeakerName", inner, 32, 18, 920, 34, "AOI  /  HANA CAFE", 23, (1, 0.64, 0.70, 1))
    label("DialogueBody", inner, 32, 65, 946, 88, "", 24)
    label("ChoiceText", inner, 32, 154, 946, 42, "", 21, (1, 0.79, 0.54, 1))
    label("ContinueHint", inner, 32, 205, 946, 28, "E  Continue     Q  Leave", 16, (0.61, 0.69, 0.72, 1))
    label("InteractionPrompt", canvas, 0, -58, 660, 42, "", 22, anchor=(0.5, 1), align=(0.5, 1))
    label("QuestTitle", canvas, 34, 32, 520, 32, "SAKURA DAYS", 19, (1, 0.69, 0.74, 1))
    label("QuestText", canvas, 34, 71, 580, 74, "Meet Aoi at HANA Cafe.", 20)
    panel.set_visibility(u.SlateVisibility.COLLAPSED)
    compile_bp(bp)
    # bIsVariable itself is protected even for Python reads. Validate the
    # result that matters: compilation exposes each runtime widget reference.
    required = {"DialoguePanel", "SpeakerName", "DialogueBody", "ChoiceText",
                "InteractionPrompt", "QuestText"}
    defaults = u.get_default_object(BEL.generated_class(bp))
    for name in sorted(required):
        # The CDO reference may be None before a widget is instantiated; a
        # missing reflected member raises instead of returning None.
        defaults.get_editor_property(name)
    REPORT["widget_references"] = sorted(required)
    return bp


FUNCTIONS = ("OpenConversation", "CloseConversation", "AdvanceDialogue", "AcceptErrand", "DeclineErrand", "CollectParcel", "RefreshView", "RefreshRange", "FacePlayer")


def latch_cafe_interact(bp):
    g = Graph(bp, "EventGraph")
    keys = [node for node in g.ed.list_all_nodes()
            if "InputKey" in node.get_class().get_name()
            and node.get_node_title().strip() == "E"]
    check(len(keys) == 1, "Expected one E key event")
    pressed = pin(keys[0], "Pressed", True)
    released = pin(keys[0], "Released", True)
    destinations = list(pressed.list_connected_pins())
    check(len(destinations) == 1 and not list(released.list_connected_pins()),
          "Unexpected E key wiring")
    name = "CafeInteractKeyHeld"
    check(g.ed.add_member_variable(name, type_of("bool"), "false"), "Cannot create E latch")
    g.index = 168
    check(pressed.break_single_pin_link(destinations[0]), "Cannot rewire E press")
    _, first = g.branch(pressed, g.get(name))
    link(g.set(first, name, True), destinations[0])
    g.set(released, name, False)


def add_cafe_key_events(bp):
    g = Graph(bp, "EventGraph")
    catalog = set(g.ed.list_available_nodes([]))
    g.index = 120

    def pressed(key):
        action = "Input|KeyboardEvents|" + key
        check(action in catalog, "Missing keyboard event " + action)
        event = g.place(g.ed.create_node_from_name(action, u.Vector2D(0, 0), []))
        return pin(event, "Pressed", True)

    ready, _ = g.branch(pressed("E"), g.pure(SYS + "IsValid", {"Object": player_pawn(g)}))
    ready, _ = g.branch(ready, g.pure(SYS + "IsValid", {"Object": g.get("DialogueWidget")}))
    talking, walking = g.branch(ready, g.get("ConversationOpen"))
    _, regular = g.branch(talking, eq(g, "DialogueStep", 3))
    g.own(regular, "AdvanceDialogue")
    walking = g.own(walking, "RefreshRange")
    pickup, walking = g.branch(walking, g.get("NearParcel"))
    g.own(pickup, "CollectParcel")
    cafe, _ = g.branch(walking, g.get("NearCafe"))
    g.own(cafe, "OpenConversation")

    talking, _ = g.branch(pressed("Q"), g.get("ConversationOpen"))
    g.own(talking, "CloseConversation")
    for key, function in (("1", "AcceptErrand"), ("2", "DeclineErrand")):
        talking, _ = g.branch(pressed(key), g.get("ConversationOpen"))
        choosing, _ = g.branch(talking, eq(g, "DialogueStep", 3))
        g.own(choosing, function)


def make_npc(ui):
    bp = new_bp(NPC_PATH, u.Actor)
    ge = GE.get_graph_editor_by_name(bp, "EventGraph")
    for name, kind, default in (("QuestState", "int", "0"), ("DialogueStep", "int", "0"), ("ConversationOpen", "bool", "false"), ("NearCafe", "bool", "false"), ("NearParcel", "bool", "false"), ("FullLine", "string", ""), ("LineStartedAt", "real", "0"), ("RevealNow", "bool", "false"), ("Speaker", "string", "Aoi"), ("InteractionRange", "real", "260")):
        check(ge.add_member_variable(name, type_of(kind), default), "Cannot create variable " + name)
    check(ge.add_member_variable("Parcel", BEL.get_object_reference_type(u.Actor)), "Parcel var")
    check(ge.add_member_variable("CafeOwner", BEL.get_object_reference_type(u.Actor)), "CafeOwner var")
    check(ge.add_member_variable("FacingYawOffset", type_of("real"), "0"), "FacingYawOffset var")
    check(ge.add_member_variable("DialogueWidget", BEL.get_object_reference_type(BEL.generated_class(ui))), "Widget var")
    for name in ("Parcel", "CafeOwner", "FacingYawOffset", "Speaker", "InteractionRange"):
        BEL.set_blueprint_variable_instance_editable(bp, name, True)
    for name in FUNCTIONS:
        GE.create_and_edit_function_graph(bp, name)
    compile_bp(bp)

    # Open and close balance only their own movement/look locks. No mapping,
    # pawn, camera, controller class, or project default changes are required.
    g = Graph(bp, "OpenConversation")
    already, start = g.branch(g.entry(), g.get("ConversationOpen"))
    start = g.set(start, "ConversationOpen", True)
    start = g.set(start, "RevealNow", False)
    start = g.set(start, "LineStartedAt", g.pure(SYS + "GetGameTimeInSeconds"))
    start = g.set(start, "DialogueStep", 1)
    start = g.do(start, CTRL + "SetIgnoreMoveInput", {"bNewMoveInput": True}, player_controller(g))
    start = g.do(start, CTRL + "SetIgnoreLookInput", {"bNewLookInput": True}, player_controller(g))
    intro, other = g.branch(start, eq(g, "QuestState", 0))
    g.set(intro, "FullLine", "Welcome to HANA! The blossoms arrived before our delivery today. Could you help me with a small errand?")
    waiting, other = g.branch(other, eq(g, "QuestState", 1))
    g.set(waiting, "FullLine", "Our tea parcel is waiting beside the neighborhood noticeboard down the street. Bring it back and I will put the kettle on.")
    returned, done = g.branch(other, eq(g, "QuestState", 2))
    returned = g.set(returned, "QuestState", 3)
    g.set(returned, "FullLine", "You found it! Thank you. This first cup is on me. Come back whenever you need a quiet moment beneath the blossoms.")
    g.set(done, "FullLine", "Your usual table is waiting. Thanks again for helping the cafe today. Take your time; the petals are especially lovely now.")

    g = Graph(bp, "CloseConversation")
    start, closed = g.branch(g.entry(), g.get("ConversationOpen"))
    start = g.set(start, "ConversationOpen", False)
    start = g.do(start, CTRL + "SetIgnoreMoveInput", {"bNewMoveInput": False}, player_controller(g))
    g.do(start, CTRL + "SetIgnoreLookInput", {"bNewLookInput": False}, player_controller(g))

    g = Graph(bp, "AdvanceDialogue")
    reveal, advance = g.branch(g.entry(), g.pure(MATH + "Not_PreBool", {"A": g.get("RevealNow")}))
    g.set(reveal, "RevealNow", True)
    first, finish = g.branch(advance, and_bool(g, eq(g, "QuestState", 0), eq(g, "DialogueStep", 1)))
    g.set(first, "DialogueStep", 3)
    waiting_choice, finish = g.branch(finish, eq(g, "DialogueStep", 3))
    g.own(finish, "CloseConversation")

    for fn, accepted in (("AcceptErrand", True), ("DeclineErrand", False)):
        g = Graph(bp, fn)
        start = g.entry()
        if accepted:
            start = g.set(start, "QuestState", 1)
        start = g.set(start, "DialogueStep", 2)
        start = g.set(start, "RevealNow", False)
        start = g.set(start, "LineStartedAt", g.pure(SYS + "GetGameTimeInSeconds"))
        g.set(start, "FullLine", "Wonderful! Look for the wrapped tea parcel beside the neighborhood noticeboard. I will be right here." if accepted else "Of course. Enjoy the street, and let me know if you have a moment later.")

    g = Graph(bp, "CollectParcel")
    start = g.set(g.entry(), "QuestState", 2)
    start = g.do(start, ACTOR + "SetActorHiddenInGame", {"bNewHidden": True}, g.get("Parcel"))
    g.do(start, ACTOR + "SetActorEnableCollision", {"bNewActorEnableCollision": False}, g.get("Parcel"))

    g = Graph(bp, "RefreshRange")
    # This nonvisual Actor has no scene root. Its own transform is not a reliable
    # interaction anchor; use the actual placed café character instead.
    start = g.set(g.entry(), "NearCafe", False)
    start = g.set(start, "NearParcel", False)
    owner, invalid_owner = g.branch(start, g.pure(SYS + "IsValid", {"Object": g.get("CafeOwner")}))
    cafe_distance = g.pure(ACTOR + "GetDistanceTo", {"OtherActor": player_pawn(g)}, g.get("CafeOwner"))
    owner = g.set(owner, "NearCafe", lt(g, cafe_distance, g.get("InteractionRange")))
    parcel_check = g.place(g.ed.add_branch_node())
    value(parcel_check.find_condition_pin(), g.pure(SYS + "IsValid", {"Object": g.get("Parcel")}))
    link(owner, parcel_check.find_execute_pin())
    link(invalid_owner, parcel_check.find_execute_pin())
    valid, invalid = parcel_check.find_then_pin(), parcel_check.find_else_pin()
    parcel_distance = g.pure(ACTOR + "GetDistanceTo", {"OtherActor": player_pawn(g)}, g.get("Parcel"))
    g.set(valid, "NearParcel", and_bool(g, eq(g, "QuestState", 1), lt(g, parcel_distance, 220)))

    # The separately placed skeletal actor owns its looping idle animation.
    # Only yaw is adjusted at runtime; its authored floor height is preserved.
    g = Graph(bp, "FacePlayer")
    start, idle = g.branch(g.entry(), g.get("ConversationOpen"))
    start, invalid = g.branch(start, g.pure(SYS + "IsValid", {"Object": g.get("CafeOwner")}))
    desired = g.pure(MATH + "FindLookAtRotation", {
        "Start": g.pure(ACTOR + "K2_GetActorLocation", target=g.get("CafeOwner")),
        "Target": g.pure(ACTOR + "K2_GetActorLocation", target=player_pawn(g)),
    })
    angles = g.call(MATH + "BreakRotator", {"InRot": desired})
    yaw = g.pure(MATH + "Add_DoubleDouble", {"A": pin(angles, "Yaw", True), "B": g.get("FacingYawOffset")})
    desired = g.pure(MATH + "MakeRotator", {"Roll": 0, "Pitch": 0, "Yaw": yaw})
    facing = g.pure(MATH + "RInterpTo", {
        "Current": g.pure(ACTOR + "K2_GetActorRotation", target=g.get("CafeOwner")),
        "Target": desired, "DeltaTime": g.pure(GAME + "GetWorldDeltaSeconds"), "InterpSpeed": 4,
    })
    g.do(start, ACTOR + "K2_SetActorRotation", {"NewRotation": facing, "bTeleportPhysics": False}, g.get("CafeOwner"))

    g = Graph(bp, "RefreshView")
    # Quest HUD refresh branches all continue into conversation presentation.
    state0, other = g.branch(g.entry(), eq(g, "QuestState", 0))
    q0 = ui_text(g, state0, "QuestText", "A quiet afternoon\nMeet Aoi at HANA Cafe.")
    state1, other = g.branch(other, eq(g, "QuestState", 1))
    q1 = ui_text(g, state1, "QuestText", "Tea for HANA\nCollect the parcel beside the neighborhood noticeboard.")
    state2, state3 = g.branch(other, eq(g, "QuestState", 2))
    q2 = ui_text(g, state2, "QuestText", "Tea for HANA\nReturn the tea parcel to Aoi.")
    q3 = ui_text(g, state3, "QuestText", "Tea for HANA  /  Complete\nEnjoy the street. Aoi has saved you a table.")
    branch = g.place(g.ed.add_branch_node())
    value(branch.find_condition_pin(), g.get("ConversationOpen"))
    for q in (q0, q1, q2, q3):
        link(q, branch.find_execute_pin())
    talking, walking = branch.find_then_pin(), branch.find_else_pin()
    talking = ui_visible(g, talking, "DialoguePanel", True)
    talking = ui_visible(g, talking, "InteractionPrompt", False)
    talking = ui_text(g, talking, "SpeakerName", g.get("Speaker"))
    reveal, typing = g.branch(talking, g.get("RevealNow"))
    reveal = ui_text(g, reveal, "DialogueBody", g.get("FullLine"))
    elapsed = g.pure(MATH + "Subtract_DoubleDouble", {"A": g.pure(SYS + "GetGameTimeInSeconds"), "B": g.get("LineStartedAt")})
    count = g.pure(MATH + "FTrunc", {"A": g.pure(MATH + "Multiply_DoubleDouble", {"A": elapsed, "B": 38})})
    partial = g.pure(STRING + "Left", {"SourceString": g.get("FullLine"), "Count": count})
    typing = ui_text(g, typing, "DialogueBody", partial)
    length = g.pure(STRING + "Len", {"S": g.get("FullLine")})
    finished, typing = g.branch(typing, g.pure(MATH + "GreaterEqual_IntInt", {"A": count, "B": length}))
    finished = g.set(finished, "RevealNow", True)
    choices = g.place(g.ed.add_branch_node())
    value(choices.find_condition_pin(), eq(g, "DialogueStep", 3))
    for p in (reveal, finished, typing):
        link(p, choices.find_execute_pin())
    ui_text(g, choices.find_then_pin(), "ChoiceText", "1  I can help.                 2  Maybe another time.")
    ui_text(g, choices.find_else_pin(), "ChoiceText", "")
    walking = ui_visible(g, walking, "DialoguePanel", False)
    walking = ui_visible(g, walking, "InteractionPrompt", True)
    parcel, walking = g.branch(walking, g.get("NearParcel"))
    ui_text(g, parcel, "InteractionPrompt", "[ E ]  Pick up the tea parcel")
    cafe, away = g.branch(walking, g.get("NearCafe"))
    ui_text(g, cafe, "InteractionPrompt", "[ E ]  Talk to Aoi")
    ui_text(g, away, "InteractionPrompt", "")

    g = Graph(bp, "EventGraph")
    begin = BEL.add_event_override(bp, "ReceiveBeginPlay", u.IntPoint(0, 0))
    catalog = list(g.ed.list_available_nodes([]))
    candidates = [s for s in catalog if s.endswith("|CreateWidget")]
    check(candidates, "CreateWidget node missing from node catalog")
    create = g.place(g.ed.create_node_from_name(candidates[0], u.Vector2D(300, 0), []))
    value(pin(create, "Class"), BEL.generated_class(ui).get_path_name())
    value(pin(create, "OwningPlayer"), player_controller(g))
    link(begin.find_then_pin(), create.find_execute_pin())
    start = g.set(create.find_then_pin(), "DialogueWidget", create.find_result_pin())
    g.do(start, "/Script/UMG.UserWidget.AddToViewport", {"ZOrder": 10}, g.get("DialogueWidget"))
    tick = BEL.add_event_override(bp, "ReceiveTick", u.IntPoint(0, 800))
    valid, invalid = g.branch(tick.find_then_pin(), g.pure(SYS + "IsValid", {"Object": player_pawn(g)}))
    valid, invalid = g.branch(valid, g.pure(SYS + "IsValid", {"Object": g.get("DialogueWidget")}))
    start = g.own(valid, "RefreshRange")
    start = g.own(start, "FacePlayer")
    g.own(start, "RefreshView")
    end = BEL.add_event_override(bp, "ReceiveEndPlay", u.IntPoint(0, 1500))
    g.own(end.find_then_pin(), "CloseConversation")
    add_cafe_key_events(bp)
    latch_cafe_interact(bp)
    compile_bp(bp)
    cdo = u.get_default_object(BEL.generated_class(bp))
    cdo.set_editor_property("auto_receive_input", u.AutoReceiveInput.PLAYER0)
    tick_settings = cdo.get_editor_property("primary_actor_tick")
    # KismetCompiler enables bCanEverTick when it compiles ReceiveTick for an
    # Actor Blueprint. That internal bit is protected; do not override it.
    tick_settings.set_editor_property("start_with_tick_enabled", True)
    cdo.set_editor_property("primary_actor_tick", tick_settings)
    return bp


def main():
    ui = make_ui()
    npc = make_npc(ui)
    u.EditorAssetLibrary.set_metadata_tag(npc, "SakuraDays.CafePressedBindings", "2")
    for bp in (ui, npc):
        compile_bp(bp)
        check(u.EditorAssetLibrary.save_loaded_asset(bp, only_if_is_dirty=False), "Save failed " + bp.get_path_name())
    REPORT["integration"] = "Place BP_CafeInteraction at Aoi; assign Parcel and CafeOwner actors. CafeOwner should have its idle animation configured; FacingYawOffset adjusts imported forward axes. No map was modified."
    return REPORT


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        REPORT["errors"].append(str(exc))
        raise
    finally:
        out = Path(u.Paths.project_saved_dir()) / "Prompt14" / "gameplay_build.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(REPORT, indent=2), encoding="utf-8")
