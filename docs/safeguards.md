# Safeguards

A click on the button does not simply delete the layer: it runs the very
checks of the native QGIS *Remove Layer* command (`QgisApp::removeLayer()` in
the QGIS sources), in the same order, with the same dialogs and the same
texts. The first check that refuses stops everything: the layer stays in the
project, untouched.

The dialogs are the dialogs of QGIS: they are shown in the language of QGIS,
with the translations that QGIS itself provides.

## 1. Required layers

A project can protect some of its layers against removal: in
**Project > Properties… > Data Sources**, tick the **Required** column of a
layer.

Clicking the button of such a layer shows a **Required Layers** warning:

> The following layers are marked as required by the project:
>
> *layer name*
>
> Please deselect them (or unmark as required) and retry.

The layer is kept. To remove it anyway, untick **Required** first.

## 2. Layers in edit mode

A layer in edit mode may hold changes that are not saved yet. The plugin
never removes such a layer silently:

- **without unsaved changes**, edit mode is simply left, and the removal goes
  on;
- **with unsaved changes**, QGIS asks in a **Stop Editing** dialog: *Do you
  want to save the changes to layer* …*?*, with three buttons:
    - **Save** writes the changes to the data source, then the removal goes
      on;
    - **Discard** drops the changes, then the removal goes on;
    - **Cancel** (or ++escape++, or closing the dialog) stops the removal:
      the layer stays in edit mode with all its changes.

If saving fails (a constraint is not met, the database refuses the
changes…), the message bar shows *Could not commit changes to layer* …,
with the errors, and the layer is kept with its changes, so that you can fix
them and try again. If discarding fails, the message bar shows *Problems
during roll back* and the layer is kept as well.

### Transaction groups

When the project groups the edits of several layers
(**Project > Properties… > Data Sources > Transaction mode**):

- **Automatic Transaction Groups**: layers of the same database connection
  are saved or discarded together. The question lists every modified layer of
  the group (*Do you want to save the changes to layers* …*?*), and the
  answer applies to all of them;
- **Buffered Transaction Groups**: all the edited layers of the project are
  saved or discarded together, and the question lists all of them.

### Mesh and point cloud layers

The same question is asked for a mesh layer in edit mode (mesh frame editing)
and for a point cloud layer in edit mode (QGIS 3.42 or later). Up to QGIS 4.2,
the native command itself only checks vector layers; the plugin already
applies the behaviour of the QGIS development version, which checks every
editable layer, so that edits are never lost, whatever the QGIS version.

A layer of another editable type (provided by a plugin, for instance) with
unsaved changes is refused, with the message *The layer* … *has unsaved
changes. Save or discard them, then retry.*: the plugin cannot save or discard
edits that it does not know about.

## 3. Running tasks

A layer read by a task of the QGIS task manager (an export, a processing
algorithm run in the background…) cannot be removed while the task runs:
removing it could crash QGIS or corrupt the result. An **Active Tasks**
warning lists the tasks:

> The following tasks are currently running which depend on this layer:
>
> • *task description*
>
> Please cancel these tasks and retry.

Wait for the tasks to finish, or cancel them from the task manager (the
progress bar at the bottom of the QGIS window), then click again.

## 4. Confirmation

Last, QGIS asks **Remove layers and groups**: *Remove 1 legend entries?*,
with **OK** and **Cancel**. Only **Cancel** (or ++escape++) keeps the layer.

This question is not asked:

- when ++shift++ is held down during the click;
- when **Settings > Options > General > Project Files > Prompt for
  confirmation when a layer is to be removed** is unticked (this option is
  shared with the QGIS command).

## The removal

When every check has passed, the plugin removes the entry of the layer from
the layer tree, exactly like QGIS: the project then removes the layer. If the
layer still has other entries in the tree, it is removed from the project
explicitly, since you asked for it. The status bar shows *1 legend entries
removed.* and the map is refreshed.

If the layer was removed by something else in the meantime (another plugin,
a script) while a dialog was open, the plugin does nothing more.
