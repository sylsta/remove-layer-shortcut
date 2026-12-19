# SPDX-License-Identifier: GPL-3.0-or-later
"""Language of the QGIS user interface, read in one place.

Two parts of the plugin need the language of QGIS:

* ``remove_layer_shortcut_main._install_translator()``, to load the plugin's own
  translation (``resources/i18n/remove_layer_shortcut_<language>.qm``);
* ``gui.dlg_settings.documentation_url()``, to open the French pages of the
  user documentation when QGIS runs in French.

Both used to read the ``locale/userLocale`` setting themselves; they now
call :func:`qgis_language`, so that they can never disagree.

Why ``locale/userLocale``: it is the key of Settings > Options > General >
"User interface translation". At start-up QGIS writes the language it
actually uses back into this key, whether the user overrode it or not
(``src/app/main.cpp``, checked in the release-3_34 and master sources), so
it always holds the language of the QGIS interface. When it is missing (an
environment where QGIS did not start normally, such as some tests), the
system locale (``QLocale().name()``) is used, as in the Oslandia QGIS plugin
template.
"""

from __future__ import annotations

from typing import Any

from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QLocale

# Settings key holding the locale of the QGIS user interface ("fr_FR",
# "en_US", "pt_BR"...).
USER_LOCALE_KEY = "locale/userLocale"


def language_of_locale(locale: Any) -> str:
    """Return the language code of a locale name: its first two letters.

    The plugin ships one translation per language, not per country: "fr_FR",
    "fr_CA" and "fr_BE" all give "fr". The value is first turned into a
    string, because QgsSettings may return another type (None, a QVariant
    converted by PyQt...) for a key written by something else than QGIS.

    :param locale: a locale name such as ``"fr_FR"``, or any value read from
        the settings.
    :return: the lower-case language code, such as ``"fr"``; an empty string
        for an empty or missing value (no translation matches it).
    """
    if locale is None:
        return ""
    return str(locale)[0:2].lower()


def qgis_locale() -> str:
    """Return the locale of the QGIS user interface, such as ``"fr_FR"``.

    :return: the value of ``locale/userLocale``, or the name of the system
        locale when the key is missing.
    """
    return str(QgsSettings().value(USER_LOCALE_KEY, QLocale().name()))


def qgis_language() -> str:
    """Return the language of the QGIS user interface, such as ``"fr"``.

    :return: the first two letters of :func:`qgis_locale`, lower-cased.
    """
    return language_of_locale(qgis_locale())
