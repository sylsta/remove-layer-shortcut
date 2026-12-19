#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Entry point of the Remove Layer Shortcut QGIS plugin.

QGIS imports this package and calls :func:`classFactory` to build the plugin.
Nothing from PyQGIS is imported at module level, so that the package can be
imported without QGIS (unit tests, packaging tools).

/***************************************************************************
 *                                                                         *
 *   This program is free software; you can redistribute it and/or modify  *
 *   it under the terms of the GNU General Public License as published by  *
 *   the Free Software Foundation; either version 3 of the License, or     *
 *   (at your option) any later version.                                   *
 *                                                                         *
 ***************************************************************************/
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qgis.gui import QgisInterface


def classFactory(iface: "QgisInterface"):  # noqa: N802 - name imposed by QGIS
    """Load the plugin class.

    The import is done here, not at the top of the module, because the plugin
    module needs PyQGIS and a running QgsApplication (it loads a theme icon at
    import time).

    :param iface: the QGIS interface instance, the hook through which the
        plugin manipulates the QGIS application at run time.
    :type iface: QgisInterface
    :return: the plugin instance.
    :rtype: RemoveLayerShortcutPlugin
    """
    from remove_layer_shortcut.remove_layer_shortcut_main import (
        RemoveLayerShortcutPlugin,
    )

    return RemoveLayerShortcutPlugin(iface)
