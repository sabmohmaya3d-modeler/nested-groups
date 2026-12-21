"""Picker integration test: Blender 5.1 --factory-startup --python this_file.

Uses the real viewport picker and operator input path with synthetic event data.
Does not verify physical mouse dispatch through Blender's keymaps.
"""
import os
import sys
import traceback
from types import SimpleNamespace
from mathutils import Quaternion, Vector
import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nested_groups as ng

ng.register()
window = bpy.context.window
area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
region = next(r for r in area.regions if r.type == 'WINDOW')
state = {'step': 0}


def selected():
    return {o.name for o in bpy.context.selected_objects}


def click(ctrl=False, shift=False, double=False):
    pos = location_3d_to_region_2d(region, area.spaces.active.region_3d, Vector((-3, 0, 0)))
    x, y = int(region.x + pos.x), int(region.y + pos.y)
    operator = SimpleNamespace(individual=ctrl, extend=shift, drill=double,
                               report=lambda *args: print(args))
    event = SimpleNamespace(alt=False, mouse_region_x=int(pos.x), mouse_region_y=int(pos.y))
    with bpy.context.temp_override(window=window, area=area, region=region):
        assert ng.NG_OT_select.invoke(operator, bpy.context, event) == {'FINISHED'}


def run():
    try:
        step = state['step']
        if step == 0:
            with bpy.context.temp_override(window=window, area=area, region=region):
                bpy.ops.object.select_all(action='SELECT')
                bpy.ops.object.delete(use_global=False)
                for i, name in enumerate('ABCD'):
                    bpy.ops.mesh.primitive_cube_add(size=1.4, location=(-3 + i * 2, 0, 0))
                    bpy.context.object.name = name
                for names, group in [('AB', 'Inner'), ('ABC', 'Middle'), ('ABCD', 'Outer')]:
                    for obj in bpy.context.scene.objects:
                        obj.select_set(obj.name in names)
                    bpy.ops.nested_groups.create(name=group)
                bpy.ops.object.select_all(action='DESELECT')
                view = area.spaces.active.region_3d
                view.view_rotation = Quaternion((1, 0, 0, 0))
                view.view_perspective = 'ORTHO'
                view.view_distance = 15
                view.view_location = (0, 0, 0)
                bpy.ops.wm.tool_set_by_id(name='builtin.select_box')
        elif step == 1:
            click()
        elif step == 2:
            assert selected() == set('ABCD'), ('single click', selected())
            # A double-click advances exactly one level.
            click(double=True)
        elif step == 3:
            assert selected() == set('ABC'), ('double click', selected())
            assert bpy.context.window_manager.ng_scope.name == 'Outer'
            click(double=True)
        elif step == 4:
            assert selected() == set('AB'), ('second double click', selected())
            click(double=True)
        elif step == 5:
            assert selected() == {'A'}, ('third double click', selected())
            bpy.context.window_manager.ng_scope = None
            click(ctrl=True)
        elif step == 6:
            assert selected() == {'A'}, ('ctrl click', selected())
            click()
        elif step == 7:
            assert selected() == set('ABCD'), ('return to root', selected())
            click(shift=True)
        elif step == 8:
            assert not selected(), ('shift toggle off', selected())
            print('NESTED GROUPS: VIEWPORT PICKER TESTS PASSED', flush=True)
            bpy.ops.wm.quit_blender()
            return None
        state['step'] += 1
        return 1.0
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(run, first_interval=2.0)
