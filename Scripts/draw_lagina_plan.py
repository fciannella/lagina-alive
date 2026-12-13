#!/usr/bin/env python3
"""Draw the review plan from the same metre-based layout used by Unreal."""
import json
import math
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
layout = json.loads((ROOT / "Config/LaginaLayout.json").read_text())
parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 960">',
         '<rect width="1100" height="960" fill="#f3efe4"/>',
         '<g font-family="Helvetica,Arial,sans-serif" fill="#263b32">',
         '<text x="55" y="55" font-size="30">LAGINA · Sanctuary of Hecate</text>',
         '<text x="55" y="83" font-size="15">Entrance, south gateway and spectator routes · Early Imperial working phase</text>',
         '<text x="55" y="107" font-size="13">Approximate plan tracing; local coordinates, not a georeferenced survey.</text>']


def point(x, y):
    return 475 + x * 5.3, 485 + y * 5.3


def box(cx, cy, w, h, colour, angle=0):
    x, y = point(cx, cy)
    parts.append(f'<rect x="{x-w*2.65:.1f}" y="{y-h*2.65:.1f}" '
                 f'width="{w*5.3:.1f}" height="{h*5.3:.1f}" fill="{colour}" '
                 f'stroke="#887651" stroke-width="1.2" transform="rotate({angle} {x} {y})"/>')


def label(x, y, text, size=13, anchor="middle"):
    px, py = point(x, y)
    parts.append(f'<text x="{px:.1f}" y="{py:.1f}" font-size="{size}" '
                 f'text-anchor="{anchor}">{escape(text)}</text>')


for s in layout["stoas"]:
    a, b = s["start"], s["end"]
    angle = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0]))
    box((a[0]+b[0])/2, (a[1]+b[1])/2, math.dist(a, b), s["width"], "#d0bf9a", angle)
label(-58, -68, "North stoa", anchor="start")
label(17, -70, "East stoa")
label(88, 29, "South stoa")
label(-13, 42, "West stoa / raised terrace")

t = layout["temple"]
for step in range(t["steps"]):
    box(0, 0, t["platform"][0]-2*step*t["step_tread"],
        t["platform"][1]-2*step*t["step_tread"], "#e6dcc5")
for i in range(11):
    for side in (-1, 1):
        x, y = point(-11.8+i*2.36, side*8.355)
        parts.append(f'<circle cx="{x}" cy="{y}" r="2.6" fill="#887651"/>')
for i in range(1, 7):
    for side in (-1, 1):
        x, y = point(side*11.8, (i-3.5)*2.36+(-.095 if i<4 else .095))
        parts.append(f'<circle cx="{x}" cy="{y}" r="2.6" fill="#887651"/>')
box(-2.9, 0, 8.6, 7.8, "#cdbb94")
box(4.4, 0, 6, 7.8, "#f3efe4")
label(0, -16, "Temple · 8 × 11 columns", 14)
label(0, 18, "Five steps · approx. 28 × 21.3 m", 12)

route = " ".join(f"{point(*p)[0]:.1f},{point(*p)[1]:.1f}" for p in layout["processional_path"])
parts.append(f'<polyline points="{route}" fill="none" stroke="#c3ae86" stroke-width="21"/>')
label(48, 18, "Paved processional route", 12, "start")
a = layout["altar"]
box(*a["center"], *a["size"], "#d0bf9a", a["yaw"])
label(47, -22, "Altar", 14)
p = layout["propylon"]
box(*p["center"], *p["size"], "#d0bf9a")
x, y = point(57.5, 49.5)
parts.append(f'<path d="M {x-26.5} {y} A 26.5 26.5 0 0 0 {x+26.5} {y}" '
             'fill="none" stroke="#887651" stroke-width="2"/>')
label(72, 58, "Propylon", 14, "start")
label(73, 64, "3 outer / 10 inner steps", 11, "start")
for i in range(10):
    box(p["center"][0], p["center"][1]-4.5-(i+.5)*p["step_tread"],10.8,.44,"#e6dcc5")
x,y=point(52.4,45)
parts.append(f'<path d="M {x-18} {y} h 25" stroke="#ab553b" stroke-width="3"/>')
label(39, 63, "Side door to seating", 11)

g=layout["south_gateway"]
box(g["center"][0]+1.735,g["center"][1],3.47,6.14,"#d0bf9a")
for i in range(3):
    x,y=point(g["center"][0]+3.1125,g["center"][1]+(i-1)*2.6)
    parts.append(f'<circle cx="{x}" cy="{y}" r="2.0" fill="#887651"/>')
label(93,-37,"South gateway",12)
label(93,-32,"3 columns · 2 doors",10)

# Numbers match the in-game keyboard destinations.
for i, landmark in enumerate(layout["landmarks"], 1):
    x, y = point(*landmark["location"][:2])
    parts.append(f'<circle cx="{x}" cy="{y}" r="9" fill="#2f6454"/>')
    parts.append(f'<text x="{x}" y="{y+4}" fill="white" font-size="12" text-anchor="middle">{i}</text>')
x, y = point(*layout["spawn"]["location"][:2])
parts.append(f'<path d="M {x} {y-7} l -5 12 l 10 0 Z" fill="#ab553b"/>')
label(58, 67, "Start", 12)

parts += ['<path d="M 65 845 h 106 m -106 -5 v 10 m 106 -10 v 10" stroke="#263b32" fill="none"/>',
          '<text x="65" y="872" font-size="13">0</text><text x="171" y="872" font-size="13" text-anchor="end">20 m</text>',
          '<text x="280" y="855" font-size="13">1 Entrance   2 Temple   3 Altar   4 Portico   5 Inner chamber</text>',
          '<text x="280" y="879" font-size="13">6 North stoa   7 East stoa   8 West stoa   9 South gateway</text>',
          '<text x="55" y="921" font-size="12">Source: PAU excavation-team plan; interpretation and provisional dimensions in RECONSTRUCTION.md.</text>',
          '</g></svg>']
output = ROOT / "docs/lagina/layout.svg"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text("\n".join(parts))
print(output)
