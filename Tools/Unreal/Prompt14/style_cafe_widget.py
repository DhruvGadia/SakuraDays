"""Apply the HANA dialogue typography and objective panel to its existing UMG asset."""
import unreal as u


def apply_style():
    panel = u.load_asset('/Game/SakuraDays/UI/WBP_CafeDialogue')
    if not panel:
        raise RuntimeError('Create WBP_CafeDialogue before styling it')

    def widget(name):
        return u.EditorUtilityLibrary.find_source_widget_by_name(panel, name)

    def color(r, g, b, a=1.):
        return u.LinearColor(r, g, b, a)

    def plate(name, parent, x, y, width, height, tint, z_order):
        item = widget(name)
        if not item:
            item = u.EditorUtilityLibrary.add_source_widget(panel, u.Border, name, parent)
        item.set_brush_color(tint)
        item.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
        slot = item.get_editor_property('slot')
        slot.set_position(u.Vector2D(x, y))
        slot.set_size(u.Vector2D(width, height))
        slot.set_z_order(z_order)

    def type_style(name, face, size, tint, shadow=False):
        label = widget(name)
        font = label.get_editor_property('font')
        font.set_editor_property('typeface_font_name', face)
        font.set_editor_property('size', size)
        label.set_font(font)
        label.set_color_and_opacity(u.SlateColor(specified_color=tint))
        if shadow:
            label.set_shadow_offset(u.Vector2D(1.3, 1.6))
            label.set_shadow_color_and_opacity(color(.015, .016, .026, .95))
            outline = font.get_editor_property('outline_settings')
            outline.set_editor_property('outline_size', 2)
            outline.set_editor_property('outline_color', color(.03, .025, .04))
            font.set_editor_property('outline_settings', outline)
            label.set_font(font)

    ink = color(.023, .035, .048, .94)
    cream = color(1., .95, .87)
    blossom = color(.99, .61, .67)
    plate('ObjectiveBacking', 'CafeCanvas', 24, 24, 505, 122, ink, -2)
    plate('ObjectiveEdge', 'CafeCanvas', 24, 24, 4, 122, blossom, -1)
    plate('DialogueRule', 'DialogueLayout', 33, 56, 132, 2, blossom, -1)
    widget('DialoguePanel').set_brush_color(ink)
    widget('QuestTitle').set_text('HANA   /   CAFÉ')
    widget('QuestTitle').slot.set_position(u.Vector2D(48, 34))
    widget('QuestText').slot.set_position(u.Vector2D(48, 68))
    widget('QuestText').slot.set_size(u.Vector2D(465, 76))
    widget('InteractionPrompt').set_editor_property('justification', u.TextJustify.CENTER)
    widget('ContinueHint').set_text('E   Read on       1 / 2   Choose       Q   Leave')
    type_style('QuestTitle', 'Bold', 15, blossom)
    type_style('QuestText', 'Regular', 18, cream)
    type_style('SpeakerName', 'Bold', 22, blossom)
    type_style('DialogueBody', 'Regular', 24, cream)
    type_style('ChoiceText', 'Medium', 21, color(1., .79, .56))
    type_style('ContinueHint', 'Regular', 15, color(.69, .78, .79))
    type_style('InteractionPrompt', 'Bold', 21, cream, shadow=True)
    if not u.BlueprintEditorLibrary.compile_blueprint(panel):
        raise RuntimeError('Dialogue widget did not compile')
    u.EditorAssetLibrary.set_metadata_tag(panel, 'SakuraDays.CafePresentation', '1')
    if not u.EditorAssetLibrary.save_loaded_asset(panel, only_if_is_dirty=False):
        raise RuntimeError('Dialogue widget did not save')


apply_style()
