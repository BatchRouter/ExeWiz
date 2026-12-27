<p align="center"><img src="../site/assets/exewiz.svg" width="48" height="48" alt=""></p>

# Third-party notices

The [dependency inventory](dependency-versions.txt) records the versions,
source and declared licenses of the locked Rust dependencies used to build
the default desktop and terminal preview kits. It includes build-time
dependencies and combines the named platform graphs. The [license
texts](dependency-licenses.txt) reproduce the accompanying licenses and
notices from those sources. The [addenda](upstream-license-addenda.txt) cover
licenses and attribution found outside the crate license files.

## Code and assets

- **DesignWiz Wiz UI** is used at revision
  [b00504cd3deda33c8efdb2a5f45af72f492a37a1](https://github.com/BatchRouter/DesignWiz/tree/b00504cd3deda33c8efdb2a5f45af72f492a37a1).
  The ExeWiz mark and the other product marks come from [DesignWiz](https://github.com/BatchRouter/DesignWiz).
  The desktop includes its Inter 4.1 Latin subset under the SIL Open Font
  License 1.1. The license text is recorded under Wiz UI.
- **CoreWiz** supplies small shared helpers (`wiz-base`) at revision
  [11f8056e75755732e04341b75e6b49dd59f92f39](https://github.com/BatchRouter/CoreWiz/tree/11f8056e75755732e04341b75e6b49dd59f92f39).
- **egui** supplies Hack, Noto Emoji, Ubuntu Light and an emoji icon font.
  Their licenses accompany the `epaint_default_fonts` entry.
- **Lua 5.4.9** is embedded through `mlua` and the vendored `lua-src`
  crate. The interpreter's upstream MIT notice is in the addenda.
- **ZipWiz** supplies the formats and model libraries at revision
  [c41ae4f9ee885712022229186eebfcd24fe8ca02](https://github.com/BatchRouter/ZipWiz/tree/c41ae4f9ee885712022229186eebfcd24fe8ca02).
  ExeWiz packages these libraries. The [ZipWiz notice](ZipWiz/NOTICE) also
  describes the separately distributed ZipWiz desktop product and its
  independent 7-Zip command-line helper.
- **Rust standard library** copyright information accompanies the Rust
  toolchain. See the [Rust library copyright notice](https://doc.rust-lang.org/stable/COPYRIGHT-library.html)
  and the MIT and Apache 2.0 terms in the addenda and the kit's [LICENSE](../LICENSE).

## Source for covered components

- `option-ext` version 0.2.0 is distributed under the Mozilla Public
  License 2.0. Its [exact source package](https://static.crates.io/crates/option-ext/option-ext-0.2.0.crate)
  contains the covered source and license.
- Linux winit uses KDE's Plasma Wayland blur protocol. Its XML input is
  included under LGPL-2.1-or-later in the [exact wayland-protocols-plasma
  0.3.12 source package](https://static.crates.io/crates/wayland-protocols-plasma/wayland-protocols-plasma-0.3.12.crate).
  See `plasma-wayland-protocols/src/protocols/blur.xml` in that archive.
  The license text accompanies the `wayland-protocols-plasma` entry, and
  the addenda retain the attribution from that XML.
