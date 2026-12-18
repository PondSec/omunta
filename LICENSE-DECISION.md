# License decision – Apache-2.0

Decided by the project owner on 2026-12-18: Omunta is released under the
**Apache License, Version 2.0** ([LICENSE](LICENSE), attribution in
[NOTICE](NOTICE)).

Why Apache-2.0:

- It is a permissive open-source license: anyone may use, modify and
  redistribute the code, also commercially, as long as the license and
  notices are kept and changes are marked.
- **Patent grant (section 3):** every contributor grants users a perpetual,
  worldwide, royalty-free patent license for the patent claims that their
  contribution necessarily infringes.
- **Patent retaliation (section 3):** anyone who sues claiming that Omunta
  infringes a patent loses the patent license granted to them under this
  license.
- **No trademark rights (section 6):** the license does not grant use of the
  project's name or marks.
- **Contributions (section 5):** contributions submitted to the project are
  under the same license unless stated otherwise.

A shorter permissive license without patent terms (MIT) was considered and
rejected because it has no explicit patent grant or retaliation clause.

Compatibility with the dependencies: cryptography (Apache-2.0 OR
BSD-3-Clause), OpenSSL 3 (Apache-2.0) and the vendored qrcode-generator and
jsQR keep their own licenses and can be distributed together with
Apache-2.0 code. Code under GPLv2-only cannot be combined with Apache-2.0
code.

Repository name, trademarks and legal status have not been reviewed.
