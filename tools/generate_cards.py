"""Génère les 52 cartes SVG et le dos, libres de droits.

Le dessin est volontairement simple et géométrique : aucune illustration
sous copyright, un rendu net à toutes les tailles.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "cards"

SUITS = {
    "C": ("black", "#1d1d1f"),
    "D": ("red", "#b3202f"),
    "H": ("red", "#b3202f"),
    "S": ("black", "#1d1d1f"),
}
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K"]

CLUB = """
<g>
  <circle cx="50" cy="30" r="18"/>
  <circle cx="32" cy="55" r="18"/>
  <circle cx="68" cy="55" r="18"/>
  <path d="M46 62 C43 78 38 87 30 93 L70 93 C62 87 57 78 54 62 Z"/>
</g>
"""
DIAMOND = '<polygon points="50,4 90,50 50,96 10,50"/>'
HEART = (
    '<path d="M50 93 C12 63 4 38 21 21 C35 7 50 17 50 31 '
    'C50 17 65 7 79 21 C96 38 88 63 50 93 Z"/>'
)
SPADE = (
    '<path d="M50 4 C31 29 8 45 8 63 C8 79 24 87 36 78 '
    'C43 73 44 66 44 60 C44 74 39 86 31 94 L69 94 '
    'C61 86 56 74 56 60 C56 66 57 73 64 78 C76 87 92 79 92 63 '
    'C92 45 69 29 50 4 Z"/>'
)
SUIT_PATH = {"C": CLUB, "D": DIAMOND, "H": HEART, "S": SPADE}


def suit_group(suit: str, x: float, y: float, scale: float, color: str) -> str:
    return (
        f'<g transform="translate({x},{y}) scale({scale})" fill="{color}">'
        f"{SUIT_PATH[suit]}</g>"
    )


def card_svg(rank: str, suit: str, color: str, ink: str) -> str:
    label = "10" if rank == "T" else rank
    label = {"J": "V", "Q": "D", "K": "R"}.get(label, label)
    font_size = 25 if label == "10" else 31
    face = rank in ("J", "Q", "K")
    center_scale = 1.08 if not face else 0.82
    center = suit_group(suit, 50, 67, center_scale, ink)
    if face:
        center = (
            f'<rect x="40" y="62" width="100" height="128" rx="10" '
            f'fill="none" stroke="{ink}" stroke-opacity="0.25" stroke-width="2"/>'
            f'<text x="90" y="147" text-anchor="middle" font-family="Georgia, serif" '
            f'font-size="64" font-weight="700" fill="{ink}" fill-opacity="0.16">{label}</text>'
            + center
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 252" role="img" aria-label="{label} de {suit}">
  <rect x="1.5" y="1.5" width="177" height="249" rx="13" fill="#fffdf6" stroke="#d7cebb" stroke-width="3"/>
  <rect x="8" y="8" width="164" height="236" rx="9" fill="none" stroke="#eee6d6" stroke-width="1.5"/>
  <text x="16" y="39" font-family="Georgia, 'Times New Roman', serif" font-size="{font_size}" font-weight="700" fill="{ink}">{label}</text>
  {suit_group(suit, 16, 32, 0.20, ink)}
  <g transform="translate(180,252) rotate(180)">
    <text x="16" y="39" font-family="Georgia, 'Times New Roman', serif" font-size="{font_size}" font-weight="700" fill="{ink}">{label}</text>
    {suit_group(suit, 16, 32, 0.20, ink)}
  </g>
  <g opacity="0.98">{center}</g>
</svg>
"""


def back_svg() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 252" role="img" aria-label="Dos de carte">
  <defs>
    <pattern id="p" width="28" height="28" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="28" height="28" fill="#123b2d"/>
      <path d="M0 0 H28 M0 0 V28" stroke="#1d5540" stroke-width="1.2"/>
      <circle cx="14" cy="14" r="2.2" fill="#c9a34e" fill-opacity="0.55"/>
    </pattern>
  </defs>
  <rect x="1.5" y="1.5" width="177" height="249" rx="13" fill="#0f3428" stroke="#d7cebb" stroke-width="3"/>
  <rect x="9" y="9" width="162" height="234" rx="9" fill="url(#p)" stroke="#c9a34e" stroke-width="2"/>
  <circle cx="90" cy="126" r="32" fill="#0f3428" stroke="#c9a34e" stroke-width="2"/>
  <text x="90" y="137" text-anchor="middle" font-family="Georgia, serif" font-size="30" font-weight="700" fill="#e7cf95">FC</text>
</svg>
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for rank in RANKS:
        for suit, (_name, ink) in SUITS.items():
            code = f"{rank}{suit}"
            (OUT / f"{code}.svg").write_text(
                card_svg(rank, suit, "red" if ink == "#b3202f" else "black", ink),
                encoding="utf-8",
            )
    (OUT / "back.svg").write_text(back_svg(), encoding="utf-8")
    print(f"{len(RANKS) * len(SUITS) + 1} cartes SVG générées dans {OUT}")


if __name__ == "__main__":
    main()
