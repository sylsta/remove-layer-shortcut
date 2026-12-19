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

## 1.4.0 - 2026-12-19

- Added: a "Remove group" button on every group, which removes the group with all its layers.
- Added: a click on the button of a selected entry removes the whole selection, like the native command (can be turned off).
- Added: a settings page (Settings > Options > Remove Layer Shortcut) to choose which rows get a button.
- Added: French translation of the plugin.
- Added: English/French user documentation on Read the Docs, reached from Plugins > Remove Layer Shortcut > Help.
- Fixed: the button applies the safeguards of the native "Remove Layer" command: required layers, unsaved edits, running tasks and the confirmation dialog.
- Fixed: removing a layer in edit mode failed in the "automatic transaction groups" mode. Unsaved edits are now always asked about (a deliberate difference with QGIS, see the FAQ).
- Fixed: the tooltip of the button was never translated.
- Changed: the button removes the clicked entry only; a layer with another entry in the tree stays in the project.
- Changed: QGIS 3.34 is now the minimum version; QGIS 4 (Qt6) is supported.
- Changed: the plugin is distributed under the GNU GPL version 3 or later.
- Changed: bugs are reported on the GitHub issue tracker.
- Changed: the version has three numbers (1.4.0).

## 1.3 - 2026-04-23

- Fix code according to flake8

## 1.2 - 2026-03-05

- Typo

## 1.1 - 2025-11-06

- Code cleaning and refactoring
- Add metadata in French

## 1.0 - 2025-11-03

- First public release
