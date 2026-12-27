# Contribute to ExeWiz

Create a feature branch from the latest `dev` and open a pull request back to `dev`. Changes reach `test` and then `main` through separate pull requests. The Windows and Linux builds and website checks must pass. [BuildWiz](https://github.com/BatchRouter/BuildWiz) builds the website from `site/` and adds the shared header, footer and styles. Release tags are reserved for maintainers.

Use a current stable Rust toolchain. Follow the [build instructions](packaging/README.md) for native dependencies. Run these checks in the checkout.

```sh
cargo fmt --all -- --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked --release
python scripts/check_site.py
python -B -m unittest discover -s integrations
```

Include a minimal example when reporting problems. Prefer synthetic folders, test signing keys and an isolated `EXEWIZ_HOME`. File association, shortcut, platform trust and installer tests belong in disposable user profiles. Keep secrets and personal paths out of shared output.

Use the [Wiz design guide](https://github.com/BatchRouter/CoreWiz/blob/dev/AI/instructions/design.md) for product presentation. Explain which systems you actually tested. See [SECURITY.md](SECURITY.md) for private reporting and read the [code of conduct](CODE_OF_CONDUCT.md).

Contributions are covered by the [project license](LICENSE).
