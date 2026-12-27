from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from scripts.validate_pack import RESERVED_PACK_IDS, main, validatePack

VALID_MANIFEST = """\
[pack]
entry = "pack.py"
class = "SamplePack"
version = "4.7.1.1"
gdMinVersion = "4.6.0"
dependencies = ["http_pack"]
name = "示例功能包"
author = "Tester"
summary = "用于验证功能包结构"
tags = ["工具", "测试"]
homepage = "https://example.com/sample_pack"
icon = "icon.png"
"""


def buildZip(zipPath: Path, files: dict[str, str | bytes]) -> Path:
    with zipfile.ZipFile(zipPath, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files.items():
            zf.writestr(name, content)
    return zipPath


def test_validate_local_folder_succeeds(tmp_path: Path):
    packDir = tmp_path / "sample_pack"
    packDir.mkdir()
    (packDir / "manifest.toml").write_text(VALID_MANIFEST, encoding="utf-8")
    (packDir / "pack.py").write_text("class SamplePack: pass\n", encoding="utf-8")

    result = validatePack(packDir)

    assert result.isValid
    assert result.id == "sample_pack"
    assert result.version == "4.7.1.1"
    assert result.dependencies == ("http_pack",)
    assert result.sha256 == ""
    assert result.size == 0


def test_validate_flat_zip_computes_sha256_and_size(tmp_path: Path):
    zipPath = buildZip(
        tmp_path / "sample_pack.zip",
        {"manifest.toml": VALID_MANIFEST, "pack.py": "class SamplePack: pass\n"},
    )

    result = validatePack(zipPath)

    assert result.isValid
    assert result.id == "sample_pack"
    assert result.size == zipPath.stat().st_size
    assert result.sha256 == hashlib.sha256(zipPath.read_bytes()).hexdigest()


def test_validate_single_nested_zip_uses_top_folder_id(tmp_path: Path):
    zipPath = buildZip(
        tmp_path / "sample_pack-v4.7.1.1.zip",
        {
            "sample_pack/manifest.toml": VALID_MANIFEST,
            "sample_pack/pack.py": "class SamplePack: pass\n",
        },
    )

    result = validatePack(zipPath)

    assert result.isValid
    assert result.id == "sample_pack"
    assert result.className == "SamplePack"


def test_validate_versioned_flat_zip_and_manifest_id(tmp_path: Path):
    versionedZip = buildZip(
        tmp_path / "multi_wan_pack-0.1.1.zip",
        {"manifest.toml": VALID_MANIFEST, "pack.py": "class SamplePack: pass\n"},
    )
    versionedResult = validatePack(versionedZip)
    assert versionedResult.isValid
    assert versionedResult.id == "multi_wan_pack"

    manifestWithId = VALID_MANIFEST.replace("[pack]\n", '[pack]\nid = "fnos_pack"\n', 1)
    customNameZip = buildZip(
        tmp_path / "release-v4.7.1.1.zip",
        {"manifest.toml": manifestWithId, "pack.py": "class SamplePack: pass\n"},
    )
    manifestIdResult = validatePack(customNameZip)
    assert manifestIdResult.isValid
    assert manifestIdResult.id == "fnos_pack"


def test_validate_rejects_zip_slip_paths(tmp_path: Path):
    traversalZip = buildZip(
        tmp_path / "traversal.zip",
        {
            "manifest.toml": VALID_MANIFEST,
            "pack.py": "",
            "../escape.py": "evil",
        },
    )
    absoluteZip = buildZip(
        tmp_path / "absolute.zip",
        {
            "manifest.toml": VALID_MANIFEST,
            "pack.py": "",
            "/etc/passwd": "evil",
        },
    )
    driveZip = buildZip(
        tmp_path / "drive.zip",
        {
            "manifest.toml": VALID_MANIFEST,
            "pack.py": "",
            "C:\\Windows\\evil.py": "evil",
        },
    )

    for badZip in (traversalZip, absoluteZip, driveZip):
        result = validatePack(badZip)
        assert not result.isValid
        assert any("Unsafe path" in err for err in result.errors)


def test_validate_rejects_missing_entry(tmp_path: Path):
    zipPath = buildZip(
        tmp_path / "missing_entry.zip",
        {"manifest.toml": VALID_MANIFEST},
    )

    result = validatePack(zipPath)

    assert not result.isValid
    assert any("entry file not found" in err for err in result.errors)


def test_validate_rejects_official_id_collision(tmp_path: Path):
    assert "http_pack" in RESERVED_PACK_IDS
    assert len(RESERVED_PACK_IDS) == 13
    zipPath = buildZip(
        tmp_path / "http_pack.zip",
        {"manifest.toml": VALID_MANIFEST, "pack.py": ""},
    )

    result = validatePack(zipPath)

    assert not result.isValid
    assert any("collides with an official FeaturePack" in err for err in result.errors)


def test_validate_rejects_bad_manifest(tmp_path: Path):
    brokenToml = buildZip(
        tmp_path / "broken.zip",
        {"manifest.toml": "[pack\ninvalid", "pack.py": ""},
    )
    badFields = buildZip(
        tmp_path / "bad_fields.zip",
        {
            "manifest.toml": """\
[pack]
entry = "pack.py"
class = "123Invalid"
version = "not-a-version"
gdMinVersion = "1..2"
dependencies = ["bad-id"]
tags = "not-a-list"
author = 42
""",
            "pack.py": "",
        },
    )

    brokenResult = validatePack(brokenToml)
    assert not brokenResult.isValid
    assert any("Invalid manifest.toml" in err for err in brokenResult.errors)

    fieldsResult = validatePack(badFields)
    assert not fieldsResult.isValid
    joined = "\n".join(fieldsResult.errors)
    assert "[pack].class" in joined
    assert "[pack].version" in joined
    assert "[pack].gdMinVersion" in joined
    assert "[pack].dependencies" in joined
    assert "[pack].tags" in joined
    assert "[pack].author" in joined


def test_validate_rejects_ambiguous_zip_layout(tmp_path: Path):
    zipPath = buildZip(
        tmp_path / "multi_root.zip",
        {
            "pack_a/manifest.toml": VALID_MANIFEST,
            "pack_a/pack.py": "",
            "pack_b/extra.txt": "stray",
        },
    )

    result = validatePack(zipPath)

    assert not result.isValid
    assert any("single top-level" in err for err in result.errors)


def test_cli_json_outputs_index_schema(tmp_path: Path, capsys):
    zipPath = buildZip(
        tmp_path / "fnos_pack-4.7.1.1.zip",
        {"manifest.toml": VALID_MANIFEST, "pack.py": "class SamplePack: pass\n"},
    )

    exitCode = main([str(zipPath), "--id", "fnos_pack", "--json"])
    captured = capsys.readouterr()

    assert exitCode == 0
    assert captured.err == ""
    data = json.loads(captured.out)
    assert data == {
        "id": "fnos_pack",
        "name": "示例功能包",
        "author": "Tester",
        "summary": "用于验证功能包结构",
        "version": "4.7.1.1",
        "gdMinVersion": "4.6.0",
        "dependencies": ["http_pack"],
        "tags": ["工具", "测试"],
        "homepage": "https://example.com/sample_pack",
        "icon": "icon.png",
        "sha256": hashlib.sha256(zipPath.read_bytes()).hexdigest(),
        "size": zipPath.stat().st_size,
    }


def test_cli_reserved_flag_rejects_custom_reserved_id(tmp_path: Path, capsys):
    zipPath = buildZip(
        tmp_path / "custom_official.zip",
        {"manifest.toml": VALID_MANIFEST, "pack.py": ""},
    )

    exitCode = main([str(zipPath), "--reserved", "custom_official"])
    captured = capsys.readouterr()

    assert exitCode == 1
    assert "collides with an official FeaturePack" in captured.err
