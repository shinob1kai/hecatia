from argparse import ArgumentParser
from pathlib import Path
import struct
import sys

try:
    from PIL import Image, ImageOps
except ModuleNotFoundError as error:
    if error.name != "PIL":
        raise
    print(
        "Fehler: Pillow ist nicht installiert.\n"
        "Installiere die Abhängigkeit mit:\n"
        r"  .\.venv\Scripts\python.exe -m pip install -r requirements.txt",
        file=sys.stderr,
    )
    raise SystemExit(1)


OUTPUT_DIR = Path(r"C:\Users\Kai\Pictures\hekate_bmp")
BOOTLOGO_MAX_SIZE = (720, 1280)


def bmp_bits_per_pixel(path: Path) -> int:
    with path.open("rb") as file:
        header = file.read(30)
    if len(header) < 30 or header[:2] != b"BM":
        raise ValueError("Keine gültige BMP-Datei")
    return struct.unpack_from("<H", header, 28)[0]


def prepare_bootlogo(image: Image.Image) -> Image.Image:
    image = ImageOps.exif_transpose(image).convert("RGBA")

    if image.width > image.height:
        image = image.rotate(90, expand=True)

    image.thumbnail(BOOTLOGO_MAX_SIZE, Image.Resampling.LANCZOS)
    return image


def prepare_background(image: Image.Image) -> Image.Image:
    return image.convert("RGBA")


def convert_image(source: Path, mode: str) -> Path:
    if not source.is_file():
        raise FileNotFoundError(f"Datei nicht gefunden: {source}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT_DIR / f"{source.stem}.bmp"

    with Image.open(source) as original:
        original_size = original.size
        image = (
            prepare_bootlogo(original)
            if mode == "1"
            else prepare_background(original)
        )

        image.save(destination, format="BMP")

    bpp = bmp_bits_per_pixel(destination)
    if bpp != 32:
        destination.unlink(missing_ok=True)
        raise RuntimeError(f"BMP wurde mit {bpp} Bit statt 32 Bit gespeichert")

    mode_name = "Bootlogo" if mode == "1" else "Background"
    operation = (
        "Querformat 90° gegen den Uhrzeigersinn gedreht und ggf. verkleinert"
        if mode == "1"
        else "Rotation und Abmessungen unverändert"
    )
    print(
        f"OK: {source.name} | {mode_name}\n"
        f"    {original_size[0]}x{original_size[1]}"
        f" -> {image.width}x{image.height} | {bpp}-Bit BMP\n"
        f"    {operation}\n"
        f"    {destination}"
    )

    return destination


def read_arguments() -> tuple[Path, str]:
    parser = ArgumentParser(
        description="Konvertiert ein Bild in ein Hekate-kompatibles 32-Bit-BMP."
    )
    parser.add_argument("datei", nargs="?", help="Pfad zur Bilddatei")
    parser.add_argument(
        "modus",
        nargs="?",
        choices=("1", "2"),
        help="1 = Bootlogo, 2 = Background",
    )
    args = parser.parse_args()

    file_value = args.datei
    if not file_value:
        file_value = input("Bilddatei: ").strip()

    mode = args.modus
    if not mode:
        print("Modus: 1 = Bootlogo, 2 = Background")
        mode = input("Auswahl [1/2]: ").strip()

    if mode not in ("1", "2"):
        raise ValueError("Ungültiger Modus. Bitte 1 oder 2 angeben.")

    source = Path(file_value.strip().strip('"').strip("'")).expanduser()
    if not str(source):
        raise ValueError("Keine Datei angegeben.")

    return source, mode


def main() -> int:
    print("Hekate BMP-Konverter")
    print("Verwendung: python hekate_bmp_converter.py <datei> <1|2>")
    print(f"Ausgabeordner: {OUTPUT_DIR}\n")

    try:
        source, mode = read_arguments()
        convert_image(source, mode)
        return 0
    except (FileNotFoundError, ValueError, OSError) as error:
        print(f"FEHLER: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nAbgebrochen.")
        raise SystemExit(1)
