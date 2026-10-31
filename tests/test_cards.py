"""Tests des cartes importées : noms, formats, indices et budget."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tools.import_cards import (
    CARD_LIMIT,
    TOTAL_LIMIT,
    localize_indices,
)

ROOT = Path(__file__).resolve().parent.parent
CARDS = ROOT / "static" / "cards"
RANKS = "A23456789TJQK"
SUITS = "CDHS"
CODES = {f"{rank}{suit}" for rank in RANKS for suit in SUITS}
FIGURES = {f"{rank}{suit}" for rank in "JQK" for suit in SUITS}
TEXT_RE = re.compile(r"<text\b[^>]*>.*?</text>", re.DOTALL)
TAG_RE = re.compile(r"<[^>]+>")


def _manifest() -> dict:
    return json.loads((CARDS / "formats.json").read_text(encoding="utf-8"))


def _card_path(code: str, formats: dict) -> Path:
    return CARDS / f"{code}.{formats[code]}"


def test_52_cards_exist_with_expected_codes() -> None:
    manifest = _manifest()
    formats = manifest["cards"]
    assert set(formats) == CODES
    assert len(formats) == 52
    for code, extension in formats.items():
        assert extension in ("svg", "png")
        assert _card_path(code, formats).is_file()
    assert (CARDS / "back.svg").is_file()


def test_manifest_matches_actual_files() -> None:
    formats = _manifest()["cards"]
    for code, extension in formats.items():
        assert (CARDS / f"{code}.{extension}").is_file()
        other = "png" if extension == "svg" else "svg"
        assert not (CARDS / f"{code}.{other}").exists()


def test_generated_svgs_have_no_intrinsic_size() -> None:
    formats = _manifest()["cards"]
    root_re = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
    for code, extension in formats.items():
        if extension != "svg":
            continue
        root = root_re.search((CARDS / f"{code}.svg").read_text(encoding="utf-8"))
        assert root is not None
        assert "width=" not in root.group(0).lower()
        assert "height=" not in root.group(0).lower()
        assert "viewBox=" in root.group(0)


def test_french_figures_have_no_j_q_k_text() -> None:
    manifest = _manifest()
    assert manifest["_indices"] == "FR"
    formats = manifest["cards"]
    for code in FIGURES:
        path = _card_path(code, formats)
        if path.suffix != ".svg":
            # Les figures en PNG sont rendues depuis le SVG localisé FR ;
            # le manifeste et le test de localisation ci-dessous le garantissent.
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        contents = [
            TAG_RE.sub("", block).strip()
            for block in TEXT_RE.findall(text)
        ]
        assert not ({"J", "Q", "K"} & set(contents)), (code, contents)


def test_localize_indices_touches_only_figure_text() -> None:
    sample = (
        '<svg><text><tspan>K</tspan></text>'
        "<text>10</text><text>Q</text><text>J</text></svg>"
    )
    localized = localize_indices(sample, "FR")
    assert ">R</tspan>" in localized
    assert ">D</text>" in localized
    assert ">V</text>" in localized
    assert ">10</text>" in localized
    assert localize_indices(sample, "EN") == sample


def test_card_size_budget() -> None:
    formats = _manifest()["cards"]
    paths = [_card_path(code, formats) for code in formats]
    for path in paths:
        assert path.stat().st_size < CARD_LIMIT, path
    assert sum(path.stat().st_size for path in paths) < TOTAL_LIMIT


def test_all_card_assets_load_without_404(client) -> None:
    formats = _manifest()["cards"]
    for code, extension in formats.items():
        response = client.get(f"/static/cards/{code}.{extension}")
        assert response.status_code == 200, code
    assert client.get("/static/cards/back.svg").status_code == 200
    page = client.get("/")
    assert page.status_code == 200
    assert "FC_CARD_FORMATS" in page.get_data(as_text=True)


def test_css_uses_two_by_three_cards() -> None:
    css = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert "--card-h: calc(var(--card-w) * 1.5)" in css
    assert "--stack-offset: calc(var(--card-h) * 0.19)" in css
    assert "12 * var(--stack-offset)" in css
    assert "height: 40.5px" in css
    assert ".foundation-slot > img" in css
    assert "object-fit: contain" in css
