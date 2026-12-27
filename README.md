<h4 align="right">
  <a href="README_zh.md">简体中文</a> | English
</h4>

<div align="center">

<img src=".github/assets/logo.png" width="128" alt="Ghost Downloader Market" />

<h1>Ghost Downloader Market</h1>

### Community Feature Pack Market for Ghost Downloader Desktop

<p>
  <a href="LICENSE"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/LicenceGPLv3/licencegplv31.svg" alt="GPLv3" height="28" /></a>
  <a href="https://github.com/XiaoYouChR/Ghost-Downloader-3"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Python/python1.svg" alt="Python" height="28" /></a>
  <a href="https://github.com/XiaoYouChR/Ghost-Downloader-3"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Qt/qt1.svg" alt="Qt" height="28" /></a>
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Windows/windows1.svg" alt="Windows" height="28" />
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/macOS/macos1.svg" alt="macOS" height="28" />
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Linux/linux1.svg" alt="Linux" height="28" />
</p>

##### [Main Repo](https://github.com/XiaoYouChR/Ghost-Downloader-3) | [Dev Tutorial](https://gd.xychr.com/en/docs/dev/tutorial/) | [Submit a Pack](#submit-a-feature-pack) | [Dev Group (QQ)](https://qm.qq.com/q/yTPMiZjGxy) | [Discord](https://discord.gg/fKfhkPumEM)

</div>

> [!IMPORTANT]
> Desktop only (Windows / macOS / Linux). Third-party Feature Packs run without a sandbox and share Ghost Downloader's local permissions. Only install packs from developers you trust.

## Featured Packs

<!-- PACKS-TABLE-START -->
| Pack | Author | Version | Summary |
|:--|:--|:--|:--|
| [飞牛 NAS 互联](https://github.com/SaKuraSamui/Ghost-Downloader-for-NAS) (`fnos_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v4.7.1.1` | 适用于 Docker NAS 与飞牛 fnOS 的下载器及桌面端多机互联功能包 |
| [Multi-WAN 多网卡聚合](https://github.com/SaKuraSamui/Ghost-Downloader-MultiWAN) (`multi_wan_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v0.1.1` | 多网卡与路由器多拨带宽叠加与智能动态调度功能包 |
| [VSync 丝滑滚动](https://github.com/SaKuraSamui/Smoothie-Ghost-Downloader) (`vsync_scroll_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v2.9.0` | 面向 Ghost Downloader 3 的高刷垂直同步与丝滑界面引擎 |
<!-- PACKS-TABLE-END -->

## Usage

Open **Feature Packs** in the Ghost Downloader sidebar to browse and install. Use **Market Settings** to toggle auto-updates or add custom registries matching `index.json`.

## Submit a Feature Pack

One pull request; future releases sync automatically. New to Feature Packs? Start with the [Developer Tutorial](https://gd.xychr.com/en/docs/dev/tutorial/).

1. Publish a GitHub Release `.zip` containing `manifest.toml` and your entry module (flat at root or inside a single `<pack_id>/` folder).
2. Add `packs/<pack_id>.toml` and open a PR. CI fetches your latest release, validates the archive, and posts a preview comment.
3. Once merged, your pack goes live automatically. Join the [Developer Group](https://qm.qq.com/q/yTPMiZjGxy) to help shape the next-generation plugin API.

### Registry Entry `packs/<pack_id>.toml`

The filename is the pack ID on disk (must be a valid Python identifier and must not conflict with built-in packs):

```toml
# Required: GitHub repository (owner/repo)
repo = "owner/my-feature-pack"

# Optional (defaults to default branch, README.md, and single .zip asset)
branch = "main"
readme = "README.md"
assetPattern = "my_pack-*.zip"
icon = "assets/icon.png"

# Optional fallbacks: used only when omitted from manifest.toml inside the ZIP
name = "My Feature Pack"
summary = "One-line summary"
tags = ["Category"]
```

### `manifest.toml`

The `manifest.toml` inside your release ZIP is the single source of truth:

```toml
[pack]
id = "my_pack"               # Optional, matches the registry filename
name = "My Feature Pack"     # Optional display name
author = "owner"             # Optional, defaults to repo owner
summary = "One-line summary" # Optional, defaults to repo description
entry = "pack.py"            # Required entry module
class = "MyPack"             # Required FeaturePack subclass name
version = "1.0.0"            # Required (3- or 4-segment version)
gdMinVersion = "4.7.0"       # Required minimum Ghost Downloader version
dependencies = ["http_pack"] # Optional dependency pack IDs
```

### Rules

- **Let the Market handle updates**: do not bundle a private self-updater; publish a GitHub Release instead.
- **Self-contained dependencies**: desktop builds bundle only the Python stdlib and core app packages; vendor any extra pure-Python dependencies inside your pack.
- **Validate locally**: check your archive before opening a PR:
  ```sh
  python scripts/validate_pack.py path/to/my_pack.zip --json
  ```

## License

Scripts and registry files in this repository are licensed under GPL v3.0. Each Feature Pack remains under its own repository license.

Copyright © 2026 XiaoYouChR.
