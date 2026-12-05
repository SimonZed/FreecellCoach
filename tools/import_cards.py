#!/usr/bin/env python3
"""Import the 52 cards from SVGCards into ``static/cards``.

Source
------
Project: https://github.com/saulspatz/SVGCards
Commit:  f8df28774736ea2545fc8e7fb693eb55ce031945
Folder:  Decks/Horizontal2/svgs (side-by-side indices, two colors)
License: public domain (figures by Byron Knoll, public domain).

The script can download exactly this commit or read a local copy:

    python tools/import_cards.py
    python tools/import_cards.py --source-dir /path/to/SVGCards
    python tools/import_cards.py --source-dir /path/to/Decks/Horizontal2/svgs
    python tools/import_cards.py --indices EN

Processing
----------
- rename ``clubAce.svg`` → ``AC.svg``, ``heart10.svg`` → ``TH.svg``, etc.;
- in ``FR`` mode, replace the contents of J/Q/K ``<text>`` elements with
  V/D/R in both corners, without touching other text;
- optimize SVG with scour (precision 6, unrounded transformations);
- remove width/height from the root <svg>, keeping viewBox;
- if an SVG stays above 250 KiB, export a 420×630 PNG (2×) with resvg-py,
  then delete the old SVG for the same code;
- verify the total budget: less than 3 MiB for the 52 cards;
- ``static/cards/formats.json`` records the extension actually used;
- ``static/cards/CREDITS.md`` documents the source and the figures;
- the existing ``static/cards/back.svg`` is never modified.

Tool dependencies: ``scour`` and ``resvg-py`` (see requirements-dev.txt).
"""

from __future__ import annotations

import argparse
import io
import json
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = ROOT / "static" / "cards"

SOURCE_REPO = "https://github.com/saulspatz/SVGCards"
SOURCE_COMMIT = "f8df28774736ea2545fc8e7fb693eb55ce031945"
SOURCE_SUBDIR = "Decks/Horizontal2/svgs"
SOURCE_RAW = (
    "https://raw.githubusercontent.com/saulspatz/SVGCards/"
    f"{SOURCE_COMMIT}/{SOURCE_SUBDIR}/"
)
SOURCE_LICENSE = "public domain"
FIGURES_CREDIT = "Byron Knoll (public domain)"

CARD_LIMIT = 250 * 1024
TOTAL_LIMIT = 3 * 1024 * 1024
INDICES = "EN"  # "FR" (V/D/R) or "EN" (J/Q/K)

SUITS = (
    ("club", "C"),
    ("diamond", "D"),
    ("heart", "H"),
    ("spade", "S"),
)
RANKS = (
    ("Ace", "A"),
    ("2", "2"),
    ("3", "3"),
    ("4", "4"),
    ("5", "5"),
    ("6", "6"),
    ("7", "7"),
    ("8", "8"),
    ("9", "9"),
    ("10", "T"),
    ("Jack", "J"),
    ("Queen", "Q"),
    ("King", "K"),
)
FRENCH_INDICES = {"J": "V", "Q": "D", "K": "R"}
TEXT_RE = re.compile(r"<text\b[^>]*>.*?</text>", re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")
ROOT_SVG_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)


@dataclass
class CardAsset:
    code: str
    source_name: str
    svg: bytes
    png: bytes | None = None
    output_format: str = "svg"

    @property
    def output_size(self) -> int:
        if self.output_format == "png" and self.png is not None:
            return len(self.png)
        return len(self.svg)


def _download(name: str) -> bytes:
    request = urllib.request.Request(
        SOURCE_RAW + name,
        headers={"User-Agent": "FreeCellCoach-card-importer/1.0"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def _resolve_source_dir(source_dir: Path | None) -> Path | None:
    if source_dir is None:
        return None
    candidate = source_dir.expanduser().resolve()
    nested = candidate / SOURCE_SUBDIR
    if nested.is_dir():
        candidate = nested
    if not candidate.is_dir():
        raise SystemExit(f"Source directory not found: {candidate}")
    return candidate


def _read_source(source_dir: Path | None, name: str) -> bytes:
    if source_dir is None:
        return _download(name)
    path = source_dir / name
    if not path.is_file():
        raise SystemExit(f"Missing source file: {path}")
    return path.read_bytes()


def localize_indices(svg_text: str, indices: str) -> str:
    """Replace only J/Q/K indices in ``<text>`` elements."""
    if indices.upper() != "FR":
        return svg_text

    def replace_text(match: re.Match[str]) -> str:
        block = match.group(0)
        plain = TAG_RE.sub("", block).strip()
        replacement = FRENCH_INDICES.get(plain)
        if replacement is None:
            return block
        # Text can be direct or inside a <tspan>. Replace only the occurrence
        # carried by this <text> block, never another text.
        return re.sub(
            rf"(>\s*){re.escape(plain)}(\s*<)",
            rf"\g<1>{replacement}\g<2>",
            block,
            count=1,
        )

    return TEXT_RE.sub(replace_text, svg_text)


def strip_root_dimensions(svg_text: str) -> str:
    """Remove width/height from the root <svg> tag, keeping viewBox.

    Cards must always fill their CSS container; an intrinsic width of 210 px
    would prevent them from adapting to cells, foundations and mini-positions.
    """
    def replace_root(match: re.Match[str]) -> str:
        root = match.group(0)
        return re.sub(r'\s(?:width|height)="[^"]*"', "", root, flags=re.IGNORECASE)

    return ROOT_SVG_RE.sub(replace_root, svg_text, count=1)


def optimize_svg(svg_text: str) -> bytes:
    """Optimize an SVG with scour while preserving faithful rendering."""
    try:
        import scour.scour as scour
    except ImportError as exc:  # pragma: no cover - tool dependency
        raise SystemExit(
            "scour is required: python -m pip install -r requirements-dev.txt"
        ) from exc

    options = scour.generateDefaultOptions()
    # Never round index transformations: scale(1.0396…) used to become
    # scale(1 .96), which shifted red figures off the card.
    options.digits = 6
    options.cdigits = 6
    options.strip_comments = True
    options.remove_metadata = True
    options.remove_titles = True
    options.remove_descriptions = True
    options.shorten_ids = True
    options.keep_editor_data = False
    options.indent_type = "none"
    options.newlines = False
    options.enable_viewboxing = False
    optimized = scour.scourString(svg_text, options)
    return strip_root_dimensions(optimized).encode("utf-8")


def _compress_png(data: bytes) -> bytes:
    """Shrink a PNG if needed without changing its dimensions."""
    if len(data) <= CARD_LIMIT:
        return data
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - optional dependency
        return data
    image = Image.open(io.BytesIO(data)).convert("RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def render_png(svg_text: str) -> bytes:
    """Render the SVG to a 420×630 PNG (2× the 210×315 format)."""
    try:
        import resvg_py
    except ImportError as exc:  # pragma: no cover - tool dependency
        raise SystemExit(
            "resvg-py is required: python -m pip install -r requirements-dev.txt"
        ) from exc
    return _compress_png(
        resvg_py.svg_to_bytes(svg_string=svg_text, width=420, height=630)
    )


def _source_pairs() -> list[tuple[str, str, str]]:
    return [
        (f"{suit_name}{rank_name}.svg", rank, suit)
        for suit_name, suit in SUITS
        for rank_name, rank in RANKS
    ]


def build_assets(
    source_dir: Path | None,
    *,
    indices: str = "FR",
    verbose: bool = True,
) -> list[CardAsset]:
    assets: list[CardAsset] = []
    for index, (source_name, rank, suit) in enumerate(_source_pairs(), start=1):
        code = f"{rank}{suit}"
        raw = _read_source(source_dir, source_name).decode("utf-8", errors="ignore")
        localized = localize_indices(raw, indices)
        optimized = optimize_svg(localized)
        asset = CardAsset(code=code, source_name=source_name, svg=optimized)
        if len(optimized) > CARD_LIMIT:
            asset.png = render_png(localized)
            asset.output_format = "png"
        assets.append(asset)
        if verbose:
            size = asset.output_size
            print(
                f"[{index:02d}/52] {source_name:18s} -> {code}.{asset.output_format} "
                f"({size / 1024:.1f} KiB)",
                flush=True,
            )
    _enforce_total_budget(assets, verbose=verbose)
    return assets


def _enforce_total_budget(assets: list[CardAsset], *, verbose: bool = False) -> None:
    total = sum(asset.output_size for asset in assets)
    if total <= TOTAL_LIMIT:
        return
    # Convert the largest SVGs to PNG as long as it improves the total.
    for asset in sorted(assets, key=lambda item: item.output_size, reverse=True):
        if total <= TOTAL_LIMIT:
            break
        if asset.output_format != "svg":
            continue
        png = asset.png or render_png(asset.svg.decode("utf-8", errors="ignore"))
        if len(png) < len(asset.svg):
            asset.png = png
            asset.output_format = "png"
            total = sum(item.output_size for item in assets)
            if verbose:
                print(
                    f"Global budget: {asset.code} converted to PNG "
                    f"({len(png) / 1024:.1f} KiB).",
                    flush=True,
                )
    if total > TOTAL_LIMIT:
        raise SystemExit(
            f"Total budget exceeded: {total / (1024 * 1024):.2f} MiB "
            f"for a target of {TOTAL_LIMIT / (1024 * 1024):.1f} MiB."
        )


def _credits(indices: str, png_codes: list[str]) -> str:
    png_line = ", ".join(png_codes) if png_codes else "none"
    index_note = (
        "Figure indices were localized to French (J→V, Q→D, K→R)."
        if indices == "FR"
        else "Figure indices remain in English (J, Q, K)."
    )
    return f"""# Card credits

- **Source**: [SVGCards]({SOURCE_REPO})
- **Commit**: `{SOURCE_COMMIT}`
- **Source folder**: `{SOURCE_SUBDIR}`
- **License**: {SOURCE_LICENSE}
- **Figures**: {FIGURES_CREDIT}
- **Processing**: `tools/import_cards.py`, indices `{indices}`, scour
  optimization, PNG 420×630 export for oversized figures.
- **Cards exported as PNG**: {png_line}
- **Back**: `back.svg`, original FreeCell Coach artwork.

{index_note}
No other text modification was applied.
"""


def write_assets(
    assets: list[CardAsset],
    output_dir: Path,
    *,
    indices: str,
) -> dict[str, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    formats: dict[str, str] = {}
    png_codes: list[str] = []
    for asset in assets:
        other_ext = "png" if asset.output_format == "svg" else "svg"
        (output_dir / f"{asset.code}.{other_ext}").unlink(missing_ok=True)
        path = output_dir / f"{asset.code}.{asset.output_format}"
        path.write_bytes(asset.png if asset.output_format == "png" else asset.svg)
        formats[asset.code] = asset.output_format
        if asset.output_format == "png":
            png_codes.append(asset.code)
    manifest = {
        "_indices": indices.upper(),
        "_source": SOURCE_REPO,
        "_source_commit": SOURCE_COMMIT,
        "_source_subdir": SOURCE_SUBDIR,
        "_license": SOURCE_LICENSE,
        "_figures": FIGURES_CREDIT,
        "_png_fallbacks": png_codes,
        "cards": formats,
    }
    (output_dir / "formats.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "CREDITS.md").write_text(
        _credits(indices.upper(), png_codes),
        encoding="utf-8",
    )
    return formats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import the 52 SVGCards cards.")
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Local copy of SVGCards or Decks/Horizontal2/svgs.",
    )
    parser.add_argument(
        "--indices",
        choices=("FR", "EN"),
        default=INDICES,
        help="Figure indices: FR (V/D/R) or EN (J/Q/K, default).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output folder (default: static/cards).",
    )
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    source_dir = _resolve_source_dir(args.source_dir)
    assets = build_assets(
        source_dir,
        indices=args.indices,
        verbose=not args.quiet,
    )
    write_assets(assets, args.output.resolve(), indices=args.indices)
    total = sum(asset.output_size for asset in assets)
    png_count = sum(1 for asset in assets if asset.output_format == "png")
    if not args.quiet:
        print()
        print(f"52 cards written to {args.output.resolve()}")
        print(f"Indices: {args.indices}")
        print(f"PNG fallbacks: {png_count}")
        print(f"Total size: {total / (1024 * 1024):.2f} MiB")
        print(f"Manifest: {args.output.resolve() / 'formats.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
