# SPDX-License-Identifier: GPL-3.0-or-later
"""Unit tests of the translations of the plugin (no QGIS needed).

The plugin shows two kinds of texts (see remove_layer_shortcut_main._install_translator):

* its own strings, in the "RemoveLayerShortcut" translation context,
  translated by resources/i18n/remove_layer_shortcut_<lang>.ts, compiled by
  hand into the .qm file that the plugin loads;
* the texts of the native "Remove Layer" command of QGIS, translated by QGIS
  itself (see scripts/check_qgis_translations.py).

These tests check the first kind: every string of the plugin is in the .ts
file of every language, translated, with its placeholders, and the
committed .qm file is up to date with the .ts file.

Run from the repository root::

    python -m pytest -p no:qgis tests/unit
"""

from __future__ import annotations

import ast
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO_DIR = Path(__file__).resolve().parents[2]
PLUGIN_DIR = REPO_DIR / "remove_layer_shortcut"
I18N_DIR = PLUGIN_DIR / "resources" / "i18n"
PRO_FILE = I18N_DIR / "plugin_translation.pro"

# Translation context of every string of the plugin.
PLUGIN_CONTEXT = "RemoveLayerShortcut"
# Languages the plugin is translated in (same list as LANGUAGES in
# scripts/generate_translation_profile.py).
LANGUAGES = ["fr", "pt", "es", "it", "zh", "ar", "ru"]


def form_strings() -> set[str]:
    """Collect the translatable texts of the Qt Designer forms of the plugin.

    The code generated from a form (``setupUi()``) translates its texts in
    the context named after the form's class: the forms of the plugin are
    all named "RemoveLayerShortcut", so that their texts share the plugin's
    context (checked by :func:`test_forms_use_the_plugin_context`). A
    ``<string notr="true">`` is not translated (pylupdate skips it).
    """
    texts: set[str] = set()
    for form in PLUGIN_DIR.rglob("*.ui"):
        for string in ET.parse(form).getroot().iter("string"):
            if string.get("notr") != "true" and string.text:
                texts.add(string.text)
    return texts


def plugin_strings() -> set[str]:
    """Collect the source texts of the plugin: code and forms.

    In the code, only the QCoreApplication.translate() calls in the plugin's
    own context are kept: the calls with another context (tr_qgis() and its
    "QgisApp" context) are translated by QGIS. The modules are parsed with
    ``ast``, not imported (they need PyQGIS). The texts of the forms are
    added (:func:`form_strings`).
    """
    texts: set[str] = form_strings()
    for module in PLUGIN_DIR.rglob("*.py"):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "translate"
                and len(node.args) >= 2
                and isinstance(node.args[0], ast.Constant)
                and node.args[0].value == PLUGIN_CONTEXT
                and isinstance(node.args[1], ast.Constant)
            ):
                texts.add(node.args[1].value)
    return texts


def ts_messages(language: str) -> dict[str, ET.Element]:
    """The messages of the plugin's context in the .ts file of ``language``."""
    root = ET.parse(I18N_DIR / f"remove_layer_shortcut_{language}.ts").getroot()
    messages: dict[str, ET.Element] = {}
    for context in root.iter("context"):
        if context.findtext("name") == PLUGIN_CONTEXT:
            for message in context.iter("message"):
                messages[message.findtext("source") or ""] = message
    return messages


def test_plugin_has_strings() -> None:
    """The scan finds the plugin's strings (guards the scan itself)."""
    assert "Remove layer" in plugin_strings()


def test_forms_use_the_plugin_context() -> None:
    """Every form is named after the plugin's translation context.

    The generated ``setupUi()`` translates the texts of a form in the
    context named after its ``<class>``: another name would put them in a
    context that the other tests do not check.
    """
    forms = list(PLUGIN_DIR.rglob("*.ui"))
    assert forms, "the settings form is missing"
    for form in forms:
        assert ET.parse(form).getroot().findtext("class") == PLUGIN_CONTEXT, form


def test_profile_lists_every_form() -> None:
    """plugin_translation.pro lists every Qt Designer form (FORMS).

    Run scripts/generate_translation_profile.py after adding a form.
    """
    profile = PRO_FILE.read_text(encoding="utf-8")
    for form in PLUGIN_DIR.rglob("*.ui"):
        relative = form.relative_to(PLUGIN_DIR).as_posix()
        assert f"../../{relative}" in profile, f"{relative} missing from {PRO_FILE}"


def test_profile_lists_every_module() -> None:
    """plugin_translation.pro lists every module that may hold a string.

    Otherwise pylupdate5 would not extract the strings of a new module: run
    scripts/generate_translation_profile.py after adding a module.
    """
    profile = PRO_FILE.read_text(encoding="utf-8")
    for module in PLUGIN_DIR.rglob("*.py"):
        if module.name.startswith("__"):
            continue
        relative = module.relative_to(PLUGIN_DIR).as_posix()
        assert f"../../{relative}" in profile, f"{relative} missing from {PRO_FILE}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_string_is_translated(language: str) -> None:
    """Each string of the code is in the .ts file, finished, and vice versa."""
    messages = ts_messages(language)
    code_strings = plugin_strings()

    missing = code_strings - set(messages)
    assert not missing, f"run pylupdate5, strings missing from .ts: {missing}"
    stale = set(messages) - code_strings
    assert not stale, f"run pylupdate5 -noobsolete, strings no longer used: {stale}"

    for source, message in messages.items():
        translation = message.find("translation")
        assert translation is not None and translation.text, f"untranslated {source!r}"
        assert translation.get("type") is None, f"unfinished {source!r}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_are_kept(language: str) -> None:
    """A translation keeps the placeholders of its source ({} or %1...).

    A lost "{}" would hide the layer name; an extra one would make
    str.format() raise an IndexError in the middle of a removal.
    """
    placeholder = re.compile(r"\{[^}]*\}|%\d|%n")
    for source, message in ts_messages(language).items():
        translation = message.findtext("translation") or ""
        assert sorted(placeholder.findall(source)) == sorted(
            placeholder.findall(translation)
        ), f"placeholders differ in {source!r}"


@pytest.mark.parametrize("language", LANGUAGES)
def test_qm_file_is_up_to_date(language: str) -> None:
    """The committed .qm file holds every translation of the .ts file.

    A .qm file stores the translations as UTF-16 big-endian strings: each
    finished translation of the .ts must be found in it. This catches a .ts
    file edited without running lrelease afterwards.
    """
    qm_file = I18N_DIR / f"remove_layer_shortcut_{language}.qm"
    assert qm_file.is_file(), f"run lrelease: {qm_file.name} is missing"
    qm_bytes = qm_file.read_bytes()
    # Magic number of the Qt .qm format (QTranslator).
    assert qm_bytes.startswith(bytes.fromhex("3cb86418caef9c95cd211cbf60a1bddd"))
    for source, message in ts_messages(language).items():
        translation = message.findtext("translation") or ""
        compiled = translation.encode("utf-16-be") in qm_bytes
        assert compiled, f"run lrelease: {source!r} is outdated in {qm_file.name}"
