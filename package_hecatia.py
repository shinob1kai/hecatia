#!/usr/bin/env python3

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import string
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any


REPOSITORY_ROOT = Path(__file__).resolve().parent
DEFAULT_OUTPUT = REPOSITORY_ROOT / "dist" / "Hecatia-SD"
MINIMUM_RESOURCE_PACKAGE_SIZE = 256 * 1024


class PackagingError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_bmp_32(path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        header = file.read(30)

    if len(header) < 30 or header[:2] != b"BM":
        raise PackagingError(f"Invalid BMP: {path}")

    bits_per_pixel = struct.unpack_from("<H", header, 28)[0]
    if bits_per_pixel != 32:
        raise PackagingError(
            f"{path} must be a 32-bit BMP, but is {bits_per_pixel}-bit."
        )

    width, height = struct.unpack_from("<ii", header, 18)
    return width, abs(height)


def payload_version(path: Path) -> str:
    data = path.read_bytes()
    if len(data) < 0x120 or data[0x118:0x11C] != b"ICTC":
        raise PackagingError(f"{path} is not a Hekate/Hecatia loader payload.")

    major, minor, hotfix, release = data[0x11C:0x120]
    suffix = chr(release) if release else ""
    return f"{chr(major)}.{chr(minor)}.{chr(hotfix)}{suffix}"


def source_sd_from_res_pak(res_pak: Path) -> Path | None:
    resolved = res_pak.resolve()
    if (
        resolved.parent.name.lower() == "sys"
        and resolved.parent.parent.name.lower() == "bootloader"
    ):
        return resolved.parent.parent.parent
    return None


def discover_res_pak(
    explicit_res_pak: Path | None, source_sd: Path | None
) -> tuple[Path, Path | None]:
    candidates: list[Path] = []

    if explicit_res_pak:
        candidates.append(explicit_res_pak)
    if source_sd:
        candidates.append(source_sd / "bootloader" / "sys" / "res.pak")

    environment_path = os.environ.get("HECATIA_RES_PAK")
    if environment_path:
        candidates.append(Path(environment_path).expanduser())

    candidates.extend(
        (
            REPOSITORY_ROOT / "output" / "res.pak",
            REPOSITORY_ROOT / "res.pak",
            REPOSITORY_ROOT / "res" / "res.pak",
        )
    )

    if os.name == "nt":
        candidates.extend(
            Path(f"{drive}:\\bootloader\\sys\\res.pak")
            for drive in string.ascii_uppercase
        )

    unique_candidates: dict[str, Path] = {}
    for candidate in candidates:
        candidate = candidate.expanduser()
        key = str(candidate).lower()
        unique_candidates.setdefault(key, candidate)

    for candidate in unique_candidates.values():
        if candidate.is_file():
            return candidate.resolve(), source_sd_from_res_pak(candidate)

    requested = (
        str(explicit_res_pak)
        if explicit_res_pak
        else r"<SD-Laufwerk>\bootloader\sys\res.pak"
    )
    raise PackagingError(
        "res.pak was not found. Connect the Switch SD card or specify it, for "
        f'example:\n  python package_hecatia.py --res-pak "{requested}"\n'
        "For a reproducible local resource build, extract it once:\n"
        "  python tools/nyx_res_pak.py extract --input "
        '"<existing res.pak>"'
    )


def build_repository_res_pak() -> Path | None:
    manifest_path = REPOSITORY_ROOT / "res" / "nyx_pak" / "manifest.json"
    if not manifest_path.is_file():
        return None

    tool_path = REPOSITORY_ROOT / "tools" / "nyx_res_pak.py"
    output_path = REPOSITORY_ROOT / "output" / "res.pak"
    command = [
        sys.executable,
        str(tool_path),
        "build",
        "--resources",
        str(manifest_path.parent),
        "--output",
        str(output_path),
        "--overwrite",
    ]
    try:
        subprocess.run(
            command,
            cwd=REPOSITORY_ROOT,
            check=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise PackagingError(
            f"Failed to rebuild output/res.pak from res/nyx_pak: {error}"
        ) from error

    return output_path

def copy_file(
    source: Path,
    target: Path,
    records: list[dict[str, Any]],
) -> None:
    if not source.is_file():
        raise PackagingError(f"Required source file is missing: {source}")

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    records.append(
        {
            "path": target.as_posix(),
            "size": target.stat().st_size,
            "sha256": sha256(target),
        }
    )


def copy_optional_tree(
    source: Path,
    target: Path,
    records: list[dict[str, Any]],
) -> bool:
    if not source.is_dir():
        return False

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target)
    for file_path in sorted(target.rglob("*")):
        if file_path.is_file():
            records.append(
                {
                    "path": file_path.as_posix(),
                    "size": file_path.stat().st_size,
                    "sha256": sha256(file_path),
                }
            )
    return True


def relative_record_paths(
    staging_root: Path, records: list[dict[str, Any]]
) -> None:
    for record in records:
        absolute_path = Path(record["path"])
        try:
            record["path"] = absolute_path.relative_to(staging_root).as_posix()
        except ValueError as error:
            raise PackagingError(
                f"Package record is outside staging directory: {absolute_path}"
            ) from error


def write_package_readme(
    staging_root: Path,
    version: str,
    source_sd: Path | None,
    warnings: list[str],
    config_included: bool,
) -> None:
    optional_modules = (
        f"Zusätzliche Systemmodule kamen von: {source_sd}\n"
        if source_sd
        else ""
    )
    warning_text = ""
    if warnings:
        warning_text = "\nHinweise:\n- " + "\n- ".join(warnings) + "\n"

    config_text = (
        "Die ausdrücklich angegebene hekate_ipl.ini ist im Paket enthalten.\n"
        if config_included
        else (
            "Dieses Paket kopiert absichtlich keine persönliche "
            "bootloader/hekate_ipl.ini und keine nyx.ini. Bestehende "
            "Konfigurationen bleiben so erhalten.\n"
        )
    )
    text = (
        "HECATIA SD-Kartenpaket\n"
        "======================\n\n"
        f"Hecatia/Hekate-Version: {version}\n"
        f"{optional_modules}\n"
        "Installation:\n"
        "1. Sichere die vorhandene bootloader-Konfiguration auf der SD-Karte.\n"
        "2. Öffne diesen Ordner und kopiere seinen gesamten Inhalt direkt in\n"
        "   das Root-Verzeichnis der SD-Karte.\n"
        "3. Das Paket enthält payload.bin und bootloader/update.bin mit dem\n"
        "   identischen Hecatia-Build.\n\n"
        f"{config_text}"
        "Hecatia erzeugt fehlende\n"
        "Konfigurationsdateien bei Bedarf mit Standardwerten.\n"
        f"{warning_text}"
    )
    (staging_root / "HECATIA_PACKAGE.txt").write_text(
        text, encoding="utf-8", newline="\n"
    )


def create_zip(package_root: Path, zip_path: Path, overwrite: bool) -> None:
    if zip_path.exists() and not overwrite:
        raise PackagingError(
            f"ZIP already exists: {zip_path}. Use --overwrite to replace it."
        )
    if zip_path.exists():
        zip_path.unlink()

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(
        zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9
    ) as archive:
        for path in sorted(package_root.rglob("*")):
            archive.write(path, path.relative_to(package_root).as_posix())


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Erzeugt einen Ordner, dessen Inhalt direkt ins Root der "
            "Switch-SD-Karte kopiert werden kann."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Zielordner (Standard: {DEFAULT_OUTPUT})",
    )
    parser.add_argument(
        "--res-pak",
        type=Path,
        help="Pfad zur Nyx res.pak, z. B. E:\\bootloader\\sys\\res.pak",
    )
    parser.add_argument(
        "--source-sd",
        type=Path,
        help=(
            "Optionales SD-Root für res.pak sowie thk.bin/emummc.kipm "
            "und L4T-Ressourcen."
        ),
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Optional: hekate_ipl.ini, die als aktive Konfiguration kopiert wird.",
    )
    parser.add_argument(
        "--no-sd-extras",
        action="store_true",
        help="Keine optionalen Systemmodule aus der Quell-SD übernehmen.",
    )
    parser.add_argument(
        "--zip",
        action="store_true",
        help="Zusätzlich ein ZIP mit dem SD-Root-Inhalt erstellen.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Vorhandenen Ausgabeordner und gleichnamiges ZIP ersetzen.",
    )
    return parser.parse_args()


def build_package(arguments: argparse.Namespace) -> Path:
    output = arguments.output.expanduser().resolve()
    zip_path = output.parent / f"{output.name}.zip"
    if output == REPOSITORY_ROOT.resolve() or output == Path(output.anchor):
        raise PackagingError(f"Unsafe package output path: {output}")
    if output.exists() and not arguments.overwrite:
        raise PackagingError(
            f"Output already exists: {output}. Use --overwrite to replace it."
        )
    if arguments.zip and zip_path.exists() and not arguments.overwrite:
        raise PackagingError(
            f"ZIP already exists: {zip_path}. Use --overwrite to replace it."
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    staging_root = Path(
        tempfile.mkdtemp(prefix=f".{output.name}-", dir=output.parent)
    )
    records: list[dict[str, Any]] = []
    warnings: list[str] = []

    try:
        hekate_bin = REPOSITORY_ROOT / "output" / "hekate.bin"
        version = payload_version(hekate_bin)
        validate_bmp_32(REPOSITORY_ROOT / "bootloader" / "bootlogo.bmp")
        validate_bmp_32(REPOSITORY_ROOT / "res" / "background" / "background.bmp")

        if not arguments.res_pak and not arguments.source_sd:
            build_repository_res_pak()
        res_pak, inferred_sd_root = discover_res_pak(
            arguments.res_pak, arguments.source_sd
        )
        if res_pak.stat().st_size < MINIMUM_RESOURCE_PACKAGE_SIZE:
            raise PackagingError(
                f"res.pak is unexpectedly small: {res_pak} "
                f"({res_pak.stat().st_size} bytes)."
            )

        source_sd = (
            arguments.source_sd.expanduser().resolve()
            if arguments.source_sd
            else inferred_sd_root
        )

        copy_file(hekate_bin, staging_root / "payload.bin", records)
        copy_file(
            hekate_bin,
            staging_root / "bootloader" / "update.bin",
            records,
        )

        for output_name in (
            "nyx.bin",
            "libsys_lp0.bso",
            "libsys_minerva.bso",
        ):
            copy_file(
                REPOSITORY_ROOT / "output" / output_name,
                staging_root / "bootloader" / "sys" / output_name,
                records,
            )

        copy_file(
            res_pak,
            staging_root / "bootloader" / "sys" / "res.pak",
            records,
        )
        copy_file(
            REPOSITORY_ROOT / "bootloader" / "bootlogo.bmp",
            staging_root / "bootloader" / "bootlogo.bmp",
            records,
        )

        for resource_path in sorted(
            (REPOSITORY_ROOT / "nyx" / "resources").glob("*.bmp")
        ):
            validate_bmp_32(resource_path)
            copy_file(
                resource_path,
                staging_root / "bootloader" / "res" / resource_path.name,
                records,
            )

        copy_file(
            REPOSITORY_ROOT / "res" / "background" / "background.bmp",
            staging_root / "bootloader" / "res" / "background.bmp",
            records,
        )
        copy_file(
            REPOSITORY_ROOT / "res" / "hekate_ipl_template.ini",
            staging_root / "bootloader" / "hekate_ipl_template.ini",
            records,
        )
        copy_file(
            REPOSITORY_ROOT / "res" / "patches_template.ini",
            staging_root / "bootloader" / "patches_template.ini",
            records,
        )

        for optional_directory in ("ini", "payloads", "logos"):
            (staging_root / "bootloader" / optional_directory).mkdir(
                parents=True, exist_ok=True
            )

        if arguments.config:
            copy_file(
                arguments.config.expanduser().resolve(),
                staging_root / "bootloader" / "hekate_ipl.ini",
                records,
            )

        if source_sd and not arguments.no_sd_extras:
            copied_extras: list[str] = []
            for module_name in ("emummc.kipm", "thk.bin"):
                external_module = (
                    source_sd / "bootloader" / "sys" / module_name
                )
                if external_module.is_file():
                    copy_file(
                        external_module,
                        staging_root
                        / "bootloader"
                        / "sys"
                        / module_name,
                        records,
                    )
                    copied_extras.append(module_name)

            l4t_source = source_sd / "bootloader" / "sys" / "l4t"
            if copy_optional_tree(
                l4t_source,
                staging_root / "bootloader" / "sys" / "l4t",
                records,
            ):
                copied_extras.append("l4t/")

            if "emummc.kipm" not in copied_extras:
                warnings.append(
                    "emummc.kipm was not found; emuMMC boot support may be "
                    "unavailable."
                )
            if "thk.bin" not in copied_extras:
                warnings.append(
                    "thk.bin was not found; affected TSEC boot paths may be "
                    "unavailable."
                )
        else:
            warnings.append(
                "Optional SD system modules were not copied. Supply "
                "--source-sd <SD-root> to include emummc.kipm, thk.bin and l4t/."
            )

        write_package_readme(
            staging_root,
            version,
            source_sd,
            warnings,
            arguments.config is not None,
        )

        relative_record_paths(staging_root, records)
        manifest = {
            "package": "Hecatia-SD",
            "hekate_base_version": version,
            "source_res_pak": str(res_pak),
            "source_sd": str(source_sd) if source_sd else None,
            "files": sorted(records, key=lambda item: item["path"]),
            "warnings": warnings,
        }
        (staging_root / "HECATIA_MANIFEST.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        if output.exists():
            if output.is_dir() and not output.is_symlink():
                shutil.rmtree(output)
            else:
                output.unlink()
        staging_root.replace(output)

    except Exception:
        if staging_root.exists():
            shutil.rmtree(staging_root)
        raise

    if arguments.zip:
        create_zip(output, zip_path, arguments.overwrite)
        print(f"ZIP created: {zip_path}")

    print(f"Package created: {output}")
    print("Copy the contents of the package folder into the SD card root.")
    for warning in warnings:
        print(f"Warning: {warning}")

    return output


def main() -> int:
    try:
        build_package(parse_arguments())
        return 0
    except (PackagingError, OSError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
