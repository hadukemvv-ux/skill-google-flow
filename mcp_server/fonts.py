"""Free display fonts for on-screen text, from the official Google Fonts repository (OFL or
Apache licence: free for commercial videos). Downloaded once to ~/.google-flow-mcp/fonts and
handed to libass with fontsdir, so nothing is installed in Windows.

    python fonts.py          # download the missing ones
"""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

DIR = Path.home() / ".google-flow-mcp" / "fonts"
RAW = "https://raw.githubusercontent.com/google/fonts/main/"

# key -> (family name libass sees, file in the repo, what it is for)
WEB = {
    "anton": ("Anton", "ofl/anton/Anton-Regular.ttf", "alta e condensada, impacto; preço, palavra forte"),
    "bebas": ("Bebas Neue", "ofl/bebasneue/BebasNeue-Regular.ttf", "condensada limpa, maiúsculas; títulos modernos"),
    "poppins": ("Poppins Black", "ofl/poppins/Poppins-Black.ttf", "geométrica pesada; legenda padrão de rede social"),
    "poppins_bold": ("Poppins ExtraBold", "ofl/poppins/Poppins-ExtraBold.ttf", "geométrica forte, menos pesada"),
    "archivo": ("Archivo Black", "ofl/archivoblack/ArchivoBlack-Regular.ttf", "grotesca larga; oferta, combo"),
    "bangers": ("Bangers", "ofl/bangers/Bangers-Regular.ttf", "quadrinhos; divertido, promoção"),
    "luckiest": ("Luckiest Guy", "apache/luckiestguy/LuckiestGuy-Regular.ttf", "arredondada gorda; fast food, criança"),
    "alfa": ("Alfa Slab One", "ofl/alfaslabone/AlfaSlabOne-Regular.ttf", "serifa grossa; hamburgueria, rústico, vintage"),
    "abril": ("Abril Fatface", "ofl/abrilfatface/AbrilFatface-Regular.ttf", "serifa de revista; premium, gourmet"),
    "dmserif": ("DM Serif Display", "ofl/dmserifdisplay/DMSerifDisplay-Regular.ttf", "serifa elegante; marca, assinatura"),
    "righteous": ("Righteous", "ofl/righteous/Righteous-Regular.ttf", "retrô arredondada; neon, noite"),
    "lobster": ("Lobster", "ofl/lobster/Lobster-Regular.ttf", "script gorda; nome de loja, clássico"),
    "pacifico": ("Pacifico", "ofl/pacifico/Pacifico-Regular.ttf", "script de praia; leve, verão, açaí"),
    "yellowtail": ("Yellowtail", "apache/yellowtail/Yellowtail-Regular.ttf", "script retrô; assinatura, desde 19xx"),
    "marker": ("Permanent Marker", "apache/permanentmarker/PermanentMarker-Regular.ttf", "pincel atômico; caseiro, feito à mão"),
    "kalam": ("Kalam Bold", "ofl/kalam/Kalam-Bold.ttf", "manuscrita legível; recado, cardápio"),
}


def ensure(keys: list[str] | None = None) -> list[str]:
    """Download the fonts that are missing; returns the ones that failed."""
    DIR.mkdir(parents=True, exist_ok=True)
    failed = []
    for key in keys or list(WEB):
        fam, path, _ = WEB[key]
        dest = DIR / Path(path).name
        if dest.exists() and dest.stat().st_size > 10000:
            continue
        try:
            req = urllib.request.Request(RAW + path, headers={"User-Agent": "google-flow-mcp fonts"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            if not data[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
                raise ValueError("não é um arquivo de fonte")
            dest.write_bytes(data)
        except Exception as e:  # noqa: BLE001
            failed.append(f"{key}: {e}")
    return failed


def available() -> dict[str, str]:
    """key -> family for the web fonts already on disk."""
    return {k: fam for k, (fam, path, _) in WEB.items() if (DIR / Path(path).name).exists()}


if __name__ == "__main__":
    bad = ensure(sys.argv[1:] or None)
    print("ok:", ", ".join(available()))
    if bad:
        print("falharam:", *bad, sep="\n  ")
