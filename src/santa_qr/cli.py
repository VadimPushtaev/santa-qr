import argparse
import csv
import re
import sys
from pathlib import Path
from random import SystemRandom
from tempfile import TemporaryDirectory

import qrcode
from PIL import Image, ImageDraw, ImageFont
from qrcode.exceptions import DataOverflowError


def read_roster(path: Path) -> dict[str, str]:
    roster = {}
    seen = set()
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        header = [field.strip().casefold() for field in next(reader, [])]
        if sorted(header) not in (["name"], ["family", "name"]):
            raise ValueError("use a CSV header of 'name,family' or 'name'")
        for row in reader:
            if not row:
                continue
            if len(row) != len(header):
                raise ValueError(f"wrong number of fields on CSV line {reader.line_num}")
            fields = dict(zip(header, (value.strip() for value in row)))
            name = fields["name"]
            if not name or not name.isprintable():
                raise ValueError(f"invalid name on CSV line {reader.line_num}")
            if name.casefold() in seen:
                raise ValueError(f"duplicate name on CSV line {reader.line_num}")
            seen.add(name.casefold())
            roster[name] = fields.get("family", "").casefold()
    return roster


def draw(roster: dict[str, str]) -> dict[str, str]:
    if len(roster) < 2:
        raise ValueError("at least two participants are required")
    families: dict[str, list[str]] = {}
    groups = []
    for name, family in roster.items():
        if family:
            families.setdefault(family, []).append(name)
        else:
            groups.append([name])
    groups.extend(families.values())
    largest = max(map(len, groups))
    if largest * 2 > len(roster):
        raise ValueError("a family has more members than there are people outside it")

    random = SystemRandom()
    random.shuffle(groups)
    givers = []
    recipients = []
    for group in groups:
        random.shuffle(group)
        givers.extend(group)
        random.shuffle(group)
        recipients.extend(group)
    # Both the forward and backward distances are at least one full family
    # block, so a recipient cannot be in the giver's block, even at wraparound.
    shift = random.randint(largest, len(roster) - largest)
    return dict(zip(givers, recipients[shift:] + recipients[:shift]))


def save_card(giver: str, recipient: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, path: Path) -> None:
    qr = qrcode.make(recipient.encode("utf-8")).convert("RGB")
    left, top, right, bottom = font.getbbox(giver)
    width = max(qr.width, right - left + 32)
    caption_height = bottom - top + 32
    card = Image.new("RGB", (width, caption_height + qr.height), "white")
    label_x = (width - (right - left)) // 2 - left
    ImageDraw.Draw(card).text((label_x, 16 - top), giver, font=font, fill="black")
    card.paste(qr, ((width - qr.width) // 2, caption_height))
    card.save(path)


def write_cards(matches: dict[str, str], output: Path, font_path: Path | None) -> None:
    if output.exists() or output.is_symlink():
        raise ValueError(f"output already exists: {output}. Choose a new folder")
    if font_path:
        font = ImageFont.truetype(str(font_path), 28)
    else:
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", 28)
        except OSError:
            font = ImageFont.load_default(size=28)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        staging = Path(temp) / "cards"
        staging.mkdir()
        for number, giver in enumerate(sorted(matches, key=str.casefold), start=1):
            safe = re.sub(r'[^\w .-]', "_", giver)
            safe = safe.encode("utf-8")[:180].decode("utf-8", errors="ignore")
            save_card(giver, matches[giver], font, staging / f"{number:03d}-{safe}.png")
        staging.rename(output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Draw family-aware Secret Santa assignments.")
    parser.add_argument("roster", type=Path, help="CSV file with name and optional family columns")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--out", type=Path, metavar="FOLDER", help="new QR card folder (default: cards)")
    modes.add_argument("--text", action="store_true", help="reveal all assignments in the terminal")
    parser.add_argument("--font", type=Path, help="TrueType/OpenType font for giver labels")
    args = parser.parse_args(argv)
    try:
        roster = read_roster(args.roster)
        matches = draw(roster)
        if args.text:
            for giver in roster:
                print(f"{giver} -> {matches[giver]}")
        else:
            output = args.out or Path("cards")
            write_cards(matches, output, args.font)
            print(f"Wrote {len(matches)} QR cards to {output}")
    except DataOverflowError:
        print("Error: a name is too long to encode as a QR code", file=sys.stderr)
        return 1
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
