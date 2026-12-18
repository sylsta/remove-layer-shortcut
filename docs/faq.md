# FAQ

## I do not see any button next to my layers

- Check that the plugin is enabled: it must be ticked in the **Installed**
  tab of **Plugins > Manage and Install Plugins…**.
- Check the version of QGIS (**Help > About**): the plugin needs QGIS 3.34
  or later. With an older QGIS, the plugin manager does not offer it.
- If the **Layers** panel is very narrow, widen it: the button is drawn on the
  right of the layer name.

## The button removed nothing

One of the [safeguards](safeguards.md) stopped the removal: the layer is
required by the project, the dialog about unsaved edits was cancelled, a task
is using the layer, or the confirmation was cancelled. In each case, QGIS
says why in a dialog or in the message bar.

## How do I remove layers without being asked each time?

Hold ++shift++ while clicking, or untick **Settings > Options > General >
Project Files > Prompt for confirmation when a layer is to be removed**. See
[Skip the confirmation](usage.md#skip-the-confirmation).

## Can I get a removed layer back?

Not with an *undo*: QGIS cannot undo the removal of a layer. Add the layer
again, or reopen the project without saving it.

## Is the data source deleted?

No. Like the QGIS *Remove Layer* command, the plugin only removes the layer
from the project: the file, the database table or the web service is not
touched. Only the unsaved edits are at stake, and the plugin never loses them
without asking.

## Can the plugin remove several layers or a group at once?

A group, yes: its button removes the group with all its layers and
sub-groups (see [Remove a group](usage.md#remove-a-group)). Several layers
that are not in the same group, no: each button removes its own entry. Select
them in the **Layers** panel and use the QGIS *Remove Layer/Group* command
(<kbd>Ctrl</kbd>+<kbd>D</kbd>), which applies the same safeguards.

## The group button removed the group but one of its layers is still loaded

That layer also appears elsewhere in the layer tree. Like QGIS, the plugin
removes from the project only the layers left without any entry in the
tree.

## Why are some texts in English when QGIS is in another language?

The plugin's own texts exist in English and in French only. The dialogs it
borrows from QGIS (confirmation, unsaved edits, required layers, running
tasks) are translated in every language of QGIS. Translations of the plugin
in other languages are welcome: see [Contributing](contributing.md).

## Does the plugin work with QGIS 4?

Yes. The plugin supports QGIS 3.34 to 4.99, with Qt5 (QGIS 3) and Qt6
(QGIS 4); its tests run in QGIS 3.34, 3.44 and 4.2.

## Where do I report a bug or ask for a feature?

In the
[issue tracker of the GitLab repository](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/issues).
Please give the versions of QGIS and of the plugin, your operating system,
and the steps that lead to the problem.
