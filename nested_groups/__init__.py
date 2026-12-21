bl_info = {
    "name": "Nested Groups",
    "author": "Blender Grouping Addon",
    "version": (0, 1, 0),
    "blender": (5, 1, 0),
    "location": "3D View > Sidebar > Groups",
    "description": "Nested selection groups with double-click drill-down",
    "category": "Object",
}

import bpy
from bpy.props import BoolProperty, PointerProperty, StringProperty

GROUP = "nested_groups_group"
ROOT = "nested_groups_root"
_keymaps = []


def group_paths(scene):
    """Only dedicated group collections participate; never ordinary collections."""
    paths = {}

    def visit(collection, path):
        if collection.get(GROUP):
            path = path + (collection,)
            paths[collection] = path
        for child in collection.children:
            visit(child, path)

    visit(scene.collection, ())
    return paths


def object_path(scene, obj):
    matches = [p for c, p in group_paths(scene).items() if obj.name in c.objects]
    # Groups made here have exclusive membership. Reject ambiguous manual edits.
    if len(matches) > 1:
        raise ValueError("Object belongs to multiple groups; fix its group links in the Outliner")
    return matches[0] if matches else ()


def scope_for(context):
    scope = context.window_manager.ng_scope
    return scope if scope in group_paths(context.scene) else None


def target_for(scene, obj, scope):
    path = object_path(scene, obj)
    if scope in path:
        index = path.index(scope) + 1
    else:
        index = 0
    return path[index] if index < len(path) else obj


def selectable_members(context, target):
    allowed = set(context.selectable_objects)
    objects = target.all_objects if isinstance(target, bpy.types.Collection) else (target,)
    return [obj for obj in objects if obj in allowed]


def apply_selection(context, target, hit=None, extend=False, previous=None):
    members = selectable_members(context, target)
    previous = set(context.selected_objects) if previous is None else set(previous)
    toggle_off = extend and members and all(obj in previous for obj in members)
    desired = (previous - set(members) if toggle_off else previous | set(members)) if extend else set(members)
    for obj in set(context.selected_objects) | desired:
        obj.select_set(obj in desired)
    active = hit if hit in desired else next((obj for obj in members if obj in desired), None)
    if active is None:
        active = next(iter(desired), None)
    context.view_layer.objects.active = active


def root_collection(scene):
    root = next((c for c in scene.collection.children if c.get(ROOT)), None)
    if root is None:
        root = bpy.data.collections.new("Nested Groups")
        root[ROOT] = True
        scene.collection.children.link(root)
    return root


def selection_units(context):
    """A fully selected group is one unit; a partial group exposes its children."""
    selected = set(context.selected_objects)
    paths = group_paths(context.scene)
    units = []
    covered = set()
    for collection, path in sorted(paths.items(), key=lambda item: len(item[1])):
        members = set(collection.all_objects)
        if members and members <= selected and not members & covered:
            units.append((collection, path[-2] if len(path) > 1 else None))
            covered |= members
    for obj in selected - covered:
        path = object_path(context.scene, obj)
        units.append((obj, path[-1] if path else None))
    return units


class NG_OT_create(bpy.types.Operator):
    bl_idname = "nested_groups.create"
    bl_label = "Group Selected"
    bl_description = "Create a group, preserving fully selected groups as nested children"
    bl_options = {'REGISTER', 'UNDO'}

    name: StringProperty(name="Group Name", default="Group")

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT' and bool(context.selected_objects)

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        try:
            units = selection_units(context)
        except ValueError as error:
            self.report({'WARNING'}, str(error))
            return {'CANCELLED'}
        parents = {parent for _, parent in units}
        if len(parents) != 1:
            self.report({'WARNING'}, "Select objects or complete groups at the same hierarchy level")
            return {'CANCELLED'}
        parent = next(iter(parents)) or root_collection(context.scene)
        if parent.library or any(unit.library for unit, _ in units):
            self.report({'WARNING'}, "Linked data must be made local before grouping")
            return {'CANCELLED'}
        group = bpy.data.collections.new(self.name.strip() or "Group")
        group[GROUP] = True
        parent.children.link(group)
        for unit, old_parent in units:
            if isinstance(unit, bpy.types.Collection):
                group.children.link(unit)
                parent.children.unlink(unit)
            else:
                group.objects.link(unit)
                if old_parent:
                    old_parent.objects.unlink(unit)
        context.window_manager.ng_scope = None
        self.report({'INFO'}, "Created " + group.name)
        return {'FINISHED'}


class NG_OT_ungroup(bpy.types.Operator):
    bl_idname = "nested_groups.ungroup"
    bl_label = "Ungroup"
    bl_description = "Dissolve the focused group, or the active object's group, keeping its contents"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return context.mode == 'OBJECT'

    def execute(self, context):
        group = scope_for(context)
        if group is None and context.active_object:
            try:
                path = object_path(context.scene, context.active_object)
            except ValueError as error:
                self.report({'WARNING'}, str(error))
                return {'CANCELLED'}
            group = path[-1] if path else None
        if group is None:
            self.report({'WARNING'}, "Select a grouped object or enter a group first")
            return {'CANCELLED'}
        path = group_paths(context.scene)[group]
        parent = path[-2] if len(path) > 1 else root_collection(context.scene)
        if group.library or parent.library:
            self.report({'WARNING'}, "Linked groups must be made local first")
            return {'CANCELLED'}
        for obj in list(group.objects):
            if obj.name not in parent.objects:
                parent.objects.link(obj)
        for child in list(group.children):
            if child.name not in parent.children:
                parent.children.link(child)
        context.window_manager.ng_scope = path[-2] if len(path) > 1 else None
        bpy.data.collections.remove(group)
        return {'FINISHED'}


class NG_OT_level(bpy.types.Operator):
    bl_idname = "nested_groups.level"
    bl_label = "Level Up"
    bl_description = "Leave the current group and select it as a whole"

    reset: BoolProperty(default=False)

    def execute(self, context):
        scope = scope_for(context)
        if self.reset:
            context.window_manager.ng_scope = None
        elif scope:
            path = group_paths(context.scene)[scope]
            context.window_manager.ng_scope = path[-2] if len(path) > 1 else None
            apply_selection(context, scope)
        return {'FINISHED'}


class NG_OT_select(bpy.types.Operator):
    bl_idname = "nested_groups.select"
    bl_label = "Select Nested Group"
    bl_options = {'UNDO', 'INTERNAL'}

    drill: BoolProperty(default=False)
    individual: BoolProperty(default=False)
    extend: BoolProperty(default=False)

    @classmethod
    def poll(cls, context):
        return (context.area and context.area.type == 'VIEW_3D'
                and context.region and context.region.type == 'WINDOW'
                and context.mode == 'OBJECT' and context.window_manager.ng_enabled)

    def invoke(self, context, event):
        if event.alt or context.space_data.local_view:
            return {'PASS_THROUGH'}
        previous = list(context.selected_objects)
        # Blender's own picker handles occlusion, object types and viewport modes.
        for obj in previous:
            obj.select_set(False)
        context.view_layer.objects.active = None
        bpy.ops.view3d.select(location=(event.mouse_region_x, event.mouse_region_y),
                              deselect_all=True, object=True)
        hit = context.view_layer.objects.active
        if hit is None or not hit.select_get():
            if self.extend:
                for obj in previous:
                    obj.select_set(True)
                context.view_layer.objects.active = next(iter(previous), None)
            else:
                context.window_manager.ng_scope = None
            return {'FINISHED'}
        try:
            scope = scope_for(context)
            if scope not in object_path(context.scene, hit):
                scope = None
            target = hit if self.individual else target_for(context.scene, hit, scope)
            if self.drill and isinstance(target, bpy.types.Collection):
                scope = target
                target = target_for(context.scene, hit, scope)
            if not self.individual:
                context.window_manager.ng_scope = scope
            apply_selection(context, target, hit, self.extend, previous)
        except ValueError as error:
            apply_selection(context, hit, hit)
            self.report({'WARNING'}, str(error))
        return {'FINISHED'}


class NG_PT_panel(bpy.types.Panel):
    bl_label = "Nested Groups"
    bl_idname = "NG_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Groups"

    def draw(self, context):
        layout = self.layout
        layout.prop(context.window_manager, "ng_enabled", text="Group Selection")
        layout.operator("nested_groups.create", icon='NEWFOLDER')
        layout.operator("nested_groups.ungroup")
        scope = scope_for(context)
        layout.separator()
        layout.label(text="Inside: " + (scope.name if scope else "Top Level"))
        row = layout.row(align=True)
        row.operator("nested_groups.level", text="Level Up", icon='TRIA_UP')
        row.operator("nested_groups.level", text="Top Level").reset = True
        layout.separator()
        layout.label(text="Click: select group")
        layout.label(text="Double-click: one level deeper")
        layout.label(text="Ctrl-click: individual object")
        layout.label(text="Shift-click: toggle selection")


_classes = (NG_OT_create, NG_OT_ungroup, NG_OT_level, NG_OT_select, NG_PT_panel)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.ng_enabled = BoolProperty(name="Group Selection", default=True)
    bpy.types.WindowManager.ng_scope = PointerProperty(type=bpy.types.Collection)
    config = bpy.context.window_manager.keyconfigs.addon
    if config:
        km = config.keymaps.new(name='Object Mode', space_type='EMPTY')
        for ctrl in (False, True):
            for shift in (False, True):
                for value in ('CLICK', 'DOUBLE_CLICK'):
                    item = km.keymap_items.new('nested_groups.select', 'LEFTMOUSE', value,
                                               ctrl=ctrl, shift=shift)
                    item.properties.individual = ctrl
                    item.properties.extend = shift
                    item.properties.drill = value == 'DOUBLE_CLICK' and not ctrl
                    _keymaps.append((km, item))


def unregister():
    for km, item in _keymaps:
        km.keymap_items.remove(item)
    _keymaps.clear()
    del bpy.types.WindowManager.ng_scope
    del bpy.types.WindowManager.ng_enabled
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
