# Publishing a new version

A version is published by pushing a `X.Y.Z` tag on the **GitLab** repository.
Everything else is automatic:

```text
GitLab (gitlab.huma-num.fr)                         GitHub (mirror)
-------------------------------------------------   -------------------------------
tag X.Y.Z pushed
  lint:pre-commit, test:unit, test:qgis, docs
  package: zip built by qgis-plugin-ci
  release:gitlab: GitLab release + zip
  mirror:github: tag pushed to GitHub  ─────────►   package_and_release.yml:
                                                      zip published on
                                                      plugins.qgis.org
```

The plugins.qgis.org step runs on GitHub because the Huma-Num runners cannot
reach plugins.qgis.org.

## Version numbers

Versions have three numbers, `X.Y.Z`, following
[Semantic Versioning](https://semver.org/):

- `Z` (patch): bug fixes only;
- `Y` (minor): new features, compatible with the previous version;
- `X` (major): incompatible changes (for instance, dropping a QGIS version).

Only a tag made of three numbers (`1.4.0`, not `v1.4.0` nor `1.4`) builds and
publishes the plugin. Any other tag, and any push to a branch, only runs the
checks.

## Checklist

1. Make sure the pipeline of `main` is green on GitLab.

1. Choose the version number, for instance `1.4.0`.

1. In [CHANGELOG.md](CHANGELOG.md), rename `## Unreleased` into
   `## 1.4.0 - YYYY-MM-DD` (date of the release) and review its items. Keep
   a flat list of `- ` items: a `###` sub-heading would cut the release notes
   short. Add a new, empty `## Unreleased` section above it if you like.

1. In `remove_layer_shortcut/metadata.txt`, set `version=1.4.0`. Leave
   `changelog=` empty: qgis-plugin-ci fills it in the zip from the 3 latest
   sections of CHANGELOG.md.

1. In [README.md](README.md), update the version of the `plugins.qgis.org`
   badge (`plugins.qgis.org-1.4.0-589632`). A unit test fails if it differs
   from `metadata.txt`.

1. Commit these changes on `main`, push, and wait for the pipeline to pass:

    ```sh
    git commit -am "release: 1.4.0"
    git push origin main
    ```

1. Tag the commit and push the tag:

    ```sh
    git tag -a 1.4.0 -m "Remove Layer Shortcut 1.4.0"
    git push origin 1.4.0
    ```

1. Follow the tag pipeline on GitLab, then the "Package & Publish on
   plugins.qgis.org" workflow in the *Actions* tab of the GitHub mirror.

1. Check the new version on
   <https://plugins.qgis.org/plugins/remove_layer_shortcut/> and in the QGIS
   plugin manager. A new version may wait for the approval of the
   plugins.qgis.org staff.

## What the CI checks on a tag

- The tag equals `version` in `metadata.txt`.
- CHANGELOG.md has a `## X.Y.Z - YYYY-MM-DD` section for the tag: it becomes
  the description of the GitLab release and the `changelog` of the plugin.
- Every check of a normal push passes (git hooks, unit tests, QGIS tests in
  3.34, 3.44 and 4.2, strict documentation build). Otherwise, nothing is
  mirrored to GitHub, hence nothing is published.

A published tag must never be moved: the mirror job pushes tags without
`--force`. If a release is broken, fix it and publish the next patch version.

## One-time setup

### GitLab (main repository)

- *Settings > CI/CD > Variables*: `GITHUB_TOKEN`, masked and protected, a
  GitHub fine-grained token restricted to `sylsta/remove-layer-shortcut`, with
  the permissions *Contents: read and write* and *Workflows: read and write*
  (needed to push `.github/workflows/`).
- *Settings > Repository > Protected branches and tags*: protect `main` and
  the tags `*`, so that the protected variable is given to their pipelines.

### GitHub (mirror)

- *Settings > Secrets and variables > Actions*, either:
  - `QGIS_PLUGIN_TOKEN` (preferred): an upload token created on the plugin's
    page of plugins.qgis.org (*Manage > Tokens*), which can only upload
    versions of this plugin;
  - or `OSGEO_USER` and `OSGEO_PASSWORD`: the OSGeo account that owns the
    plugin on plugins.qgis.org.
- Optionally, disable *Issues* and *Pull requests* in *Settings > General*:
  contributions go to GitLab.

### Read the Docs

The documentation is rebuilt by Read the Docs from `.readthedocs.yaml` at
every push to `main` (webhook of the GitHub mirror or of GitLab, depending on
how the Read the Docs project was imported). Activate a version on Read the
Docs for each tag if you want the documentation of every release online.

## Packaging by hand

To build the zip locally without publishing it (for a test in QGIS):

```sh
python -m pip install -r requirements/packaging.txt
qgis-plugin-ci package 1.4.0
```

qgis-plugin-ci refuses to package with uncommitted changes (use
`--allow-uncommitted-changes` for a test). The zip
`remove_layer_shortcut.1.4.0.zip` can be installed in QGIS with *Plugins >
Manage and Install Plugins > Install from ZIP*.
