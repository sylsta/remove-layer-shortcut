# Roadmap

What is planned for Remove Layer Shortcut, in order. Done items move to
[CHANGELOG.md](CHANGELOG.md) when they are released.

## Done (unreleased)

- Native QGIS safeguards when removing a layer (required layers, unsaved
  edits, running tasks, confirmation).
- GitLab CI: git hooks, unit tests, QGIS tests in 3.34, 3.44 (Qt5) and 4.2
  (Qt6), strict documentation build, packaging and release on tags, mirror to
  GitHub.
- Repository structure of the
  [Oslandia QGIS plugin template](https://gitlab.com/Oslandia/qgis/template-qgis-plugin):
  package layout, tooling, packaging with qgis-plugin-ci, publication on
  plugins.qgis.org from the GitHub mirror.
- Internationalisation: French, Portuguese, Spanish, Italian, Chinese
  (simplified), Arabic and Russian translations of the plugin's own strings
  (`.ts` and `.qm`), checked by unit and QGIS tests; the texts borrowed from
  QGIS are checked against the QGIS 3.34, 3.44, 4.2 and master translations
  (`scripts/check_qgis_translations.py`).
- User documentation in English and French on Read the Docs: home,
  installation, usage, safeguards, FAQ, changelog (included from
  `CHANGELOG.md`) and contributing; the development details stay in
  `CONTRIBUTING.md` and `PUBLISHING.md`, linked from the documentation.
- License: GPL version 3 or later everywhere (source headers, `LICENSE`,
  `metadata.txt`, README badge, documentation).
- Removal of groups: a button on every group, with the safeguards of the
  native command applied to every layer of the group.
- Links of `metadata.txt`: documentation on Read the Docs, GitHub repository
  and GitHub issue tracker; version `1.4.0` (three numbers).
- Settings page (Settings > Options): buttons on layers, groups or both,
  layer types without a button, removal of the whole selection.
- Removal of the whole selection from the button of a selected entry.
- Documentation of the settings and of the removal of the selection (EN/FR).

## Next

1. **Release 1.4.0**, the first release with a three-part version:
   `metadata.txt` and the README badge already hold `1.4.0`; follow
   [PUBLISHING.md](PUBLISHING.md) to date the CHANGELOG section and push the
   `1.4.0` tag.

## Later

- Watch the QGIS API (3.40/3.44 LTR and QGIS 4) for changes in layer removal
  and in the layer tree, and follow them (for instance, `QgisApp::removeLayer`
  handling mesh and point cloud edits, already applied by the plugin).
- Raise the test coverage of `core/layer_removal.py` (transaction groups, mesh
  and point cloud layers in edit mode).
- Consider the Qt6 compatibility checker of the Oslandia template
  (`pyqgis4-checker` image) as an extra lint job, in addition to the QGIS 4.2
  tests.
