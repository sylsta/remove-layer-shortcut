# Usage

Once the plugin is enabled, a *Remove Layer* icon appears next to each layer
of the **Layers** panel. Click it to remove the layer from the project.

Before removing the layer, the plugin applies the same checks as the native
QGIS command:

- a layer marked as *required* (**Project > Properties > Data Sources**)
  cannot be removed;
- if the layer is being edited and has unsaved changes, QGIS asks whether
  to save or discard them, or to cancel the removal;
- a layer used by a running task cannot be removed;
- QGIS asks for confirmation, unless this was disabled in
  **Settings > Options > General**, or the ++shift++ key is held down.
