# Safeguards

A click on the button does not simply delete the layer: it runs the very
checks of the native QGIS *Remove Layer* command (`QgisApp::removeLayer()` in
the QGIS sources), in the same order, with the same dialogs and the same
texts. The first check that refuses stops everything: the layer stays in the
project, untouched.

The dialogs are the dialogs of QGIS: they are shown in the language of QGIS,
with the translations that QGIS itself provides.

## Groups

The button of a group runs the same checks as QGIS does when a group is
selected and removed with its own command: every check applies to **every
layer of the group**, sub-groups included, each layer once (even if it
appears several times in the group), in the order of the layer tree.

- A single required layer refuses the whole removal; the warning lists all
  the required layers of the group.
- Each layer with unsaved edits gets its own question. **Cancel** on any of
  them keeps the whole group; as in QGIS, the answers already given for the
  previous layers stand (their changes are saved or discarded).
- A task running on any layer of the group refuses the whole removal; the
  warning lists all the tasks.
- The confirmation counts the entries removed, not the layers: removing one
  group asks *Remove 1 legend entries?*, whatever the number of its layers.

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

!!! note "Difference with QGIS"
    In **Automatic Transaction Groups** mode, the QGIS *Remove Layer* command
    only looks at the transaction group of the layer: a modified layer that
    belongs to no group (memory layer, shapefile, CSV…) is removed without any
    question, and its edits are lost. The plugin asks the usual
    *Save / Discard / Cancel* question for such a layer instead, so that no
    edit is ever lost without asking. In every other transaction mode, the
    plugin and QGIS behave the same.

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
with **OK** and **Cancel**. Only **Cancel** (or ++escape++) keeps the layer
or the group.

When the group holds hidden layers (layers flagged as private by a plugin or
a script, which the **Layers** panel does not show) among its direct
children, QGIS adds *The following hidden layers will be removed:* and their
names (ten at most, then *(N more hidden layer(s))*). As in QGIS, the hidden
layers of its sub-groups are not listed.

This question is not asked:

- when ++shift++ is held down during the click;
- when **Settings > Options > General > Project Files > Prompt for
  confirmation when a layer is to be removed** is unticked (this option is
  shared with the QGIS command);
- when the group is empty.

## The removal

When every check has passed, the plugin removes the clicked entry (the layer
or the group) from the layer tree, exactly like QGIS. A group rendered as a
group layer (**Render Layers as a Group**, in the symbology of the group)
loses that group layer too. The project then
removes the layers left without any entry in the tree: a layer that still
has another entry elsewhere stays in the project. The status bar shows
*1 legend entries removed.* and the map is refreshed.

If the entry was removed by something else in the meantime (another plugin,
a script) while a dialog was open, the plugin does nothing more.
