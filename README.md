# Nested Groups for Blender 5.1

An add-on for nested object selection groups, targeting Blender 5.1. Tested with the installed Blender 5.1.1.

## Install

1. In Blender 5.1, open **Edit > Preferences > Get Extensions**.
2. Open the menu in the top right and choose **Install from Disk**.
3. Select `dist/nested_groups-0.1.0-blender-5.1.zip` and enable Nested Groups.
4. In the 3D Viewport, press **N** and open the **Groups** tab.

## Create nested groups

1. Select objects and click **Group Selected**, then enter a name.
2. Select the complete group and additional objects, then use **Group Selected** again to put them inside a new outer group.
3. Repeat to create more levels. Fully selected groups stay intact as children of the new group.
4. To form a subgroup within an existing group, Ctrl-click / Ctrl-Shift-click a subset of its direct members and use **Group Selected**.

For example, group two wheels as `Front Wheels`, then group those wheels and a body as `Car`. Selecting a wheel selects `Car`. Double-clicking it selects `Front Wheels`. Double-clicking again selects the wheel.

Selected objects and complete groups must share the same immediate parent to be grouped. The add-on rejects selections across different hierarchy levels instead of silently moving members out of their groups.

## Selection controls

| Input | Behavior |
| --- | --- |
| Left-click an object | Select its outermost group, or its group at the current drill-down level |
| Double-click | Enter the clicked group and select the next subgroup or object |
| Ctrl-click | Select only the clicked object at any depth |
| Shift-click | Add the whole group, or remove it if all its selectable members are selected |
| Ctrl-Shift-click | Toggle just the clicked object |
| Level Up | Leave the current group and select it as a whole |
| Top Level | Reset drill-down without changing selection |
| Click empty space | Clear selection and return to the top level |

Clicking an object outside the current group starts at the top level of that object's hierarchy. Ctrl-click does not change the drill-down level. **Ungroup** dissolves the group you have entered; at the top level it dissolves the active object's innermost group. Its objects and subgroups remain.

## Scope

- Object Mode, left-mouse selection in the 3D Viewport. Edit Mode and Local View keep native behavior.
- Disable **Group Selection** in the Groups panel to use Blender's normal click selection.
- Groups use tagged collections under `Nested Groups`. Existing collection links and object transforms are preserved. Group data saves in the `.blend` file; drill-down is temporary.
- Hidden, excluded, or selection-locked objects are not forcibly selected.
- Box/lasso selection and Outliner selection remain native; they do not expand groups.
- Linked library data must be made local before grouping.
- Keep one group membership and one group parent per object/group. Manually linking objects into multiple tagged groups in the Outliner creates an ambiguous hierarchy and is unsupported.

## Validation

Run the core integration suite with Blender 5.1:

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --python tests/blender_smoke.py
```

The viewport picker test needs a window (omit `--background`):

```powershell
& 'C:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --factory-startup --python tests/blender_viewport.py
```

Both suites pass in Blender 5.1.1. They cover nesting, selection, drill-down, Ctrl bypass, Shift toggling, level-up, ungrouping, hidden members, persistence and registration. The viewport suite uses Blender's actual picker with synthetic operator event data. Physical mouse/keymap dispatch and interaction with third-party selection tools still need manual validation.

The picker uses Blender's documented [`view3d.select` API](https://docs.blender.org/api/current/bpy.ops.view3d.html#bpy.ops.view3d.select).
