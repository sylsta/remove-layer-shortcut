# Remove Layer Shortcut

**Remove Layer Shortcut** is a small QGIS plugin that adds a *Remove layer*
button next to each layer and each group of the **Layers** panel, so that a
layer, or a whole group with its layers, can be removed from the project in
one click, without opening a menu.

The removal is exactly as safe as the native QGIS *Remove Layer* command
(<kbd>Ctrl</kbd>+<kbd>D</kbd>): required layers are protected, unsaved edits
are never lost, layers used by a running task are kept, and QGIS asks for
confirmation if it is set to do so. See [Safeguards](safeguards.md).

## At a glance

- One button per layer and per group, on the right of its name, with the
  icon of the QGIS *Remove Layer* command.
- Same checks and same dialogs as QGIS, in the language of QGIS.
- Click the button of a selected entry to remove the whole selection.
- Hold ++shift++ while clicking to skip the confirmation, as in QGIS.
- [Settings](settings.md): buttons on layers, groups or both, and layer
  types without a button.
- Compatible with QGIS 3.34 to 4.99 (QGIS 3 with Qt5, QGIS 4 with Qt6),
  on Windows, macOS and Linux.
- Available in English and in French.

## Where to go next

| I want to…                                   | Read                              |
| :------------------------------------------- | :-------------------------------- |
| install, update or uninstall the plugin      | [Installation](installation.md)   |
| learn how to use the button                  | [Usage](usage.md)                 |
| know what is checked before a removal        | [Safeguards](safeguards.md)       |
| choose where the buttons are shown           | [Settings](settings.md)           |
| find an answer to a common question          | [FAQ](faq.md)                     |
| see what changed in each version             | [Changelog](changelog.md)         |
| report a bug, translate or improve the code  | [Contributing](contributing.md)   |

## Credits

This plugin is directly inspired by the
[Attribute Table Shortcut](https://plugins.qgis.org/plugins/attributeshortcut/)
plugin created by Angus McBride, and uses most of its code.

It is developed by Sylvain Théry (CNRS, UMR 5281 ART-Dev).

## License

Remove Layer Shortcut is free software, distributed under the terms of the
[GNU General Public License](https://www.gnu.org/licenses/gpl-3.0.html),
version 3 or (at your option) any later version.
