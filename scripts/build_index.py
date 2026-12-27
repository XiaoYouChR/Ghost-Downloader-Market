#!/usr/bin/env python3
"""Build and validate Ghost Downloader Market index.json from packs/*.toml.

Usage:
    python scripts/build_index.py --write
    python scripts/build_index.py --check packs/fnos_pack.toml --markdown-preview
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import shutil
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_pack import RESERVED_PACK_IDS, isUnsafePath, isValidIdentifier, validatePack

GITHUB_API = "https://api.github.com"
USER_AGENT = "Ghost-Downloader-Market-Builder"
TABLE_START = "<!-- PACKS-TABLE-START -->"
TABLE_END = "<!-- PACKS-TABLE-END -->"
TABLE_RE = re.compile(rf"{re.escape(TABLE_START)}.*?{re.escape(TABLE_END)}", re.DOTALL)


@dataclass(frozen=True)
class PackSpec:
    id: str
    repo: str
    branch: str = ""
    readme: str = "README.md"
    assetPattern: str = ""
    icon: str = ""
    name: str = ""
    summary: str = ""
    tags: tuple[str, ...] = ()


@dataclass(frozen=True)
class IndexPack:
    id: str
    name: str
    author: str
    summary: str
    version: str
    gdMinVersion: str
    dependencies: tuple[str, ...]
    tags: tuple[str, ...]
    repo: str
    branch: str
    readmePath: str
    iconUrl: str
    downloadUrl: str
    sha256: str
    size: int
    changelog: str

    def toDict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "name": self.name,
            "author": self.author,
            "summary": self.summary,
            "version": self.version,
            "gdMinVersion": self.gdMinVersion,
            "dependencies": list(self.dependencies),
            "tags": list(self.tags),
            "repo": self.repo,
            "branch": self.branch,
            "readmePath": self.readmePath,
            "iconUrl": self.iconUrl,
            "downloadUrl": self.downloadUrl,
            "sha256": self.sha256,
            "size": self.size,
            "changelog": self.changelog,
        }


def loadPackSpec(path: Path) -> PackSpec:
    packId = path.stem
    if not isValidIdentifier(packId):
        raise ValueError(f"{path}: filename stem '{packId}' is not a valid Python identifier")
    if packId in RESERVED_PACK_IDS:
        raise ValueError(f"{path}: pack id '{packId}' collides with an official FeaturePack")

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    repo = data.get("repo")
    if not isinstance(repo, str):
        raise ValueError(f"{path}: 'repo' must be a 'owner/repo' string")
    repo = repo.strip().strip("/")
    parts = repo.split("/")
    if len(parts) != 2 or any(not p or any(ch.isspace() for ch in p) for p in parts):
        raise ValueError(f"{path}: 'repo' must be in 'owner/repo' format, got {repo!r}")

    strings: dict[str, str] = {}
    for field in ("branch", "readme", "assetPattern", "icon", "name", "summary"):
        raw = data.get(field, "")
        if not isinstance(raw, str):
            raise ValueError(f"{path}: '{field}' must be a string")
        strings[field] = raw.strip()

    rawTags = data.get("tags", [])
    if not isinstance(rawTags, list) or any(not isinstance(t, str) or not t.strip() for t in rawTags):
        raise ValueError(f"{path}: 'tags' must be a list of non-empty strings")

    return PackSpec(
        id=packId,
        repo=repo,
        branch=strings["branch"],
        readme=strings["readme"] or "README.md",
        assetPattern=strings["assetPattern"],
        icon=strings["icon"],
        name=strings["name"],
        summary=strings["summary"],
        tags=tuple(t.strip() for t in rawTags),
    )


def fetchJson(url: str, token: str) -> dict[str, object]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"GitHub API {e.code} for {url}: {detail[:200]}") from e
    except URLError as e:
        raise RuntimeError(f"Network error fetching {url}: {e.reason}") from e

    if not isinstance(payload, dict):
        raise RuntimeError(f"Unexpected JSON object from {url}")
    return payload


def fetchFile(url: str, dest: Path) -> None:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=120) as response, open(dest, "wb") as out:
            shutil.copyfileobj(response, out)
    except HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} downloading {url}") from e
    except URLError as e:
        raise RuntimeError(f"Network error downloading {url}: {e.reason}") from e


def matchReleaseAsset(assets: object, pattern: str) -> tuple[str, str]:
    if not isinstance(assets, list):
        raise ValueError("Latest release contains no assets list")

    candidates = [
        (a["name"], a["browser_download_url"])
        for a in assets
        if isinstance(a, dict)
        and isinstance(a.get("name"), str)
        and isinstance(a.get("browser_download_url"), str)
    ]
    if pattern:
        matched = [item for item in candidates if fnmatch.fnmatchcase(item[0], pattern)]
    else:
        matched = [item for item in candidates if item[0].lower().endswith(".zip")]

    if len(matched) == 1:
        return matched[0]

    names = [name for name, _ in candidates]
    criteria = f"pattern {pattern!r}" if pattern else "single '.zip' asset"
    raise ValueError(f"Expected 1 asset matching {criteria}, found {len(matched)} (available: {names})")


def toIconUrl(icon: str, repo: str, branch: str) -> str:
    cleaned = icon.strip()
    if not cleaned:
        return ""
    if cleaned.startswith(("http://", "https://")):
        return cleaned
    if isUnsafePath(cleaned.lstrip("/")):
        raise ValueError(f"Unsafe icon path: {cleaned!r}")
    rel = PurePosixPath(cleaned.replace("\\", "/").lstrip("/")).as_posix().lstrip("./")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/{rel}"


def buildIndexPack(spec: PackSpec, token: str) -> IndexPack:
    repoData = fetchJson(f"{GITHUB_API}/repos/{spec.repo}", token)
    releaseData = fetchJson(f"{GITHUB_API}/repos/{spec.repo}/releases/latest", token)
    assetName, downloadUrl = matchReleaseAsset(releaseData.get("assets"), spec.assetPattern)

    with tempfile.TemporaryDirectory() as tmpDir:
        zipPath = Path(tmpDir) / assetName
        fetchFile(downloadUrl, zipPath)
        result = validatePack(zipPath, packId=spec.id)

    if not result.isValid:
        joined = "; ".join(result.errors)
        raise ValueError(f"Archive validation failed for {assetName}: {joined}")

    defaultBranch = repoData.get("default_branch")
    branch = spec.branch or (defaultBranch.strip() if isinstance(defaultBranch, str) and defaultBranch.strip() else "main")
    ownerObj = repoData.get("owner")
    repoOwner = ownerObj.get("login", "") if isinstance(ownerObj, dict) and isinstance(ownerObj.get("login"), str) else ""
    repoOwner = repoOwner or spec.repo.split("/", 1)[0]
    rawDesc = repoData.get("description")
    repoSummary = rawDesc.strip() if isinstance(rawDesc, str) else ""

    iconSource = result.icon.strip() or spec.icon.strip()
    rawBody = releaseData.get("body")
    changelog = rawBody.strip() if isinstance(rawBody, str) else ""

    return IndexPack(
        id=spec.id,
        name=result.name.strip() or spec.name.strip() or spec.id,
        author=result.author.strip() or repoOwner,
        summary=result.summary.strip() or spec.summary.strip() or repoSummary,
        version=result.version.strip(),
        gdMinVersion=result.gdMinVersion.strip(),
        dependencies=result.dependencies,
        tags=result.tags or spec.tags,
        repo=spec.repo,
        branch=branch,
        readmePath=spec.readme,
        iconUrl=toIconUrl(iconSource, spec.repo, branch),
        downloadUrl=downloadUrl,
        sha256=result.sha256,
        size=result.size,
        changelog=changelog,
    )


def toCell(text: str) -> str:
    return " ".join(text.replace("|", "\\|").splitlines()).strip()


def toVersionTag(version: str) -> str:
    return version if version.lower().startswith("v") else f"v{version}"


def toHumanSize(size: int) -> str:
    if size >= 1024 * 1024:
        return f"{size / (1024 * 1024):.2f} MB"
    if size >= 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size} B"


def toReadmeTable(packs: list[IndexPack], *, isChinese: bool) -> str:
    header = "| 功能包 | 作者 | 版本 | 简介 |" if isChinese else "| Pack | Author | Version | Summary |"
    lines = [header, "|:--|:--|:--|:--|"]
    for pack in packs:
        name = toCell(pack.name)
        owner = pack.repo.split("/", 1)[0]
        author = toCell(pack.author or owner)
        authorLabel = f"@{owner}" if author.lower() == owner.lower() else author
        version = toVersionTag(pack.version)
        summary = toCell(pack.summary)
        lines.append(
            f"| [{name}](https://github.com/{pack.repo}) (`{pack.id}`) | [{authorLabel}](https://github.com/{owner}) | `{version}` | {summary} |"
        )
    return "\n".join(lines)


def updateReadmeTable(path: Path, table: str) -> None:
    if not path.is_file():
        return
    content = path.read_text(encoding="utf-8")
    replacement = f"{TABLE_START}\n{table}\n{TABLE_END}"
    updated, count = TABLE_RE.subn(lambda _: replacement, content, count=1)
    if count == 0:
        raise ValueError(f"{path} is missing {TABLE_START} ... {TABLE_END} markers")
    if updated != content:
        path.write_text(updated, encoding="utf-8", newline="\n")


def toMarkdownPreview(packs: list[IndexPack]) -> str:
    lines = [
        "### Market Pack Validation Preview",
        "",
        "| Pack | Author | Version | Min GD | Size | SHA256 |",
        "|:--|:--|:--|:--|--:|:--|",
    ]
    for pack in packs:
        name = toCell(pack.name)
        owner = pack.repo.split("/", 1)[0]
        author = toCell(pack.author or owner)
        version = toVersionTag(pack.version)
        gdMin = toCell(pack.gdMinVersion) or "-"
        size = toHumanSize(pack.size)
        shaShort = pack.sha256[:12]
        lines.append(
            f"| [{name}](https://github.com/{pack.repo}) (`{pack.id}`) | {author} | `{version}` | `{gdMin}` | {size} | `{shaShort}...` |"
        )
    lines.append("")
    for pack in packs:
        summary = toCell(pack.summary)
        tags = ", ".join(f"`{t}`" for t in pack.tags) if pack.tags else "-"
        lines.append(f"- **`{pack.id}`**: {summary} (tags: {tags})")
    return "\n".join(lines)


def saveIndex(
    indexPath: Path,
    packs: list[IndexPack],
    readmeZhPath: Path,
    readmeEnPath: Path,
) -> bool:
    serialized = [pack.toDict() for pack in packs]
    if indexPath.is_file():
        try:
            existing = json.loads(indexPath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            existing = None
        if isinstance(existing, dict) and existing.get("packs") == serialized:
            return False

    payload = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "packs": serialized,
    }
    indexPath.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    updateReadmeTable(readmeZhPath, toReadmeTable(packs, isChinese=True))
    updateReadmeTable(readmeEnPath, toReadmeTable(packs, isChinese=False))
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or check Ghost Downloader Market index.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", dest="shouldWrite", help="Build index.json and update README tables if packs changed")
    mode.add_argument("--check", nargs="*", type=Path, metavar="TOML", help="Validate specified packs/*.toml files")
    parser.add_argument("--markdown-preview", action="store_true", dest="shouldPreview", help="Print Markdown preview table")
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help="Market repository root directory")
    args = parser.parse_args(argv)

    root: Path = args.root.resolve()
    packsDir = root / "packs"
    token = os.environ.get("GITHUB_TOKEN", "").strip()

    if args.shouldWrite:
        tomlPaths = sorted(packsDir.glob("*.toml"))
    else:
        tomlPaths = args.check if args.check else sorted(packsDir.glob("*.toml"))

    if not tomlPaths:
        print("ERROR: No pack registry files found", file=sys.stderr)
        return 1

    packs: list[IndexPack] = []
    errors: list[str] = []
    for path in tomlPaths:
        specPath = path if path.is_absolute() else (root / path)
        try:
            spec = loadPackSpec(specPath)
            packs.append(buildIndexPack(spec, token))
        except Exception as e:
            errors.append(f"{path}: {e}")

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    if args.shouldWrite:
        isUpdated = saveIndex(root / "index.json", packs, root / "README_zh.md", root / "README.md")
        if isUpdated:
            print(f"Updated index.json with {len(packs)} pack(s).")
        else:
            print(f"No pack changes detected ({len(packs)} pack(s)); index.json unchanged.")

    if args.shouldPreview:
        print(toMarkdownPreview(packs))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
