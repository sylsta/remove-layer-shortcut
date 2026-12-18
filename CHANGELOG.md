# CHANGELOG

All notable changes to this plugin are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and
this project adheres to [Semantic Versioning](https://semver.org/).

<!--
How to write this file (see also PUBLISHING.md):

* one "## X.Y.Z - YYYY-MM-DD" heading per release, newest first, followed
  by a flat list of "- " items: qgis-plugin-ci reads these sections to fill
  the "changelog" key of metadata.txt in the zip (3 latest releases) and the
  release notes. A "###" sub-heading would cut a section short, so the kind
  of change is written at the start of the item instead ("Fixed:", "Added:",
  "Changed:", "Removed:");
* pending changes go under "## Unreleased", renamed to the version when the
  release is prepared;
* the first releases had two-part versions (1.0 to 1.3):
  qgis-plugin-ci only recognises X.Y.Z headings, so they are kept for the
  history but never copied into metadata.txt.
-->

## Unreleased

- Added: French translation of the plugin's own strings (resources/i18n/remove_layer_shortcut_fr.ts and .qm), loaded for every French locale of QGIS; French tags in metadata.txt.
- Fixed: the tooltip of the button was never translated: it was borrowed from a QGIS string that does not exist in the QGIS translations, and looked up before the plugin's translator was installed. It is now a string of the plugin ("Remove layer" / "Supprimer la couche"), translated when the button is created.
- Changed: the plugin is distributed under the GNU GPL version 3 or later (GPL-3.0-or-later), stated in every source file, metadata.txt, the README and the documentation; the source headers said "version 2 or later" while LICENSE held the GPL version 3, and Attribute Table Shortcut, on which the plugin is based, is GPL version 3.
- Fixed: the remove button now applies the same safeguards as the native QGIS "Remove Layer" command (QgisApp::removeLayer, QGIS 3.34 to 4.x): a layer marked as required by the project is refused; a layer in edit mode with unsaved changes asks to save or discard them, and Cancel keeps the layer and its edits (mesh and point cloud layers included); a layer used by a running task is refused; the "Remove legend entries?" confirmation is asked when QGIS is set to ask (qgis/askToDeleteLayers), unless Shift is held down.
- Changed: the dialogs reuse the QGIS texts and their translations.
- Changed: qgisMinimumVersion raised to 3.34, the oldest version tested by the CI (the safeguards use APIs added in QGIS 3.26).
- Changed: the repository follows the structure of the [Oslandia QGIS plugin template](https://gitlab.com/Oslandia/qgis/template-qgis-plugin) (package layout, tooling, CI, packaging with qgis-plugin-ci).
- Added: English/French user documentation (MkDocs) on Read the Docs: installation, usage, safeguards with the dialogs of each check, FAQ, changelog and contributing; built with "mkdocs build --strict" by Read the Docs and by a "docs" job in the GitLab CI.
- Added: unit tests, and QGIS tests run in QGIS 3.34, 3.44 (Qt5) and 4.2 (Qt6) by the GitLab CI.

## 1.3 - 2026-04-23

- Fix code according to flake8

## 1.2 - 2026-03-05

- Typo

## 1.1 - 2025-11-06

- Code cleaning and refactoring
- Add metadata in French

## 1.0 - 2025-11-03

- First public release
