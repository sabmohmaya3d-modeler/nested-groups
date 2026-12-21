"""Run with blender --background --factory-startup --python tests/blender_smoke.py."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nested_groups as ng

ng.register()
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def obj(name):
    result = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(result)
    return result


def select(*objects):
    for item in bpy.context.selected_objects:
        item.select_set(False)
    for item in objects:
        item.select_set(True)
    bpy.context.view_layer.objects.active = objects[0] if objects else None


a, b, c, d = [obj(name) for name in 'ABCD']
select(a, b)
assert bpy.ops.nested_groups.create(name='Inner') == {'FINISHED'}
inner = bpy.data.collections['Inner']
select(a, b, c)
assert bpy.ops.nested_groups.create(name='Middle') == {'FINISHED'}
middle = bpy.data.collections['Middle']
select(a, b, c, d)
assert bpy.ops.nested_groups.create(name='Outer') == {'FINISHED'}
outer = bpy.data.collections['Outer']
assert ng.object_path(bpy.context.scene, a) == (outer, middle, inner)
assert ng.target_for(bpy.context.scene, a, None) == outer
assert ng.target_for(bpy.context.scene, a, outer) == middle
assert ng.target_for(bpy.context.scene, a, middle) == inner
assert ng.target_for(bpy.context.scene, a, inner) == a
assert ng.target_for(bpy.context.scene, c, middle) == c
ng.apply_selection(bpy.context, outer, a)
assert set(bpy.context.selected_objects) == {a, b, c, d}
ng.apply_selection(bpy.context, inner, a)
assert set(bpy.context.selected_objects) == {a, b}
ng.apply_selection(bpy.context, a, a)
assert set(bpy.context.selected_objects) == {a}
ng.apply_selection(bpy.context, inner, a, extend=True)
assert set(bpy.context.selected_objects) == {a, b}
ng.apply_selection(bpy.context, inner, a, extend=True)
assert not bpy.context.selected_objects

# Cannot silently split an existing hierarchy across unrelated parents.
select(a, d)
before = len(bpy.data.collections)
assert bpy.ops.nested_groups.create(name='Invalid') == {'CANCELLED'}
assert len(bpy.data.collections) == before

# Return from a nested scope and select its complete contents.
select(c, d)
bpy.context.window_manager.ng_scope = middle
assert bpy.ops.nested_groups.level() == {'FINISHED'}
assert bpy.context.window_manager.ng_scope == outer
assert set(bpy.context.selected_objects) == {a, b, c}

# Dissolve a middle level without deleting objects or their original links.
bpy.context.window_manager.ng_scope = middle
assert bpy.ops.nested_groups.ungroup() == {'FINISHED'}
assert ng.object_path(bpy.context.scene, a) == (outer, inner)
assert ng.object_path(bpy.context.scene, c) == (outer,)
for item in (a, b, c, d):
    assert item.name in bpy.context.scene.collection.objects

# Hidden/unselectable members are skipped.
b.hide_select = True
ng.apply_selection(bpy.context, inner, a)
assert set(bpy.context.selected_objects) == {a}
b.hide_select = False

# Persist group data across save/load and tolerate deleted focus collections.
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(__file__), 'smoke.blend'))
bpy.ops.wm.open_mainfile(filepath=os.path.join(os.path.dirname(__file__), 'smoke.blend'))
assert [group.name for group in ng.object_path(bpy.context.scene, bpy.data.objects['A'])] == ['Outer', 'Inner']
ng.unregister()
ng.register()
ng.unregister()
print('NESTED GROUPS: ALL SMOKE TESTS PASSED')
