# Core10 Pilates (Android)

Capacitor wrapper around `www/index.html` (the same app as vigi-eye.com/health-tools/core10-pilates).
Built by `.github/workflows/core10-android.yml` on every change under `mobile/core10/`.

- Package: `com.pqra.core10`
- AdMob app ID: `ca-app-pub-4782116626518435~1642508168`
- Banner: `ca-app-pub-4782116626518435/5198609799` · Interstitial: `ca-app-pub-4782116626518435/6320119772`
- Ads run in TEST mode while `ADMOB.test` is `true` in `www/index.html`. Set it to `false` only for the production release.
- Non-personalised ads only (`npa: true`); Google UMP consent form shown where required (EU).

Signed Play Store bundle (.aab) is built only when these repository secrets exist:
`CORE10_KEYSTORE_B64`, `CORE10_KEYSTORE_PASSWORD`, `CORE10_KEY_ALIAS`, `CORE10_KEY_PASSWORD`.
Never commit the keystore.
