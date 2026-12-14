# Preparing a release

**Build OPCamera** uploads a ZIP to Actions for pull requests and manual
builds. Pushes do not trigger a module build. These CI ZIPs use a temporary
test certificate. Source validation continues to run on pushes and pull requests.

To prepare an official release, open **Actions -> Prepare OPCamera release ->
Run workflow** on `main`. Choose `patch` (suggested), `minor`, `major`, or
`custom` with a value such as `1.0.0`. A bump increases `versionCode`
automatically, using the higher of the source version and latest release tag.
If you edit `version` and `versionCode` in
`module/module.prop` yourself, choose `current`.

The workflow builds with the release signing key from the `release`
environment and offers three actions:

- `artifact`: build a signed Actions artifact without changing Git or Releases.
- `draft`: create a draft release for review, with one release commit on a
  temporary `release-prep/vVERSION` branch. The current update feed stays live.
- `publish`: prepare and publish immediately, without a separate manual step.

To publish a reviewed draft, run **Actions -> Publish prepared OPCamera
release -> Run workflow** on `main`, using its tag (for example `v1.2.3`).
Do not publish the draft directly in the Releases UI: the workflow first
promotes the prepared commit and creates its tag, then publishes the release.
If main changes meanwhile, run **Prepare OPCamera release** again with the
same version selection and **Replace an existing unpublished draft of this
version** enabled. This replaces the old draft and its assets only after
the new build succeeds. Published releases and tags cannot be replaced.
Leave this option disabled when preparing a new version.

The release commit contains `module.prop`, `CHANGELOG.md` and
`module/update.json`. Both main and the release tag reference that exact
commit. Magisk, APatch and KernelSU use the feed on main; no separate
post-publication feed commit is needed.

## Release notes

Keep the `Unreleased` section of `module/CHANGELOG.md` aligned with actual
changes. Link each relevant commit by short hash using its full GitHub
commit URL. The release builder appends the installation link.
