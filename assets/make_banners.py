"""Regenerate assets/banner-dark.svg and assets/banner-light.svg (1280x640, GitHub social-preview size).

    python assets/make_banners.py
"""

from pathlib import Path

HERE = Path(__file__).parent

THEMES = {
    "dark": dict(
        bg0="#070B16", bg1="#0E1630", title="#F8FAFC", text="#CBD5E1", muted="#94A3B8",
        pill_bg="#111A33", pill_stroke="#26345E", dots="#7DD3FC", dots_op="0.10", code_bg="#0B1226",
    ),
    "light": dict(
        bg0="#FFFFFF", bg1="#EEF4FF", title="#0B1120", text="#334155", muted="#64748B",
        pill_bg="#FFFFFF", pill_stroke="#CBD5E1", dots="#6366F1", dots_op="0.10", code_bg="#F1F5F9",
    ),
}

PILLS = [
    ("#22D3EE", "Multi-model ML screening"),
    ("#8B5CF6", "Hash-committed predictions"),
    ("#FFC531", "Lean-checked claims"),
    ("#34D399", "Runs on one consumer GPU"),
]

FONT = "'Segoe UI', 'Inter', 'Helvetica Neue', Arial, sans-serif"
MONO = "'Cascadia Code', 'JetBrains Mono', 'SFMono-Regular', Consolas, monospace"


def logo_body() -> str:
    src = (HERE / "logo.svg").read_text(encoding="utf-8")
    inner = src.split("<title>TTP Arena</title>", 1)[1].rsplit("</svg>", 1)[0]
    # make ids unique inside the banner
    for i in ["rim", "body", "na", "glow", "lattice", "hexclip"]:
        inner = inner.replace(f'id="{i}"', f'id="L{i}"').replace(f"url(#{i})", f"url(#L{i})")
    return inner


def banner(theme: str) -> str:
    c = THEMES[theme]
    pills = []
    for i, (color, label) in enumerate(PILLS):
        x = 520 + (i % 2) * 350
        y = 392 + (i // 2) * 62
        pills.append(
            f'<g transform="translate({x},{y})">'
            f'<rect width="330" height="46" rx="23" fill="{c["pill_bg"]}" stroke="{c["pill_stroke"]}" stroke-width="1.5"/>'
            f'<circle cx="26" cy="23" r="7" fill="{color}"/>'
            f'<text x="46" y="30.5" font-family="{FONT}" font-size="20" font-weight="600" fill="{c["text"]}">{label}</text>'
            "</g>"
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="640" viewBox="0 0 1280 640" role="img" aria-label="TTP Arena: AI proposes battery materials, anyone can verify the claim">
  <title>TTP Arena</title>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{c['bg0']}"/>
      <stop offset="1" stop-color="{c['bg1']}"/>
    </linearGradient>
    <radialGradient id="g1" cx="0.18" cy="0.45" r="0.45">
      <stop offset="0" stop-color="#22D3EE" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#22D3EE" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="g2" cx="0.92" cy="0.1" r="0.5">
      <stop offset="0" stop-color="#8B5CF6" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#8B5CF6" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="accent" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#22D3EE"/>
      <stop offset="0.55" stop-color="#8B5CF6"/>
      <stop offset="1" stop-color="#F59E0B"/>
    </linearGradient>
    <pattern id="grid" width="40" height="34.64" patternUnits="userSpaceOnUse">
      <circle cx="0" cy="0" r="1.6" fill="{c['dots']}"/>
      <circle cx="40" cy="0" r="1.6" fill="{c['dots']}"/>
      <circle cx="20" cy="17.32" r="1.6" fill="{c['dots']}"/>
      <circle cx="0" cy="34.64" r="1.6" fill="{c['dots']}"/>
      <circle cx="40" cy="34.64" r="1.6" fill="{c['dots']}"/>
    </pattern>
  </defs>
  <rect width="1280" height="640" fill="url(#bg)"/>
  <rect width="1280" height="640" fill="url(#grid)" opacity="{c['dots_op']}"/>
  <rect width="1280" height="640" fill="url(#g1)"/>
  <rect width="1280" height="640" fill="url(#g2)"/>

  <g transform="translate(70,130) scale(0.74)">{logo_body()}</g>

  <text x="520" y="150" font-family="{FONT}" font-size="20" font-weight="700" letter-spacing="4" fill="url(#accent)">OPEN SCIENCE  ·  MIT LICENSED  ·  PIP INSTALLABLE</text>
  <text x="514" y="250" font-family="{FONT}" font-size="104" font-weight="800" letter-spacing="-2" fill="{c['title']}">TTP Arena</text>
  <text x="520" y="310" font-family="{FONT}" font-size="34" font-weight="500" fill="{c['text']}">AI proposes battery materials.</text>
  <text x="520" y="356" font-family="{FONT}" font-size="34" font-weight="700" fill="url(#accent)">Anyone can verify the claim.</text>
  {''.join(pills)}
  <g transform="translate(520,540)">
    <rect width="330" height="48" rx="10" fill="{c['code_bg']}" stroke="{c['pill_stroke']}" stroke-width="1.5"/>
    <text x="22" y="32" font-family="{MONO}" font-size="21" fill="{c['muted']}">$</text>
    <text x="44" y="32" font-family="{MONO}" font-size="21" font-weight="600" fill="{c['title']}">pip install ttp-arena</text>
  </g>
  <text x="870" y="571" font-family="{FONT}" font-size="20" fill="{c['muted']}">First target: sodium-ion cathodes</text>
</svg>
"""


if __name__ == "__main__":
    for theme in THEMES:
        (HERE / f"banner-{theme}.svg").write_text(banner(theme), encoding="utf-8")
        print(f"wrote assets/banner-{theme}.svg")
