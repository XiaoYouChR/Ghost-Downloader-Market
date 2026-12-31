<h4 align="right">
  简体中文 | <a href="README.md">English</a>
</h4>

<div align="center">

<img src=".github/assets/logo.png" width="128" alt="Ghost Downloader Market" />

<h1>Ghost Downloader Market</h1>

### Ghost Downloader 桌面端社区功能包市场

<p>
  <a href="LICENSE"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/LicenceGPLv3/licencegplv31.svg" alt="GPLv3" height="28" /></a>
  <a href="https://github.com/XiaoYouChR/Ghost-Downloader-3"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Python/python1.svg" alt="Python" height="28" /></a>
  <a href="https://github.com/XiaoYouChR/Ghost-Downloader-3"><img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Qt/qt1.svg" alt="Qt" height="28" /></a>
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Windows/windows1.svg" alt="Windows" height="28" />
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/macOS/macos1.svg" alt="macOS" height="28" />
  <img src="https://ziadoua.github.io/m3-Markdown-Badges/badges/Linux/linux1.svg" alt="Linux" height="28" />
</p>

##### [主仓库](https://github.com/XiaoYouChR/Ghost-Downloader-3) | [开发教程](https://gd.xychr.com/zh/docs/dev/tutorial/) | [提交功能包](#提交功能包) | [开发者交流群](https://qm.qq.com/q/yTPMiZjGxy) | [Discord](https://discord.gg/fKfhkPumEM)

</div>

> [!IMPORTANT]
> 仅支持桌面端（Windows / macOS / Linux）。第三方功能包不受沙盒限制，与 Ghost Downloader 拥有相同的本地权限，请仅安装来自你信任的开发者的功能包。

## 已收录功能包

<!-- PACKS-TABLE-START -->
| 功能包 | 作者 | 版本 | 简介 |
|:--|:--|:--|:--|
| [Smoothie Ghost Downloader](https://github.com/SaKuraSamui/Smoothie-Ghost-Downloader) (`vsync_scroll_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v3.0.0` | 60-240 Hz 高刷自适应与渲染优化，让界面滚动与交互更丝滑 |
| [Ghost Downloader for NAS](https://github.com/SaKuraSamui/Ghost-Downloader-for-NAS) (`fnos_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v4.7.3` | 连接群晖、威联通、飞牛等 Docker NAS，远程推送任务与在线播放 |
| [Ghost Downloader Multi-WAN](https://github.com/SaKuraSamui/Ghost-Downloader-MultiWAN) (`multi_wan_pack`) | [@SaKuraSamui](https://github.com/SaKuraSamui) | `v0.1.2` | 多网卡与路由器多拨带宽叠加，智能调度跑满多条宽带 |
| [IDM EF2 Import/Export](https://github.com/Saknutella/Ghost-Downloader-ef2-Plugin) (`ef2_pack`) | [@Saknutella](https://github.com/Saknutella) | `v1.0.0` | 导入与导出 IDM (.ef2) 批量下载文件及 ef2:// 协议链接，保留 Cookie、Referer、UA 等请求头 |
<!-- PACKS-TABLE-END -->

## 使用

在 Ghost Downloader 左侧导航栏打开 **功能包** 即可浏览与安装；点击右上角 **市场设置** 可开关自动更新，或添加符合本仓库 `index.json` 格式的自定义市场源。

## 提交功能包

提一次 PR，此后发版自动同步。开发入门请先阅读 [功能包开发教程](https://gd.xychr.com/zh/docs/dev/tutorial/)。

1. 在你的仓库发布包含 `manifest.toml` 与入口文件的 Release `.zip`（文件平铺在根路径或单层 `<pack_id>/` 目录均可）。
2. 在本仓库 `packs/` 下新增 `<pack_id>.toml` 并提交 PR，CI 会自动下载最新 Release 校验并在 PR 下评论预览。
3. 审核合并后自动上线，欢迎加入 [小幽开发者交流群](https://qm.qq.com/q/yTPMiZjGxy) 一同打磨后续插件 API。

### 登记文件 `packs/<pack_id>.toml`

文件名即功能包落盘 ID（须为合法 Python 标识符，不可与官方内置功能包重名）：

```toml
# 必填：GitHub 仓库（owner/repo）
repo = "owner/my-feature-pack"

# 可选（默认取仓库默认分支、README.md 与唯一 .zip）
branch = "main"
readme = "README.md"
assetPattern = "my_pack-*.zip"
icon = "assets/icon.png"

# 可选展示覆盖：优先于包内 manifest.toml（缺省依次回退到 manifest.toml 与仓库信息）
name = "我的功能包"
summary = "一句话说明功能包用途"
tags = ["分类"]
```

### 包内 `manifest.toml`

ZIP 内的 `manifest.toml` 为唯一事实源：

```toml
[pack]
id = "my_pack"               # 可选，建议与登记文件名一致
name = "我的功能包"           # 可选，界面显示名称
author = "owner"             # 可选，默认取仓库所有者
summary = "一句话简介"        # 可选，默认取仓库描述
entry = "pack.py"            # 必填，入口文件
class = "MyPack"             # 必填，FeaturePack 子类名
version = "1.0.0"            # 必填，支持三段或四段版本号
gdMinVersion = "4.7.0"       # 必填，最低兼容版本
dependencies = ["http_pack"] # 可选，依赖的功能包 ID
```

### 约定

- **更新统一走市场**：勿在功能包内自建更新器，发 GitHub Release 即可自动同步。
- **依赖自包含**：发行版仅内置 Python 标准库与主程序依赖，额外的纯 Python 依赖须随包打入。
- **本地自检**：提 PR 前运行校验脚本确认打包无误：
  ```sh
  python scripts/validate_pack.py path/to/my_pack.zip --json
  ```

## 许可证

本仓库脚本与配置基于 GPL v3.0 许可证分发，各功能包遵循其原仓库许可证。

Copyright © 2026 XiaoYouChR.
