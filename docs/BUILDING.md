# Local builds

Use Python 3.12+, Java 25 and Android NDK r29 for the legacy HFR shim.
Create an ignored `.keys/local-build.json` profile with paths only:

```json
{
  "signing_key": ".keys/opcamera.p12",
  "signing_password_file": ".keys/password.txt",
  "signing_alias": "opcamera",
  "hfr_ndk": "C:/Android/android-ndk-r29"
}
```

Keep signing material private. Run `python -m scripts.build_local --online`
to populate caches, or `python -m scripts.build_local` for offline builds.
The default builds the universal ZIP. Use `--target android-15-kernel49`
or `--target android-17-kernel419` for isolated test builds.
Optional fields: `jdk`, `jadx`, `sdk`, `stock`, `cache`. Use `--output`
to select an unused ZIP path. Never overwrite published assets.

GitHub Actions uses Ubuntu 26.04 with Java 25 and the pinned Android NDK
r29. Local Windows builds remain supported. Native output hashes are
checked against verified references for each host.
