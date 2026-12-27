#!/usr/bin/env python3
"""Validate a Ghost Downloader FeaturePack folder or release .zip archive.

Usage:
    python scripts/validate_pack.py path/to/my_pack
    python scripts/validate_pack.py path/to/my_pack.zip --json
    python scripts/validate_pack.py path/to/my_pack-1.0.zip --id my_pack --reserved custom_pack
"""
from __future__ import annotations

import argparse
import hashlib
import json
import keyword
import re
import sys
import tomllib
import zipfile
from collections.abc import Callable, Collection
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

RESERVED_PACK_IDS = frozenset({
    "arxiv_pack",
    "bili_pack",
    "bittorrent_pack",
    "ed2k_pack",
    "ffmpeg_pack",
    "ftp_pack",
    "github_pack",
    "http_pack",
    "huggingface_pack",
    "m3u8_pack",
    "wrapped_link_pack",
    "yt_dlp_pack",
    "zip_pack",
})
VERSION_SUFFIX_RE = re.compile(r"[-_]v?\d+(?:\.\d+)*$", re.IGNORECASE)


def isValidIdentifier(value: object) -> bool:
    return isinstance(value, str) and value.isidentifier() and not keyword.iskeyword(value)


@dataclass(frozen=True)
class PackValidation:
    id: str
    name: str = ""
    version: str = ""
    entry: str = ""
    className: str = ""
    dependencies: tuple[str, ...] = ()
    gdMinVersion: str = ""
    author: str = ""
    summary: str = ""
    tags: tuple[str, ...] = ()
    homepage: str = ""
    icon: str = ""
    sha256: str = ""
    size: int = 0
    errors: tuple[str, ...] = ()

    @property
    def isValid(self) -> bool:
        return not self.errors

    def toIndexDict(self) -> dict[str, object]:
        data: dict[str, object] = {
            "id": self.id,
            "name": self.name or self.id,
            "author": self.author,
            "summary": self.summary,
            "version": self.version,
            "gdMinVersion": self.gdMinVersion,
            "dependencies": list(self.dependencies),
            "tags": list(self.tags),
            "sha256": self.sha256,
            "size": self.size,
        }
        if self.homepage:
            data["homepage"] = self.homepage
        if self.icon:
            data["icon"] = self.icon
        return data


def isValidVersion(text: str) -> bool:
    if not text or any(ch.isspace() for ch in text):
        return False
    s = text[1:] if text[0] in "vV" else text
    core, sep, rest = s.partition("-")
    if sep and not rest:
        return False
    core, plus, build = core.partition("+")
    if plus and not build:
        return False
    return bool(core) and all(p.isascii() and p.isdigit() for p in core.split("."))


def isUnsafePath(raw: str) -> bool:
    norm = raw.replace("\\", "/")
    return not norm or PurePosixPath(norm).is_absolute() or bool(PureWindowsPath(raw).drive) or ".." in norm.split("/")


def validateManifest(
    rawBytes: bytes,
    packId: str | None,
    hasFile: Callable[[str], bool],
    reservedIds: Collection[str] = RESERVED_PACK_IDS,
    *,
    fallbackId: str = "",
    sha256: str = "",
    size: int = 0,
) -> PackValidation:
    fallback = packId or fallbackId
    try:
        parsed = tomllib.loads(rawBytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        return PackValidation(id=fallback, sha256=sha256, size=size, errors=(f"Invalid manifest.toml: {e}",))

    section = parsed.get("pack")
    if not isinstance(section, dict):
        return PackValidation(id=fallback, sha256=sha256, size=size, errors=("manifest.toml is missing [pack]",))

    rawManifestId = section.get("id")
    manifestId = rawManifestId if isValidIdentifier(rawManifestId) else ""
    targetId = packId or manifestId or fallbackId

    errors: list[str] = []
    if not isValidIdentifier(targetId):
        errors.append(f"Pack id '{targetId}' is not a valid Python identifier")
    elif targetId in reservedIds:
        errors.append(f"Pack id '{targetId}' collides with an official FeaturePack")

    entry = section.get("entry", "pack.py")
    if not isinstance(entry, str) or not entry.strip():
        errors.append("[pack].entry must be a non-empty string")
        entry = ""
    elif isUnsafePath(entry):
        errors.append(f"[pack].entry escapes pack folder: {entry!r}")
    else:
        entryNorm = PurePosixPath(entry.replace("\\", "/")).as_posix()
        if not (hasFile(entryNorm) or (entryNorm.endswith(".py") and hasFile(entryNorm[:-3] + ".pyc"))):
            errors.append(f"[pack].entry file not found inside pack: {entry}")

    className = section.get("class")
    if not isValidIdentifier(className):
        errors.append(f"[pack].class must be a valid Python identifier, got {className!r}")
        className = ""

    version = section.get("version")
    if version is None:
        errors.append("[pack].version is required")
        version = ""
    elif not isinstance(version, str) or not isValidVersion(version):
        errors.append(f"[pack].version is not a valid version: {version!r}")
        version = version if isinstance(version, str) else ""

    gdMinVersion = section.get("gdMinVersion", "")
    if not isinstance(gdMinVersion, str) or (gdMinVersion and not isValidVersion(gdMinVersion)):
        errors.append(f"[pack].gdMinVersion is not a valid version: {gdMinVersion!r}")
        gdMinVersion = gdMinVersion if isinstance(gdMinVersion, str) else ""

    rawDeps = section.get("dependencies", [])
    dependencies: list[str] = []
    if not isinstance(rawDeps, list):
        errors.append("[pack].dependencies must be a list of pack IDs")
    else:
        for dep in rawDeps:
            if not isValidIdentifier(dep):
                errors.append(f"[pack].dependencies contains invalid pack ID: {dep!r}")
            elif dep == targetId:
                errors.append(f"[pack].dependencies cannot depend on itself: {dep!r}")
            else:
                dependencies.append(dep)

    fields: dict[str, str] = {}
    for field in ("name", "author", "summary", "homepage", "icon"):
        value = section.get(field, "")
        if not isinstance(value, str):
            errors.append(f"[pack].{field} must be a string")
            value = ""
        fields[field] = value

    rawTags = section.get("tags", [])
    if not isinstance(rawTags, list) or any(not isinstance(t, str) or not t.strip() for t in rawTags):
        errors.append("[pack].tags must be a list of non-empty strings")
        tags: tuple[str, ...] = ()
    else:
        tags = tuple(t.strip() for t in rawTags)

    return PackValidation(
        id=targetId, name=fields["name"], version=version, entry=entry, className=className,
        dependencies=tuple(dependencies), gdMinVersion=gdMinVersion, author=fields["author"],
        summary=fields["summary"], tags=tags, homepage=fields["homepage"], icon=fields["icon"],
        sha256=sha256, size=size, errors=tuple(errors),
    )


def validatePack(
    target: Path,
    *,
    packId: str | None = None,
    reservedIds: Collection[str] | None = None,
) -> PackValidation:
    reserved = RESERVED_PACK_IDS if reservedIds is None else reservedIds
    stemId = VERSION_SUFFIX_RE.sub("", target.stem)
    fallbackId = packId or stemId
    if not target.exists():
        return PackValidation(id=fallbackId, errors=(f"Path does not exist: {target}",))

    if target.is_dir():
        manifestFile = target / "manifest.toml"
        if not manifestFile.is_file():
            return PackValidation(id=packId or target.name, errors=(f"Missing manifest.toml in {target}",))
        return validateManifest(
            manifestFile.read_bytes(), packId, lambda rel: (target / rel).is_file(), reserved, fallbackId=target.name
        )

    if not target.is_file() or target.suffix.lower() != ".zip":
        return PackValidation(id=fallbackId, errors=(f"Expected a pack folder or .zip archive: {target}",))

    size = target.stat().st_size
    with open(target, "rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()

    try:
        with zipfile.ZipFile(target) as zf:
            unsafe: list[str] = []
            files: dict[str, zipfile.ZipInfo] = {}
            for member in zf.infolist():
                if isUnsafePath(member.filename):
                    unsafe.append(f"Unsafe path in zip archive: {member.filename!r}")
                elif (member.external_attr >> 16) & 0o170000 == 0o120000:
                    unsafe.append(f"Symlink not allowed in zip archive: {member.filename!r}")
                elif not member.is_dir():
                    files[PurePosixPath(member.filename.replace("\\", "/")).as_posix()] = member

            if unsafe:
                return PackValidation(id=fallbackId, sha256=digest, size=size, errors=tuple(unsafe))
            if not files:
                return PackValidation(id=fallbackId, sha256=digest, size=size, errors=("Zip archive is empty",))

            if "manifest.toml" in files:
                prefix, zipFallbackId = "", stemId
            else:
                topDirs = {p.split("/", 1)[0] for p in files if "/" in p}
                if any("/" not in p for p in files) or len(topDirs) != 1:
                    err = "Zip must contain manifest.toml at root or inside a single top-level <pack_id>/ folder"
                    return PackValidation(id=fallbackId, sha256=digest, size=size, errors=(err,))
                top = next(iter(topDirs))
                if f"{top}/manifest.toml" not in files:
                    err = f"Missing manifest.toml at zip root or {top}/manifest.toml"
                    return PackValidation(id=packId or top, sha256=digest, size=size, errors=(err,))
                prefix, zipFallbackId = f"{top}/", top

            manifestBytes = zf.read(files[f"{prefix}manifest.toml"])
    except zipfile.BadZipFile as e:
        return PackValidation(id=fallbackId, sha256=digest, size=size, errors=(f"Invalid zip archive: {e}",))

    return validateManifest(
        manifestBytes, packId, lambda rel: f"{prefix}{rel}" in files, reserved,
        fallbackId=zipFallbackId, sha256=digest, size=size,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a FeaturePack folder or release .zip archive")
    parser.add_argument("target", type=Path, help="Path to a pack folder or .zip archive")
    parser.add_argument("--id", dest="packId", help="Override pack ID (useful when zip filename contains a version)")
    parser.add_argument("--reserved", action="append", default=[], help="Reserved official pack IDs (comma-separated)")
    parser.add_argument("--json", action="store_true", dest="shouldPrintJson", help="Print index.json-compatible pack summary")
    args = parser.parse_args(argv)

    reserved = set(RESERVED_PACK_IDS)
    for item in args.reserved:
        reserved.update(part.strip() for part in item.split(",") if part.strip())

    result = validatePack(args.target, packId=args.packId, reservedIds=reserved)
    if not result.isValid:
        for err in result.errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    if args.shouldPrintJson:
        print(json.dumps(result.toIndexDict(), indent=2, ensure_ascii=False))
        return 0

    print(f"OK: {result.id} v{result.version}")
    rows = [
        ("name", result.name),
        ("author", result.author),
        ("entry", f"{result.entry} ({result.className})"),
        ("gdMinVersion", result.gdMinVersion),
        ("dependencies", ", ".join(result.dependencies)),
        ("tags", ", ".join(result.tags)),
        ("size", f"{result.size} bytes" if result.size else ""),
        ("sha256", result.sha256),
    ]
    for label, value in rows:
        if value:
            print(f"  {label:<13} {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
