# FAQ

## I do not see any button next to my layers

- Check that the plugin is enabled: it must be ticked in the **Installed**
  tab of **Plugins > Manage and Install Plugins…**.
- Check the version of QGIS (**Help > About**): the plugin needs QGIS 3.34
  or later. With an older QGIS, the plugin manager does not offer it.
- If the **Layers** panel is very narrow, widen it: the button is drawn on the
  right of the layer name.
- Check the [settings](settings.md): the buttons may be kept on groups only,
  or removed from some types of layers.

## The button removed nothing

One of the [safeguards](safeguards.md) stopped the removal: the layer is
required by the project, the dialog about unsaved edits was cancelled, a task
is using the layer, or the confirmation was cancelled. In each case, QGIS
says why in a dialog or in the message bar.

## How do I remove layers without being asked each time?

Hold ++shift++ while clicking, or untick **Settings > Options > General >
Project Files > Prompt for confirmation when a layer is to be removed**. See
[Skip the confirmation](usage.md#skip-the-confirmation).

## Why does the plugin ask about my edits when QGIS does not?

Only in a project set to **Automatic Transaction Groups**
(**Project > Properties… > Data Sources > Transaction mode**). In this mode,
the QGIS *Remove Layer* command removes a modified layer that belongs to no
transaction group (memory layer, shapefile, CSV…) without asking, and its
edits are lost. The plugin deliberately asks *Save / Discard / Cancel*
instead (see [Transaction groups](safeguards.md#transaction-groups)).

## Can I get a removed layer back?

Not with an *undo*: QGIS cannot undo the removal of a layer. Add the layer
again, or reopen the project without saving it.

## Is the data source deleted?

No. Like the QGIS *Remove Layer* command, the plugin only removes the layer
from the project: the file, the database table or the web service is not
touched. Only the unsaved edits are at stake, and the plugin never loses them
without asking.

## Can the plugin remove several layers or a group at once?

Yes. The button of a group removes the group with all its layers and
sub-groups (see [Remove a group](usage.md#remove-a-group)). To remove
several layers or groups, select them in the **Layers** panel, then click
the button of one of them: the whole selection is removed, with the same
safeguards (see [Remove the selection](usage.md#remove-the-selection)).

## I clicked the button of one layer and several layers were removed

The layer was part of a selection of several entries: the button then
removes the whole selection, as the QGIS *Remove Layer/Group* command does.
To remove only that layer, click it first (it becomes the only selected
entry), or untick **A click on the button of a selected entry removes the
whole selection** in the [settings](settings.md#selection).

## Can I hide the buttons of the groups, or of some layers?

Yes, in the [settings](settings.md): buttons on layers and groups, on layers
only or on groups only, and the types of layers without a button.

## The group button removed the group but one of its layers is still loaded

That layer also appears elsewhere in the layer tree. Like QGIS, the plugin
removes from the project only the layers left without any entry in the
tree.

## Why are some texts in English when QGIS is in another language?

The plugin's own texts exist in English, French, Portuguese, Spanish,
Italian, Chinese (simplified), Arabic and Russian; in any other language they
are shown in English. The dialogs it
borrows from QGIS (confirmation, unsaved edits, required layers, running
tasks) are translated in every language of QGIS. Translations of the plugin
in other languages are welcome: see [Contributing](contributing.md).

## Does the plugin work with QGIS 4?

Yes. The plugin supports QGIS 3.34 to 4.99, with Qt5 (QGIS 3) and Qt6
(QGIS 4); its tests run in QGIS 3.34, 3.44 and 4.2.

## Where do I report a bug or ask for a feature?

In the
[issue tracker of the GitHub repository](https://github.com/sylsta/remove-layer-shortcut/issues).
Please give the versions of QGIS and of the plugin, your operating system,
and the steps that lead to the problem.
