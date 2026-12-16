"""Generate the TTP Arena logo (mark + stacked lockups for light and dark backgrounds).

The mark: an isometric crystal unit cell (materials), whose three faces are three independent
model families looking at the same crystal; a gold check across it (a machine-checked proof); and
the arena ring around it carrying one node per domain (battery, superconductor, semiconductor,
catalyst, capacitor, fuel cell, insulator). Run: python assets/make_logo.py
"""

import math
from pathlib import Path

HERE = Path(__file__).parent
C = (256, 256)
R_HEX = 148
R_RING = 214
_COLS = [("battery", "#34D399"), ("superconductor", "#22D3EE"), ("semiconductor", "#FB923C"), ("catalyst", "#F472B6"),
         ("capacitor", "#A78BFA"), ("fuel_cell", "#60A5FA"), ("insulator", "#FACC15")]
DOMAINS = [(n, c, -135 + i * 360 / len(_COLS)) for i, (n, c) in enumerate(_COLS)]


def pt(r, deg):
    a = math.radians(deg)
    return C[0] + r * math.cos(a), C[1] + r * math.sin(a)


def f(p):
    return f"{p[0]:.1f},{p[1]:.1f}"


def mark(prefix: str = "m") -> str:
    top, ur, lr, bot, ll, ul = (pt(R_HEX, d) for d in (-90, -30, 30, 90, 150, 210))
    ctr = C
    # ring arcs between the domain nodes (gaps around each node)
    gap = 11
    arcs = []
    for i, (_, _, deg) in enumerate(DOMAINS):
        n = len(DOMAINS)
        a0, a1 = deg + gap, DOMAINS[(i + 1) % n][2] - gap + (360 if i == n - 1 else 0)
        p0, p1 = pt(R_RING, a0), pt(R_RING, a1)
        arcs.append(f'<path d="M{f(p0)} A{R_RING},{R_RING} 0 0 1 {f(p1)}" />')
    nodes = "".join(
        f'<circle cx="{pt(R_RING, d)[0]:.1f}" cy="{pt(R_RING, d)[1]:.1f}" r="14" fill="{col}" />'
        f'<circle cx="{pt(R_RING, d)[0]:.1f}" cy="{pt(R_RING, d)[1]:.1f}" r="22" fill="none" stroke="{col}" stroke-opacity=".35" stroke-width="3" />'
        for _, col, d in DOMAINS
    )
    atoms = "".join(f'<circle cx="{p[0]:.1f}" cy="{p[1]:.1f}" r="11" fill="url(#{prefix}atom)" stroke="#0891B2" stroke-opacity=".55" stroke-width="2" />' for p in (top, ur, lr, bot, ll, ul, ctr))
    p = prefix
    return f"""
  <defs>
    <linearGradient id="{p}ring" x1="0" y1="0" x2="1" y2="1" gradientUnits="objectBoundingBox">
      <stop offset="0" stop-color="#22D3EE"/><stop offset=".5" stop-color="#8B5CF6"/><stop offset="1" stop-color="#F472B6"/>
    </linearGradient>
    <linearGradient id="{p}top" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#A78BFA"/><stop offset="1" stop-color="#6366F1"/></linearGradient>
    <linearGradient id="{p}left" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#4C1D95"/><stop offset="1" stop-color="#312E81"/></linearGradient>
    <linearGradient id="{p}right" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0E7490"/><stop offset="1" stop-color="#1E3A8A"/></linearGradient>
    <linearGradient id="{p}check" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#FDE68A"/><stop offset="1" stop-color="#F59E0B"/></linearGradient>
    <radialGradient id="{p}atom"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#A5F3FC"/></radialGradient>
    <filter id="{p}glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="9" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>
  <g fill="none" stroke="url(#{p}ring)" stroke-width="7" stroke-linecap="round">{''.join(arcs)}</g>
  {nodes}
  <polygon points="{f(top)} {f(ur)} {f(ctr)} {f(ul)}" fill="url(#{p}top)"/>
  <polygon points="{f(ul)} {f(ctr)} {f(bot)} {f(ll)}" fill="url(#{p}left)"/>
  <polygon points="{f(ur)} {f(lr)} {f(bot)} {f(ctr)}" fill="url(#{p}right)"/>
  <g stroke="#E0F2FE" stroke-opacity=".55" stroke-width="3" fill="none" stroke-linejoin="round">
    <polygon points="{f(top)} {f(ur)} {f(lr)} {f(bot)} {f(ll)} {f(ul)}"/>
    <polyline points="{f(ul)} {f(ctr)} {f(ur)}"/><line x1="{ctr[0]}" y1="{ctr[1]}" x2="{bot[0]:.1f}" y2="{bot[1]:.1f}"/>
  </g>
  {atoms}
  <polyline points="170,262 232,322 352,186" fill="none" stroke="url(#{p}check)" stroke-width="38"
            stroke-linecap="round" stroke-linejoin="round" filter="url(#{p}glow)"/>
"""


def svg_mark() -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" width="512" height="512" role="img" aria-label="TTP Arena">{mark()}</svg>\n'


def svg_lockup(text_color: str, sub_color: str) -> str:
    fonts = "'Inter','Segoe UI','Helvetica Neue',Arial,sans-serif"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 720" width="380" height="360" role="img" aria-label="TTP Arena: discover anything, prove everything">
<g transform="translate(124,0)">{mark()}</g>
<text x="318" y="626" text-anchor="end" font-family="{fonts}" font-size="96" font-weight="800" letter-spacing="-2" fill="{text_color}">TTP</text>
<text x="342" y="626" text-anchor="start" font-family="{fonts}" font-size="96" font-weight="800" letter-spacing="-2" fill="url(#mring)">Arena</text>
<text x="380" y="690" text-anchor="middle" font-family="{fonts}" font-size="28" font-weight="600" letter-spacing="2" fill="{sub_color}">DISCOVER ANYTHING · PROVE EVERYTHING</text>
</svg>
"""


if __name__ == "__main__":
    (HERE / "logo.svg").write_text(svg_mark())
    (HERE / "logo-lockup-dark.svg").write_text(svg_lockup("#F8FAFC", "#94A3B8"))  # for dark backgrounds
    (HERE / "logo-lockup-light.svg").write_text(svg_lockup("#0F172A", "#475569"))  # for light backgrounds
    print("wrote", [p.name for p in HERE.glob("logo*.svg")])
