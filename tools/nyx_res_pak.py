#!/usr/bin/env python3

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
NYX_RES_SIZE = 0x63000
RESOURCE_SEGMENTS = (
    ("ubuntu_mono", 0x00000, 0x3A00),
    ("interui_20", 0x03A00, 0x3F00),
    ("interui_30", 0x07900, 0x8300),
    ("hekate_symbol_20", 0x0FC00, 0x4600),
    ("hekate_symbol_30", 0x14200, 0x9700),
    ("hekate_logo_span", 0x1D900, 0xE600),
    ("ctcaer_logo_span", 0x2BF00, 0xAF00),
    ("hekate_symbol_120", 0x36E00, 0x2C200),
)


class ResourcePackError(RuntimeError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def remove_tree(path: Path) -> None:
    if path.exists():
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()


def load_manifest(resources_dir: Path) -> dict[str, Any]:
    manifest_path = resources_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ResourcePackError(
            f"Manifest is missing: {manifest_path}. Run the extract command once."
        )

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ResourcePackError(f"Cannot read resource manifest: {error}") from error

    if manifest.get("format") != 1:
        raise ResourcePackError("Unsupported res.pak manifest format.")
    if manifest.get("total_size") != NYX_RES_SIZE:
        raise ResourcePackError("Unexpected res.pak size in manifest.")
    if len(manifest.get("segments", [])) != len(RESOURCE_SEGMENTS):
        raise ResourcePackError("Resource manifest has an unexpected segment count.")

    return manifest


def read_source_pack(input_path: Path) -> bytes:
    data = input_path.read_bytes()
    if len(data) != NYX_RES_SIZE:
        raise ResourcePackError(
            f"res.pak must be exactly {NYX_RES_SIZE} bytes, "
            f"but {input_path} has {len(data)} bytes."
        )
    return data


def extract_resources(
    input_path: Path, resources_dir: Path, overwrite: bool
) -> None:
    data = read_source_pack(input_path)

    if resources_dir.exists() and not overwrite:
        raise ResourcePackError(
            f"Resource directory already exists: {resources_dir}. "
            "Use --overwrite to replace it."
        )

    remove_tree(resources_dir)
    (resources_dir / "segments").mkdir(parents=True, exist_ok=True)

    segments = []
    for index, (name, offset, length) in enumerate(RESOURCE_SEGMENTS):
        blob = data[offset : offset + length]
        file_name = f"{index:02d}_{name}.bin"
        (resources_dir / "segments" / file_name).write_bytes(blob)
        segments.append(
            {
                "name": name,
                "offset": offset,
                "length": length,
                "file": f"segments/{file_name}",
                "sha256": sha256(blob),
            }
        )

    manifest = {
        "format": 1,
        "total_size": NYX_RES_SIZE,
        "sha256": sha256(data),
        "segments": segments,
    }
    (resources_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Extracted {len(segments)} resource spans to: {resources_dir}")
    print(f"Source SHA-256: {manifest['sha256']}")


def assemble_resources(resources_dir: Path) -> bytes:
    manifest = load_manifest(resources_dir)
    package = bytearray(NYX_RES_SIZE)
    occupied = bytearray(NYX_RES_SIZE)

    for index, ((expected_name, expected_offset, expected_length), segment) in (
        enumerate(zip(RESOURCE_SEGMENTS, manifest["segments"]))
    ):
        if (
            segment.get("name") != expected_name
            or segment.get("offset") != expected_offset
            or segment.get("length") != expected_length
        ):
            raise ResourcePackError(
                f"Segment {index} does not match the Nyx resource layout."
            )

        relative_file = segment.get("file")
        if not isinstance(relative_file, str):
            raise ResourcePackError(f"Segment {index} has no valid file path.")

        file_path = resources_dir / relative_file
        try:
            blob = file_path.read_bytes()
        except OSError as error:
            raise ResourcePackError(f"Cannot read {file_path}: {error}") from error

        if len(blob) != expected_length:
            raise ResourcePackError(
                f"{file_path} has {len(blob)} bytes; expected {expected_length}."
            )
        if sha256(blob) != segment.get("sha256"):
            raise ResourcePackError(f"Checksum mismatch: {file_path}")

        if any(occupied[expected_offset : expected_offset + expected_length]):
            raise ResourcePackError(f"Segment overlap at 0x{expected_offset:X}.")

        package[expected_offset : expected_offset + expected_length] = blob
        occupied[expected_offset : expected_offset + expected_length] = (
            b"\x01" * expected_length
        )

    if not all(occupied):
        raise ResourcePackError("Resource layout contains unfilled ranges.")

    data = bytes(package)
    expected_package_hash = manifest.get("sha256")
    actual_package_hash = sha256(data)
    if expected_package_hash and actual_package_hash != expected_package_hash:
        raise ResourcePackError(
            "Assembled res.pak checksum does not match the manifest."
        )

    return data


def build_resources(
    resources_dir: Path, output_path: Path, overwrite: bool
) -> None:
    data = assemble_resources(resources_dir)

    if output_path.exists() and not overwrite:
        raise ResourcePackError(
            f"Output already exists: {output_path}. Use --overwrite to replace it."
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary_path.write_bytes(data)
    temporary_path.replace(output_path)
    print(f"Built: {output_path}")
    print(f"SHA-256: {sha256(data)}")


def verify_resources(input_path: Path, resources_dir: Path) -> None:
    expected = assemble_resources(resources_dir)
    actual = read_source_pack(input_path)
    if actual != expected:
        raise ResourcePackError(f"res.pak differs from the manifest: {input_path}")
    print(f"Verified: {input_path}")
    print(f"SHA-256: {sha256(actual)}")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract, rebuild and verify the Nyx res.pak resource package."
    )
    subcommands = parser.add_subparsers(dest="command", required=True)

    extract = subcommands.add_parser(
        "extract", help="Split an existing res.pak into reproducible source spans."
    )
    extract.add_argument("--input", type=Path, required=True)
    extract.add_argument(
        "--resources",
        type=Path,
        default=REPOSITORY_ROOT / "res" / "nyx_pak",
        help="Destination resource directory.",
    )
    extract.add_argument("--overwrite", action="store_true")

    build = subcommands.add_parser(
        "build", help="Rebuild output/res.pak from extracted resources."
    )
    build.add_argument(
        "--resources", type=Path, default=REPOSITORY_ROOT / "res" / "nyx_pak"
    )
    build.add_argument(
        "--output", type=Path, default=REPOSITORY_ROOT / "output" / "res.pak"
    )
    build.add_argument("--overwrite", action="store_true")

    verify = subcommands.add_parser(
        "verify", help="Verify a res.pak byte-for-byte against its manifest."
    )
    verify.add_argument("--input", type=Path, required=True)
    verify.add_argument(
        "--resources", type=Path, default=REPOSITORY_ROOT / "res" / "nyx_pak"
    )

    return parser.parse_args()


def main() -> int:
    try:
        arguments = parse_arguments()
        if arguments.command == "extract":
            extract_resources(
                arguments.input.resolve(),
                arguments.resources.resolve(),
                arguments.overwrite,
            )
        elif arguments.command == "build":
            build_resources(
                arguments.resources.resolve(),
                arguments.output.resolve(),
                arguments.overwrite,
            )
        else:
            verify_resources(
                arguments.input.resolve(), arguments.resources.resolve()
            )
        return 0
    except (OSError, ResourcePackError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
