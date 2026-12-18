# Installation

## Requirements

- QGIS 3.34 or later: QGIS 3 (Qt5) from 3.34, or QGIS 4 (Qt6). The plugin is
  tested by its continuous integration in QGIS 3.34, 3.44 and 4.2.
- No other plugin and no extra Python library.

## From the QGIS plugin manager (recommended)

1. In QGIS, open **Plugins > Manage and Install Plugins…**.
2. In the **All** tab, search for *Remove Layer Shortcut*.
3. Select it and click **Install Plugin**.

The plugin is enabled right away: a button appears next to every layer of the
**Layers** panel (see [Usage](usage.md)). No restart is needed.

QGIS checks for new versions of its plugins at start-up; to update the plugin
by hand, open the **Upgradeable** tab of the same window and click
**Upgrade Plugin**.

## From a ZIP file

Use this method on a computer without access to the QGIS plugin repository,
or to test a version that is not published yet.

1. Download the `remove_layer_shortcut.X.Y.Z.zip` file of the wanted version,
   from the
   [releases of the GitLab repository](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/releases)
   or from the
   [plugin page on plugins.qgis.org](https://plugins.qgis.org/plugins/remove_layer_shortcut/).
2. In QGIS, open **Plugins > Manage and Install Plugins…**, then the
   **Install from ZIP** tab.
3. Select the ZIP file and click **Install Plugin**.

!!! warning
    QGIS warns that installing a plugin from an untrusted source can be a
    security risk. Only install ZIP files that come from the two places above.

## Disable or uninstall

- To **disable** the plugin without removing it, untick it in the
  **Installed** tab of **Plugins > Manage and Install Plugins…**. The buttons
  disappear at once; tick it again to get them back.
- To **uninstall** it, select it in the **Installed** tab and click
  **Uninstall Plugin**.

Neither action changes your projects: the plugin stores nothing in them.

## Language

The plugin follows the language of the QGIS interface (**Settings > Options >
General > User interface translation**). Its own texts exist in English and
in French; the dialogs it borrows from QGIS are shown in every language QGIS
is translated in. After changing the language of QGIS, restart QGIS.
