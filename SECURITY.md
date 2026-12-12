# Publication safeguards

This repository is a reviewed source export with a fresh Git history. The private operating repository remains private. Only explicit allowlisted source files and newly authored portfolio documentation are included. Examples use fictional records and reserved example domains.

After cloning, run `python3 tools/secret_guard.py install`. Pre-commit scans the Git index; pre-push scans reachable history, including deleted earlier secrets. Both reject credential/private paths and detected secret content. The scanner archive is pinned by SHA-256; changed binaries, missing scan evidence and scanner errors block publication. No scanner exclusions or allowlists are added to pass checks.

GitHub Actions repeats history scanning on pushes, pull requests and twice daily. CI runs after upload; it cannot undo disclosure. Hooks are local and must be installed in each clone. These controls reduce risk and do not prove that every possible secret is absent.

Never commit `.env` variants, private keys, customer evidence, state databases, private reports or provider exports. Do not bypass hooks. If a real credential is exposed, revoke or rotate it at its issuer and review its use; deleting a later file does not erase history.

The tests deliberately create local synthetic secret-like values to prove blocking and redaction. They never use real credentials or transmit the generated values.

To report an issue, use the contact route on [DigiPrime](https://digiprime.ai). Do not post sensitive details in public issues.
