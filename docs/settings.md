# Settings

The plugin has its own page in the QGIS options. Open it with
**Plugins > Remove Layer Shortcut > Settings**, or with **Settings >
Options…** and the **Remove Layer Shortcut** page in the list on the left.

The settings are saved in your QGIS user profile when you close the
**Options** dialog with **OK**, and apply at once: the buttons appear or
disappear in the **Layers** panel without restarting QGIS. **Cancel** keeps
the previous settings.

## Remove buttons in the layers panel

Choose which entries of the **Layers** panel show a button:

- **On layers and groups** (default): every layer and every group;
- **On layers only**: the groups have no button;
- **On groups only**: the layers have no button.

## Layer types without a button

Tick the types of layers that should not show a button: vector, raster,
mesh, vector tile, point cloud, tiled scene, annotation and plugin layers.
None is ticked by default. This part is greyed out when only the groups have
a button.

A layer of an excluded type only loses its own button. It is still removed
with its group, or with the selection (see below), with the same
[safeguards](safeguards.md) as every other layer, exactly as with the QGIS
*Remove Layer/Group* command.

## Selection

**A click on the button of a selected entry removes the whole selection**
(ticked by default): when you click the button of a layer or of a group that
is part of a selection of several entries in the **Layers** panel, all the
selected entries are removed, as the QGIS *Remove Layer/Group* command
(<kbd>Ctrl</kbd>+<kbd>D</kbd>) does. See
[Remove the selection](usage.md#remove-the-selection).

Untick it to have each button remove its own entry only, whatever the
selection.

## Help and default settings

- **Help** opens this documentation, in French when QGIS runs in French.
- **Reset to default settings** puts the default values back in the page;
  they are saved when you click **OK**.

**Plugins > Remove Layer Shortcut > Help** also opens this documentation.
