#!/usr/bin/env python3
"""Importe les 52 cartes de SVGCards dans ``static/cards``.

Source
------
Projet : https://github.com/saulspatz/SVGCards
Commit  : f8df28774736ea2545fc8e7fb693eb55ce031945
Dossier : Decks/Horizontal2/svgs (index côte à côte, deux couleurs)
Licence : domaine public (les figures sont de Byron Knoll, domaine public).

Le script peut télécharger exactement ce commit ou lire une copie locale :

    python tools/import_cards.py
    python tools/import_cards.py --source-dir /chemin/vers/SVGCards
    python tools/import_cards.py --source-dir /chemin/vers/Decks/Horizontal2/svgs
    python tools/import_cards.py --indices EN

Traitement
----------
- renommage ``clubAce.svg`` → ``AC.svg``, ``heart10.svg`` → ``TH.svg``, etc. ;
- en mode ``FR``, remplacement des contenus des éléments ``<text>`` J/Q/K
  par V/D/R dans les deux coins, sans toucher aux autres textes ;
- optimisation SVG avec scour (précision 6, transformations non arrondies) ;
- suppression des attributs width/height de la racine <svg>, viewBox conservé ;
- si un SVG reste au-dessus de 250 Kio, export PNG 420×630 (2×) avec
  resvg-py, puis suppression de l'ancien SVG du même code ;
- budget total vérifié : moins de 3 Mio pour les 52 cartes ;
- ``static/cards/formats.json`` indique l'extension réellement utilisée ;
- ``static/cards/CREDITS.md`` documente la source et les figures ;
- ``static/cards/back.svg`` existant n'est jamais modifié.

Dépendances de l'outil : ``scour`` et ``resvg-py`` (voir requirements-dev.txt).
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
SOURCE_LICENSE = "domaine public"
FIGURES_CREDIT = "Byron Knoll (domaine public)"

CARD_LIMIT = 250 * 1024
TOTAL_LIMIT = 3 * 1024 * 1024
INDICES = "FR"  # "FR" (V/D/R) ou "EN" (J/Q/K)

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
        raise SystemExit(f"Dossier source introuvable : {candidate}")
    return candidate


def _read_source(source_dir: Path | None, name: str) -> bytes:
    if source_dir is None:
        return _download(name)
    path = source_dir / name
    if not path.is_file():
        raise SystemExit(f"Fichier source manquant : {path}")
    return path.read_bytes()


def localize_indices(svg_text: str, indices: str) -> str:
    """Remplace uniquement les index J/Q/K des éléments ``<text>``."""
    if indices.upper() != "FR":
        return svg_text

    def replace_text(match: re.Match[str]) -> str:
        block = match.group(0)
        plain = TAG_RE.sub("", block).strip()
        replacement = FRENCH_INDICES.get(plain)
        if replacement is None:
            return block
        # Le texte peut être direct ou dans un <tspan>. On ne remplace que
        # l'occurrence portée par ce bloc <text>, jamais un autre texte.
        return re.sub(
            rf"(>\s*){re.escape(plain)}(\s*<)",
            rf"\g<1>{replacement}\g<2>",
            block,
            count=1,
        )

    return TEXT_RE.sub(replace_text, svg_text)


def strip_root_dimensions(svg_text: str) -> str:
    """Retire width/height de la balise <svg> racine, en gardant viewBox.

    Les cartes doivent toujours remplir leur conteneur CSS ; une largeur
    intrinsèque de 210 px empêcherait l'adaptation aux cellules, fondations et
    mini-positions.
    """
    def replace_root(match: re.Match[str]) -> str:
        root = match.group(0)
        return re.sub(r'\s(?:width|height)="[^"]*"', "", root, flags=re.IGNORECASE)

    return ROOT_SVG_RE.sub(replace_root, svg_text, count=1)


def optimize_svg(svg_text: str) -> bytes:
    """Optimise un SVG avec scour, en conservant un rendu fidèle."""
    try:
        import scour.scour as scour
    except ImportError as exc:  # pragma: no cover - dépendance outil
        raise SystemExit(
            "scour est requis : python -m pip install -r requirements-dev.txt"
        ) from exc

    options = scour.generateDefaultOptions()
    # Ne jamais arrondir les transformations des index : scale(1.0396…)
    # devenait scale(1 .96), ce qui décalait les figures rouges hors carte.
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
    """Réduit un PNG si nécessaire, sans changer ses dimensions."""
    if len(data) <= CARD_LIMIT:
        return data
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - dépendance optionnelle
        return data
    image = Image.open(io.BytesIO(data)).convert("RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def render_png(svg_text: str) -> bytes:
    """Rend le SVG en PNG 420×630 (2× le format 210×315)."""
    try:
        import resvg_py
    except ImportError as exc:  # pragma: no cover - dépendance outil
        raise SystemExit(
            "resvg-py est requis : python -m pip install -r requirements-dev.txt"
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
                f"({size / 1024:.1f} Kio)",
                flush=True,
            )
    _enforce_total_budget(assets, verbose=verbose)
    return assets


def _enforce_total_budget(assets: list[CardAsset], *, verbose: bool = False) -> None:
    total = sum(asset.output_size for asset in assets)
    if total <= TOTAL_LIMIT:
        return
    # Convertit les plus gros SVG en PNG tant que cela améliore le total.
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
                    f"Budget global : {asset.code} converti en PNG "
                    f"({len(png) / 1024:.1f} Kio).",
                    flush=True,
                )
    if total > TOTAL_LIMIT:
        raise SystemExit(
            f"Budget total dépassé : {total / (1024 * 1024):.2f} Mio "
            f"pour une cible de {TOTAL_LIMIT / (1024 * 1024):.1f} Mio."
        )


def _credits(indices: str, png_codes: list[str]) -> str:
    png_line = ", ".join(png_codes) if png_codes else "aucune"
    index_note = (
        "Les index des figures ont été localisés en français (J→V, Q→D, K→R)."
        if indices == "FR"
        else "Les index des figures restent en anglais (J, Q, K)."
    )
    return f"""# Crédits des cartes

- **Source** : [SVGCards]({SOURCE_REPO})
- **Commit** : `{SOURCE_COMMIT}`
- **Dossier source** : `{SOURCE_SUBDIR}`
- **Licence** : {SOURCE_LICENSE}
- **Figures** : {FIGURES_CREDIT}
- **Traitement** : `tools/import_cards.py`, indices `{indices}`, optimisation
  scour, export PNG 420×630 pour les figures trop volumineuses.
- **Cartes exportées en PNG** : {png_line}
- **Dos** : `back.svg`, dessin original de FreeCell Coach.

{index_note}
Aucune autre modification de texte n'a été appliquée.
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
    parser = argparse.ArgumentParser(description="Importe les 52 cartes SVGCards.")
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=None,
        help="Copie locale de SVGCards ou de Decks/Horizontal2/svgs.",
    )
    parser.add_argument(
        "--indices",
        choices=("FR", "EN"),
        default=INDICES,
        help=f"Index des figures : FR (V/D/R, défaut) ou EN (J/Q/K).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Dossier de sortie (défaut : static/cards).",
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
        print(f"52 cartes écrites dans {args.output.resolve()}")
        print(f"Indices : {args.indices}")
        print(f"PNG de secours : {png_count}")
        print(f"Taille totale : {total / (1024 * 1024):.2f} Mio")
        print(f"Manifeste : {args.output.resolve() / 'formats.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
