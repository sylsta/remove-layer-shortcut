# Usage

## The button

Once the plugin is enabled, every layer of the **Layers** panel shows a small
*Remove layer* button on the right of its name. It has the icon of the QGIS
*Remove Layer* command (taken from the current QGIS theme) and the tooltip
*Remove layer*.

The button is added to every kind of layer (vector, raster, mesh, point
cloud, vector tiles, annotation…), to layers already in the project when the
plugin starts, and to every layer added later. It follows the layer when the
layer is moved in the tree, put in a group or taken out of it.

Every group, at any depth, shows the same button, with the tooltip *Remove
group*. It is added to the groups already in the project, to new groups, and
follows a group moved in the tree.

The [settings](settings.md) can keep the buttons on layers only or on groups
only, and remove them from some types of layers.

Other plugins and QGIS itself may show indicators at the same place (for
instance the pencil of a layer in edit mode, or the filter of a filtered
layer): the button simply sits next to them.

## Remove a layer

1. Click the button of the layer.
2. Answer the questions that QGIS would ask for the same layer, if any (see
   below). Most of the time there is only the confirmation.
3. The layer disappears from the **Layers** panel and from the project, and
   the status bar shows *1 legend entries removed.*

The button removes the entry that was clicked. If the same layer appears
several times in the layer tree, its other entries stay, and so does the
layer, exactly as with the QGIS command.

## Remove a group

1. Click the button of the group.
2. Answer the questions that QGIS would ask for the same group, if any.
3. The group disappears with all its layers and sub-groups, and the status
   bar shows *1 legend entries removed.*

The checks run on every layer of the group, sub-groups included, before
anything is removed: if one layer cannot be removed (required, unsaved edits
kept with **Cancel**, running task), the whole group stays. A layer that also
appears outside the group stays in the project, shown by its other entry. An
empty group is removed without confirmation, as in QGIS.

## Remove the selection

Select several layers or groups in the **Layers** panel (with
<kbd>Ctrl</kbd>+click or ++shift+++click), then click the button of **one of
the selected entries**: all the selected entries are removed together, as
with the QGIS *Remove Layer/Group* command (<kbd>Ctrl</kbd>+<kbd>D</kbd>).

- The confirmation is asked once for all of them (*Remove 3 legend
  entries?*).
- The checks run on every layer of the selection, including the layers of
  the selected groups, before anything is removed: if one of them stops the
  removal, every selected entry stays, and the selection is selected again.
- A layer selected together with its own group goes with the group.

Clicking the button of an entry that is **not** selected removes that entry
only, and leaves the selection alone. To have every button remove its own
entry only, untick **A click on the button of a selected entry removes the
whole selection** in the [settings](settings.md#selection).

## Skip the confirmation

By default QGIS asks *Remove 1 legend entries?* before removing a layer.
There are two ways to skip this question, exactly as with the QGIS command:

- hold ++shift++ while clicking the button: the layer is removed without
  question this time only;
- untick **Settings > Options > General > Project Files > Prompt for
  confirmation when a layer is to be removed**: QGIS, and the plugin, never
  ask again.

The other safeguards still apply in both cases: a required layer is never
removed, and unsaved edits are never lost.

## What may stop a removal

Before removing the layer or the group, the plugin applies the same checks as the native
QGIS command, in the same order:

1. a layer marked as *required* by the project cannot be removed;
2. if the layer is being edited and has unsaved changes, QGIS asks whether
   to save or discard them, or to cancel the removal;
3. a layer used by a running task (export, processing algorithm…) cannot be
   removed;
4. QGIS asks for confirmation, unless it was told not to (see above).

For a group, the checks apply to each of its layers. When one of them stops
the removal, the layer, or the whole group, stays in the project, with its
edits. [Safeguards](safeguards.md) describes each of them, with the dialogs
you may see.

## Undo

QGIS cannot undo the removal of a layer, with the plugin as with its own
command. To get a removed layer back, add it again (from the **Browser**
panel, or with **Layer > Add Layer**), or reopen the project without saving
it.
