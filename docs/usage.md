# Usage

## The button

Once the plugin is enabled, every layer of the **Layers** panel shows a small
*Remove layer* button on the right of its name. It has the icon of the QGIS
*Remove Layer* command (taken from the current QGIS theme) and the tooltip
*Remove layer*.

The button is added to every kind of layer (vector, raster, mesh, point
cloud, vector tiles, annotation…), to layers already in the project when the
plugin starts, and to every layer added later. It follows the layer when the
layer is moved in the tree, put in a group or taken out of it. Groups get no
button: to remove a whole group, use the QGIS command.

Other plugins and QGIS itself may show indicators at the same place (for
instance the pencil of a layer in edit mode, or the filter of a filtered
layer): the button simply sits next to them.

## Remove a layer

1. Click the button of the layer.
2. Answer the questions that QGIS would ask for the same layer, if any (see
   below). Most of the time there is only the confirmation.
3. The layer disappears from the **Layers** panel and from the project, and
   the status bar shows *1 legend entries removed.*

If the same layer appears several times in the layer tree, it is removed from
the project, so every entry of it disappears.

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

Before removing the layer, the plugin applies the same checks as the native
QGIS command, in the same order:

1. a layer marked as *required* by the project cannot be removed;
2. if the layer is being edited and has unsaved changes, QGIS asks whether
   to save or discard them, or to cancel the removal;
3. a layer used by a running task (export, processing algorithm…) cannot be
   removed;
4. QGIS asks for confirmation, unless it was told not to (see above).

When one of them stops the removal, the layer stays in the project, with its
edits. [Safeguards](safeguards.md) describes each of them, with the dialogs
you may see.

## Undo

QGIS cannot undo the removal of a layer, with the plugin as with its own
command. To get a removed layer back, add it again (from the **Browser**
panel, or with **Layer > Add Layer**), or reopen the project without saving
it.
