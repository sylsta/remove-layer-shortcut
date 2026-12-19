# Remove Layer Shortcut - QGIS Plugin

[![GitLab pipeline](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/badges/main/pipeline.svg)](https://gitlab.huma-num.fr/sthery/remove-layer-shortcut/-/pipelines?ref=main)
[![Documentation](https://readthedocs.org/projects/remove-layer-shortcut/badge/?version=latest)](https://remove-layer-shortcut.readthedocs.io/)
[![plugins.qgis.org](https://img.shields.io/badge/plugins.qgis.org-1.4.0-589632?logo=qgis&logoColor=white)](https://plugins.qgis.org/plugins/remove_layer_shortcut/)
[![QGIS 3.34 → 4.99](https://img.shields.io/badge/QGIS-3.34_%E2%86%92_4.99_(Qt5_%7C_Qt6)-589632?logo=qgis&logoColor=white)](https://qgis.org)
[![License: GPL v3+](https://img.shields.io/badge/license-GPL_v3%2B-blue)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![flake8](https://img.shields.io/badge/linter-flake8-green)](https://flake8.pycqa.org/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit&logoColor=white)](https://github.com/pre-commit/pre-commit)

A very small QGIS plugin that adds a **Remove Layer** button next to each layer
and each group of the **Layers** panel, to remove a layer, or a whole group
with its layers and sub-groups, from the project in one click.

The button applies the same safeguards as the native QGIS *Remove Layer*
command: required layers are protected, unsaved edits are never lost, layers
used by a running task are kept, and QGIS asks for confirmation if it is set to
do so (hold <kbd>Shift</kbd> to skip it).

- Click the button of a selected entry to remove the whole selection.
- Settings (Settings > Options > Remove Layer Shortcut): buttons on layers,
  groups or both, and layer types without a button.
- Compatible with QGIS 3.34 to 4.99 (Qt5 and Qt6).
- Available in English and in French.
- User documentation (English / French): <https://remove-layer-shortcut.readthedocs.io/>

## Repositories

The code is developed on GitLab Huma-Num:
<https://gitlab.huma-num.fr/sthery/remove-layer-shortcut>, where merge requests are
welcome.

<https://github.com/sylsta/remove-layer-shortcut> is a mirror, updated by the
GitLab CI: it publishes the plugin on plugins.qgis.org, and its
[issue tracker](https://github.com/sylsta/remove-layer-shortcut/issues) is where bugs are
reported and features requested. Do not push or open pull requests there.

## Development

The repository follows the structure of the
[Oslandia QGIS plugin template](https://gitlab.com/Oslandia/qgis/template-qgis-plugin):

| Path | Content |
| :--- | :------ |
| `remove_layer_shortcut/` | The plugin, as installed in QGIS (`metadata.txt`, `remove_layer_shortcut_main.py`, `core/`, `gui/`, `resources/`). |
| `tests/unit/` | Tests without QGIS (metadata, changelog). |
| `tests/qgis/` | Tests in QGIS 3.34, 3.44 (Qt5) and 4.2 (Qt6), run by the CI in the official QGIS Docker images. |
| `docs/` | User documentation (MkDocs, English and French), published on Read the Docs. |
| `scripts/` | Development scripts (translation profile, check of the texts translated by QGIS). |
| `requirements/` | Python dependencies of development, tests, documentation and packaging. |

- [CONTRIBUTING.md](CONTRIBUTING.md): set up the development environment, code
  style, tests, translations.
- [PUBLISHING.md](PUBLISHING.md): release a new version.
- [CHANGELOG.md](CHANGELOG.md): changes of each version.
- [ROADMAP.md](ROADMAP.md): what comes next.

## Credits and acknowledgment

This plugin is directly inspired by the
[Attribute Table Shortcut](https://plugins.qgis.org/plugins/attributeshortcut/)
plugin created by Angus McBride and uses most of its code.

## License

Distributed under the terms of the GNU General Public License, version 3 or (at
your option) any later version (SPDX identifier `GPL-3.0-or-later`): see
[LICENSE](LICENSE). Attribute Table Shortcut, on which the plugin is based, is
itself distributed under the GPL version 3.
