# Vendored third-party code

| File | Project | Version | License |
|------|---------|---------|---------|
| `qrcode.js` | [qrcode-generator](https://www.npmjs.com/package/qrcode-generator) by Kazuhiko Arase | 1.4.4 (unmodified, from the npm tarball) | MIT (header in the file) |
| `jsQR.js` | [jsQR](https://www.npmjs.com/package/jsqr) | 1.4.0 (unmodified distribution from the npm tarball) | Apache-2.0 (`jsQR-LICENSE`) |

No other third-party code is loaded by the wallet UI; it makes no requests to
external hosts (CSP `default-src 'self'`).
