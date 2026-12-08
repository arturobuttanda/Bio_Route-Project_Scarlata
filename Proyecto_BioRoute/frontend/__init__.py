"""Shared presentation assets for the local BioRoute views."""

from pathlib import Path

ASSETS = Path(__file__).parent
NAVIGATION = (
    ("sandbox", "/sandbox", "Mapa"),
    ("simular", "/sandbox#simular", "Simular"),
    ("comparar", "/comparacion", "Comparar"),
    ("asistente", "/", "Asistente"),
    ("metro", "/metro", "Metro"),
)


def decorate(html: str, active: str, label: str = "") -> str:
    links = []
    for key, path, name in NAVIGATION:
        current = ' aria-current="page"' if active == key else ""
        links.append(f'<a href="{path}" data-view="{key}"{current}>{name}</a>')
    shell = (
        '<div class="bio-shell"><nav aria-label="Vistas de BioRoute">'
        + "".join(links) + '</nav>'
        + (f'<span class="bio-tag">{label}</span>' if label else "") + '</div>'
    )
    design = (ASSETS / "theme.css").read_text(encoding="utf-8")
    if "<header>" in html:
        return html.replace("<header>", f'<style>{design}</style>{shell}<header>', 1)
    return html.replace("<main>", f'<style>{design}</style>{shell}<main>', 1)
