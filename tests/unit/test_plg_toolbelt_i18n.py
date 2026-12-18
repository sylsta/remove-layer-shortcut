# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit tests of toolbelt/i18n.py, the language of QGIS (no QGIS needed).

The module only needs ``QgsSettings`` (qgis.core) and ``QLocale``
(qgis.PyQt.QtCore). Without QGIS they are replaced by small fakes put in
``sys.modules`` for the duration of each test, and the module is loaded
straight from its file: importing ``remove_layer_shortcut.toolbelt`` would
run its ``__init__.py``, which imports preferences.py and needs more of
PyQGIS. The same functions are tested against the real QGIS settings in
tests/qgis.

Run from the repository root::

    python -m pytest -p no:qgis tests/unit
"""

from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from typing import Any

import pytest

MODULE_FILE = (
    Path(__file__).resolve().parents[2]
    / "remove_layer_shortcut"
    / "toolbelt"
    / "i18n.py"
)

# Locale of the fake system (QLocale().name()).
SYSTEM_LOCALE = "de_DE"


class FakeSettings:
    """Stand-in for QgsSettings: a class-level dictionary of values."""

    values: dict[str, Any] = {}

    def value(self, key: str, default: Any = None, *args: Any) -> Any:
        return self.values.get(key, default)


class FakeLocale:
    """Stand-in for QLocale: the system locale is SYSTEM_LOCALE."""

    def name(self) -> str:
        return SYSTEM_LOCALE


@pytest.fixture
def i18n(monkeypatch) -> types.ModuleType:
    """The toolbelt.i18n module, loaded with the fake PyQGIS modules."""
    qgis = types.ModuleType("qgis")
    core = types.ModuleType("qgis.core")
    core.QgsSettings = FakeSettings  # type: ignore[attr-defined]
    pyqt = types.ModuleType("qgis.PyQt")
    qtcore = types.ModuleType("qgis.PyQt.QtCore")
    qtcore.QLocale = FakeLocale  # type: ignore[attr-defined]
    for name, module in {
        "qgis": qgis,
        "qgis.core": core,
        "qgis.PyQt": pyqt,
        "qgis.PyQt.QtCore": qtcore,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(FakeSettings, "values", {})

    spec = importlib.util.spec_from_file_location("rls_toolbelt_i18n", MODULE_FILE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("locale", "expected"),
    [
        ("fr_FR", "fr"),
        ("fr_CA", "fr"),
        ("fr", "fr"),
        ("en_US", "en"),
        ("pt_BR", "pt"),
        ("FR_fr", "fr"),
        ("", ""),
        (None, ""),
    ],
)
def test_language_of_locale(i18n, locale, expected) -> None:
    """The language is the first two letters of the locale, lower-cased."""
    assert i18n.language_of_locale(locale) == expected


def test_qgis_locale_reads_the_user_locale(i18n) -> None:
    """The locale is the value of locale/userLocale when it is set."""
    FakeSettings.values["locale/userLocale"] = "fr_BE"
    assert i18n.qgis_locale() == "fr_BE"
    assert i18n.qgis_language() == "fr"


def test_qgis_locale_defaults_to_the_system_locale(i18n) -> None:
    """Without locale/userLocale, the system locale is used."""
    assert i18n.qgis_locale() == SYSTEM_LOCALE
    assert i18n.qgis_language() == "de"


def test_qgis_locale_is_always_a_string(i18n) -> None:
    """A value of another type in the settings is turned into a string."""
    FakeSettings.values["locale/userLocale"] = 42
    assert i18n.qgis_locale() == "42"
