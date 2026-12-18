#! python3  # noqa: E265
# SPDX-License-Identifier: GPL-3.0-or-later

"""Check that the texts borrowed from QGIS are translated by QGIS itself.

The dialogs of the plugin reproduce the native "Remove Layer" command of
QGIS with its very source strings: every ``tr_qgis("...")`` call of
``remove_layer_shortcut/core/layer_removal.py`` looks the string up in the
"QgisApp" translation context, i.e. in the translations that QGIS installs.
The plugin's own .ts files do not hold them.

This only works if the string exists, word for word, in the translation file
of QGIS for each supported version. This script downloads the
``i18n/qgis_<language>.ts`` file of the QGIS branches given on the command
line (from raw.githubusercontent.com) and reports, for every borrowed string:

* ``ok``: translated;
* ``UNFINISHED``: present but not (or no longer) translated in QGIS;
* ``MISSING``: absent from QGIS (a typo in the plugin, or a string that QGIS
  changed or does not have in that version).

Usage, from the root of the repository::

    python scripts/check_qgis_translations.py
    python scripts/check_qgis_translations.py --language de \\
        --branch release-3_34 --branch master

The exit code is 1 when a string is missing or unfinished in at least one
branch, 0 otherwise. A MISSING result is expected for "Stop editing" in
release-3_34: point cloud editing (the only user of that string) only exists
since QGIS 3.42.
"""

# -- Imports
import argparse
import ast
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

# -- Variables

# Module whose tr_qgis() calls are checked, and the context they use.
LAYER_REMOVAL = Path("remove_layer_shortcut/core/layer_removal.py")
QGIS_APP_CONTEXT = "QgisApp"
# Branches checked by default: the oldest supported version, the QGIS 3 LTR,
# QGIS 4 and the development branch.
DEFAULT_BRANCHES = ["release-3_34", "release-3_44", "release-4_2", "master"]
TS_URL = "https://raw.githubusercontent.com/qgis/QGIS/{branch}/i18n/qgis_{lang}.ts"


# -- Functions
def borrowed_strings(module: Path) -> list[tuple[str, str | None]]:
    """List the (source text, disambiguation) pairs passed to tr_qgis().

    The module is parsed with ``ast``, not imported: it needs PyQGIS. Only
    calls whose arguments are string literals are kept, which is the case of
    every call of the module (a translation lookup needs literal texts).

    :param module: path of the Python module to scan.
    :return: the pairs, in the order of the module, without duplicates.
    """
    tree = ast.parse(module.read_text(encoding="utf-8"))
    pairs: list[tuple[str, str | None]] = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "tr_qgis"
        ):
            continue
        literals = [
            arg.value
            for arg in node.args[:2]
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
        ]
        if not literals:
            continue
        pair = (literals[0], literals[1] if len(literals) > 1 else None)
        if pair not in pairs:
            pairs.append(pair)
    return pairs


def qgis_messages(ts_text: bytes) -> dict:
    """Index the messages of the QgisApp context of a QGIS .ts file.

    :param ts_text: content of the .ts file.
    :return: the <message> elements, by (source text, comment).
    """
    root = ET.fromstring(ts_text)
    messages = {}
    for context in root.iter("context"):
        if context.findtext("name") != QGIS_APP_CONTEXT:
            continue
        for message in context.iter("message"):
            key = (message.findtext("source"), message.findtext("comment"))
            messages[key] = message
    return messages


def status(message) -> str:
    """Tell whether a QGIS message is translated (ok / UNFINISHED / MISSING)."""
    if message is None:
        return "MISSING"
    translation = message.find("translation")
    if translation is None or translation.get("type") in ("unfinished", "vanished"):
        return "UNFINISHED"
    texts = [form.text for form in translation.findall("numerusform")] or [
        translation.text
    ]
    return "ok" if all(texts) else "UNFINISHED"


# -- Run
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--language", default="fr", help="ISO 639-1 code (fr)")
    parser.add_argument(
        "--branch",
        action="append",
        help="QGIS branch to check, repeatable (default: %s)"
        % ", ".join(DEFAULT_BRANCHES),
    )
    args = parser.parse_args()

    strings = borrowed_strings(LAYER_REMOVAL)
    failures = 0
    for branch in args.branch or DEFAULT_BRANCHES:
        url = TS_URL.format(branch=branch, lang=args.language)
        print(f"== {branch} ({url})")
        with urllib.request.urlopen(url) as response:  # noqa: S310 - fixed host
            messages = qgis_messages(response.read())
        for source, comment in strings:
            result = status(messages.get((source, comment)))
            failures += result != "ok"
            print(f"  {result:10} {source!r}")
    sys.exit(1 if failures else 0)
