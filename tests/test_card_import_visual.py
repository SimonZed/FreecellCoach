"""Non-régression visuelle des index des cartes importées.

Le test télécharge la source SVGCards au commit figé, rend la carte source et
la carte générée à 420×630, puis compare la bande supérieure de 18 % qui
contient l'index « rang + symbole ».
"""

from __future__ import annotations

import io
import json
from collections import deque
from pathlib import Path

import pytest

from tools.import_cards import (
    RANKS,
    SUITS,
    _download,
    localize_indices,
)

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "static" / "cards"
BAND_RATIO = 0.18
MEAN_DIFF_LIMIT = 1.0
WIDTH = 420
HEIGHT = 630

pytest.importorskip("PIL")
pytest.importorskip("resvg_py")


@pytest.fixture(scope="session")
def source_svgs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Télécharge une fois les 52 SVG source du commit figé."""
    root = tmp_path_factory.mktemp("svgcards-source")
    for source_name, _rank, _suit in (
        (f"{suit_name}{rank_name}.svg", rank, suit)
        for suit_name, suit in SUITS
        for rank_name, rank in RANKS
    ):
        try:
            payload = _download(source_name)
        except Exception as exc:  # pragma: no cover - réseau indisponible
            pytest.skip(f"Source SVGCards indisponible : {exc}")
        (root / source_name).write_bytes(payload)
    return root


def _manifest() -> dict:
    return json.loads((CARDS / "formats.json").read_text(encoding="utf-8"))


def _render_svg(text: str):
    from PIL import Image
    import resvg_py

    payload = resvg_py.svg_to_bytes(svg_string=text, width=WIDTH, height=HEIGHT)
    return Image.open(io.BytesIO(payload)).convert("RGB")


def _load_generated(code: str, extension: str):
    from PIL import Image

    path = CARDS / f"{code}.{extension}"
    if extension == "png":
        return Image.open(path).convert("RGB")
    return _render_svg(path.read_text(encoding="utf-8", errors="ignore"))


def _ink_mask(image) -> bytearray:
    """Masque des pixels d'encre (rouge ou noir) dans la bande d'index."""
    width, height = image.size
    band_height = int(height * BAND_RATIO)
    band = image.crop((0, 0, width, band_height))
    pixels = band.load()
    mask = bytearray(width * band_height)
    for y in range(band_height):
        for x in range(width):
            r, g, b = pixels[x, y]
            red = r > 120 and g < 90 and b < 90
            dark = r < 80 and g < 80 and b < 80
            if red or dark:
                mask[y * width + x] = 1
    return mask


def _remove_border_components(mask: bytearray, width: int, height: int) -> bytearray:
    """Supprime les composantes d'encre touchant le bord de la bande."""
    seen = bytearray(len(mask))
    queue: deque[int] = deque()

    def add(index: int) -> None:
        if mask[index] and not seen[index]:
            seen[index] = 1
            queue.append(index)

    for x in range(width):
        add(x)
        add((height - 1) * width + x)
    for y in range(height):
        add(y * width)
        add(y * width + width - 1)

    while queue:
        index = queue.popleft()
        x = index % width
        y = index // width
        if x:
            add(index - 1)
        if x + 1 < width:
            add(index + 1)
        if y:
            add(index - width)
        if y + 1 < height:
            add(index + width)

    # Les composantes touchant le bord sont le cadre de la carte : on les
    # retire. L'index reste une composante intérieure.
    for index, value in enumerate(mask):
        if value and seen[index]:
            mask[index] = 0
    return mask


def _index_left_pixels(image) -> tuple[int, int]:
    width, height = image.size
    band_height = int(height * BAND_RATIO)
    mask = _ink_mask(image)
    mask = _remove_border_components(mask, width, band_height)
    xs = [index % width for index, value in enumerate(mask) if value]
    return len(xs), min(xs) if xs else -1


def test_index_band_matches_source_and_stays_inside_card(source_svgs: Path) -> None:
    from PIL import ImageChops, ImageStat

    manifest = _manifest()["cards"]
    worst: list[tuple[float, str]] = []
    for suit_name, suit in SUITS:
        for rank_name, rank in RANKS:
            code = f"{rank}{suit}"
            source = localize_indices(
                (source_svgs / f"{suit_name}{rank_name}.svg").read_text(
                    encoding="utf-8", errors="ignore"
                ),
                "FR",
            )
            expected = _render_svg(source)
            actual = _load_generated(code, manifest[code])
            band_height = int(HEIGHT * BAND_RATIO)
            diff = ImageChops.difference(
                expected.crop((0, 0, WIDTH, band_height)),
                actual.crop((0, 0, WIDTH, band_height)),
            )
            mean = sum(ImageStat.Stat(diff).mean) / 3.0
            worst.append((mean, code))
            assert mean < MEAN_DIFF_LIMIT, (
                f"{code} : écart moyen de l'index {mean:.2f} "
                f"(limite {MEAN_DIFF_LIMIT})"
            )
            count, left = _index_left_pixels(actual)
            assert count > 0, f"{code} : index supérieur introuvable"
            assert left >= 4, f"{code} : index coupé à gauche (x={left})"
    print("pires écarts :", sorted(worst, reverse=True)[:5])
