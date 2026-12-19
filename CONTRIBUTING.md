# Contributing Guidelines

First off, thanks for considering to contribute to this project!

These are mostly guidelines, not rules. Use your best judgment, and feel free
to propose changes to this document in a merge request.

## Where to contribute

The code is developed on GitLab Huma-Num:
<https://gitlab.huma-num.fr/sthery/remove-layer-shortcut>. Open merge requests
there.

The GitHub repository (<https://github.com/sylsta/remove-layer-shortcut>) is a
mirror, overwritten by the GitLab CI at every push to `main`: anything pushed
directly to GitHub is lost, so do not open pull requests there. Its
[issue tracker](https://github.com/sylsta/remove-layer-shortcut/issues) is, however, the
place for bug reports and feature requests: it is the tracker linked from
plugins.qgis.org and from the QGIS plugin manager (`tracker` in
`metadata.txt`). The bug report template is in
`.github/ISSUE_TEMPLATE/BUG_REPORT.md`.

## Supported versions

The plugin supports **QGIS 3.34 to 4.99**, that is both Qt5 (QGIS 3) and Qt6
(QGIS 4). Every change must work in both:

- import Qt through `qgis.PyQt` only, never `PyQt5` / `PyQt6` directly (the
  flake8-qgis rules of the git hooks catch it);
- use the scoped names of the Qt and QGIS enums
  (`Qt.KeyboardModifier.ShiftModifier`, `QMessageBox.StandardButton.Ok`,
  `Qgis.MessageLevel.Warning`...): PyQt6 has no unscoped ones;
- check how QGIS behaves in its **source code** (branches `release-3_34`,
  `release-3_44`, `release-4_x` and `master` of
  <https://github.com/qgis/QGIS>), not from memory, and say in the code
  comments which sources were read.

## Development environment

> Typical commands on Linux. QGIS must be installed: the tests and the IDE need
> its Python bindings (PyQGIS).

1. Create a virtual environment that sees PyQGIS, with
   [qgis-venv-creator](https://pypi.org/project/qgis-venv-creator/):

    ```sh
    python3 -m pip install --user qgis-venv-creator
    create-qgis-venv --venv-name .venv
    . .venv/bin/activate
    ```

1. Install the development and test dependencies:

    ```sh
    python -m pip install -U -r requirements/development.txt
    python -m pip install -U -r requirements/testing.txt
    ```

1. Install the git hooks (see below):

    ```sh
    pre-commit install
    ```

1. Make QGIS load the plugin from the repository, for instance by setting the
   `QGIS_PLUGINPATH` environment variable to the root of the repository in
   *Settings > Options > System > Environment*, or by linking the
   `remove_layer_shortcut/` folder into the `python/plugins/` folder of your
   QGIS profile. Then enable the plugin in the plugin manager.

The `.vscode/` folder holds the recommended extensions, settings, tasks and a
`QGIS debugpy` launch configuration for Visual Studio Code.

## Git hooks

We use git hooks through [pre-commit](https://pre-commit.com/) to enforce and
automatically check some "rules". Please install them (`pre-commit install`)
before to push any commit.

See the relevant configuration file: `.pre-commit-config.yaml`. The GitLab CI
runs the same hooks on every file (`pre-commit run --all-files`): a commit that
does not pass them fails the pipeline and is never mirrored nor published.

## Type checking

The modules without user interface, `remove_layer_shortcut/core/` and
`remove_layer_shortcut/toolbelt/`, are checked with
[mypy](https://mypy-lang.org/) (configuration: `[mypy]` in `setup.cfg`). The
types of PyQGIS come from [qgis-stubs](https://pypi.org/project/qgis-stubs/)
(PEP 561 stubs of `qgis.core`, `qgis.gui`, `qgis.utils`...); `qgis.PyQt`,
which they do not cover, is left untyped. Run it with pre-commit, which
installs mypy and the stubs at the pinned versions:

```sh
pre-commit run --hook-stage manual mypy --all-files
```

The hook is in the manual stage: it does not run on `git commit`. The GitLab
job `lint:mypy` runs it on every push and is allowed to fail for now: a type
error shows a warning on the pipeline but does not block the mirror to
GitHub. Please keep it green: fix the error, or, when the stubs are wrong (they
type every returned pointer as `Optional`, for instance), use a `cast()` or a
targeted `# type: ignore[code]` with a comment that explains why.

## Code Style

Make sure your code *roughly* follows
[PEP-8](https://www.python.org/dev/peps/pep-0008/) and keeps things consistent
with the rest of the code:

- comments and docstrings: in English, and **verbose**. Explain *why* the code
  does what it does, which QGIS behaviour it reproduces, and where in the QGIS
  sources that behaviour was checked;
- docstrings:
  [sphinx-style](https://sphinx-rtd-tutorial.readthedocs.io/en/latest/docstrings.html#the-sphinx-docstring-format);
- formatting: [black](https://black.readthedocs.io/) (88 columns) is used to
  automatically format the code without debate;
- sorted imports: [isort](https://pycqa.github.io/isort/) (profile black);
- static analysis: [flake8](https://flake8.pycqa.org/en/latest/) with
  [flake8-qgis](https://github.com/GispoCoding/flake8-qgis), and
  [ruff](https://docs.astral.sh/ruff/) (rules in `pyproject.toml`).
- license: every Python file starts with the line
  `# SPDX-License-Identifier: GPL-3.0-or-later` (after the shebang line, if
  any). The plugin is distributed under the GNU GPL version 3 or later, and
  a unit test checks that no file is left without this line.

The configuration of these tools is in `setup.cfg` (flake8, isort, pytest,
coverage, qgis-plugin-ci) and `pyproject.toml` (ruff).

## Tests

```sh
# tests that do not need QGIS (metadata, changelog...)
python -m pytest -p no:qgis tests/unit

# tests in QGIS (pytest-qgis starts a QGIS application without display)
QT_QPA_PLATFORM=offscreen python -m pytest tests/qgis
```

The GitLab CI runs the QGIS tests in the official QGIS Docker images 3.34 and
3.44 (Qt5) and 4.2 (Qt6). To run them the same way on your computer:

```sh
docker run --rm -v "$PWD":/src -w /src -e QT_QPA_PLATFORM=offscreen qgis/qgis:4.2 \
    sh -c "python3 -m venv --system-site-packages /tmp/venv \
        && . /tmp/venv/bin/activate \
        && pip install -r requirements/testing.txt \
        && python3 -m pytest tests/qgis -p no:cacheprovider"
```

The tests of the mesh and point cloud safeguards use very small data sets
committed in `tests/fixtures/` (a 2DM mesh of 2 triangles and a COPC point
cloud of 9 points): `tests/fixtures/README.md` describes them and explains
how to rebuild them. Point cloud editing exists since QGIS 3.42: with QGIS
3.34 those tests are reported as skipped, not failed.

A known gap that a future change will fix is marked with
`pytest.mark.xfail(strict=True)`: the test fails loudly as soon as the gap is
fixed, so that the marker is removed.

## Translations

The plugin shows two kinds of texts:

- **its own strings** (the tooltip of the button, the warning about a layer
  type that cannot leave edit mode), in the `RemoveLayerShortcut`
  translation context. They are translated in
  `remove_layer_shortcut/resources/i18n/remove_layer_shortcut_<lang>.ts`,
  compiled by hand into the `.qm` file that the plugin loads; both files are
  committed (no CI job compiles them);
- **the dialogs of the native "Remove Layer" command**, reproduced with the
  very source strings of QGIS (`tr_qgis()` in `core/layer_removal.py`,
  `QgisApp` context): QGIS translates them itself, in every language it is
  translated in. Never translate them in the plugin's `.ts` files.

Write a new string of the plugin as
`QCoreApplication.translate("RemoveLayerShortcut", "Text")`, with literal
arguments (pylupdate cannot read a variable) and **no trailing comma after the
last argument**: pylupdate5 silently skips such a call. If black would add one
because the call is too long, wrap it in `# fmt: off` / `# fmt: on` (see
`core/layer_removal.py`). Use `{}` placeholders and `str.format()` after the
translation, never an f-string.

To update a translation:

1. After adding, renaming or removing a module, update the translation
   profile:

    ```sh
    python scripts/generate_translation_profile.py
    ```

1. Extract the strings into the `.ts` files, with pylupdate5 (PyQt5,
   `pyqt5-dev-tools` on Debian/Ubuntu), which reads the profile:

    ```sh
    cd remove_layer_shortcut/resources/i18n
    pylupdate5 -noobsolete plugin_translation.pro
    ```

    pylupdate6 (PyQt6) does not read `.pro` files; give it the modules
    instead (same result):

    ```sh
    cd remove_layer_shortcut
    pylupdate6 --no-obsolete --ts resources/i18n/remove_layer_shortcut_fr.ts \
        core gui remove_layer_shortcut_main.py
    ```

1. Translate the new strings with Qt Linguist (`linguist`), or by hand in the
   XML: fill `<translation>` and remove its `type="unfinished"` attribute.
   Keep the `{}` placeholders.
1. Compile the `.qm` file with lrelease (`qttools5-dev-tools` on
   Debian/Ubuntu; a `.qm` file built by Qt 5 is read by Qt 6 too):

    ```sh
    lrelease remove_layer_shortcut/resources/i18n/remove_layer_shortcut_fr.ts
    ```

1. Commit the `.ts` and the `.qm` files together. The unit tests
   (`tests/unit/test_plg_i18n.py`) fail if a string of the code is missing
   from a `.ts` file, is untranslated, loses a placeholder, or if the `.qm`
   file does not hold the translations of its `.ts` file.
   The GitLab job `test:translations` also compiles every `.ts` file again
   with lrelease (Qt 5) and fails if the committed `.qm` file differs from
   the result (byte comparison, then, if the bytes differ, comparison of the
   two files converted back to `.ts` by lconvert).

To add a language, add its code to `LANGUAGES` in
`scripts/generate_translation_profile.py` and in `tests/unit/test_plg_i18n.py`,
then follow the steps above; also add `description[<lang>]`, `about[<lang>]`
and `tags[<lang>]` to `metadata.txt` (the QGIS plugin manager shows them).

To check that the texts borrowed from QGIS are still translated by QGIS in
every supported version (for instance after a QGIS release, or after
touching a `tr_qgis()` string), run:

```sh
python scripts/check_qgis_translations.py              # French
python scripts/check_qgis_translations.py --language de
```

It downloads `i18n/qgis_<lang>.ts` of the QGIS branches 3.34, 3.44, 4.2 and
master and reports each string as `ok`, `UNFINISHED` or `MISSING`. "Stop
editing" is expected to be missing in 3.34: point cloud editing, its only
user, appeared in QGIS 3.42.

## Documentation

The user documentation is in `docs/`, written in Markdown for
[MkDocs](https://www.mkdocs.org/), in English (`page.md`) and French
(`page.fr.md`). It is published on Read the Docs. Preview it locally with:

```sh
python -m pip install -r requirements/documentation.txt
mkdocs serve
```

The GitLab CI builds it with `mkdocs build --strict`: a dead link or a missing
French page fails the pipeline.

Every page exists in both languages: change the English and the French page
together. The changelog page (`docs/changelog.md` and `docs/changelog.fr.md`)
includes `CHANGELOG.md` at build time (`pymdownx.snippets`): never copy the
changelog into `docs/`. Interface texts of QGIS quoted in the French pages
(menus, options, dialogs) are taken word for word from the French
translation of QGIS (`i18n/qgis_fr.ts` of the QGIS sources), not translated
again.

## Changelog and releases

Describe every user-visible change in [CHANGELOG.md](CHANGELOG.md), under
`## Unreleased`. Releasing is described in [PUBLISHING.md](PUBLISHING.md).
