# pvbatch field_colorbars.py <name> <in.png> <out.png>
# Replace the colour bars of a full-width field image (2400 px wide, included at
# \textwidth = 427 pt, so 45 px = 8 pt) by larger ones: the image written by the
# figure's own script (blob_field.py, cavity_field.py, coll_trough.py, fsi3_field.py,
# wom_field.py, hessenthaler_3d.py, hessenthaler_midplane.py) is cut above its
# colour-bar strip and a new strip, with the same colour maps, ranges and labels
# and text of at least 8 pt in the paper, is put in its place (for the
# Hessenthaler mid-plane figure, panel (b) below the strip is kept). <name> selects the specification below.
import sys
import numpy as np
from PIL import Image
from paraview.simple import (CreateView, GetColorTransferFunction, GetScalarBar, Render,
                             SaveScreenshot)

name, src, out = sys.argv[1], sys.argv[2], sys.argv[3]
TITLE, LABEL = 48, 46


def bar(preset, n, lo, hi, title, labels, fmt="%-#.2g", invert=False):
    return dict(preset=preset, n=n, lo=lo, hi=hi, title=title, labels=labels, fmt=fmt, invert=invert)


# cut: first row of the white gap between the field and the old colour bars
SPEC = {
    "fsi3": (611, [bar("PRGn", 20, -120, 120, "Fluid vorticity (1/s)", [-120, -60, 0, 60, 120]),
                   bar("Reds", 10, 0, 0.04, "Flag displacement magnitude (m)",
                       [0, 0.01, 0.02, 0.03, 0.04], invert=True)]),
    "blob": (565, [bar("Viridis", 14, 0, 1.62, "Fluid velocity magnitude (m/s)", [0, 0.4, 0.8, 1.2, 1.6]),
                   bar("Reds", 12, 0, 0.15, "Solid displacement magnitude (m)",
                       [0, 0.05, 0.10, 0.15], invert=True)]),
    "cavity": (513, [bar("Viridis", 15, 0, 1.5, "Fluid velocity magnitude (m/s)", [0, 0.5, 1.0, 1.5]),
                     bar("Reds", 12, 0, 0.24, "Bottom displacement magnitude (m)",
                         [0, 0.08, 0.16, 0.24], invert=True)]),
    "coll": (551, [bar("Viridis", 16, -450, 0, "Kinematic pressure (m²/s²)", [-450, -300, -150, 0], "%-#.3g"),
                   bar("Inferno", 16, 0, 2.0, "Fluid speed (m/s)", [0, 0.5, 1.0, 1.5, 2.0], "%-#.3g"),
                   bar("Reds", 10, 0, 0.25, "Wall displacement (m)",
                       [0, 0.05, 0.10, 0.15, 0.20, 0.25], "%-#.3g", invert=True)]),
    "hess3d": (1164, [bar("Viridis", 256, 0, 0.63, "Fluid velocity magnitude (m/s)", [0, 0.2, 0.4, 0.6]),
                      bar("Reds", 256, 0, 16.2, "Flap displacement magnitude (mm)", [0, 4, 8, 12, 16],
                          invert=True)]),
    "hessmid": ((1046, 1181), [bar("Viridis", 14, 0, 0.63, "Fluid velocity magnitude (m/s)", [0, 0.2, 0.4, 0.6]),
                               bar("Reds", 12, 0, 16.2, "Flap displacement magnitude (mm)",
                                   [0, 4, 8, 12, 16], invert=True)]),
    "wom": (374, [bar("Blue Orange (divergent)", 16, -1.4, 1.4, "Axial fluid velocity (mm/s)",
                      [-1.4, -0.7, 0, 0.7, 1.4]),
                  bar("Reds", 10, 0, 0.6, "Wall radial displacement (mm)", [0, 0.2, 0.4, 0.6], invert=True)]),
}
cut, bars = SPEC[name]
cut, resume = cut if isinstance(cut, tuple) else (cut, None)
img = Image.open(src).convert("RGB")
W = img.width
H = 210
v = CreateView("RenderView")
v.ViewSize = [W, H]
v.OrientationAxesVisibility = 0
v.UseColorPaletteForBackground = 0
v.Background = [1, 1, 1]
nb = len(bars)
length = 0.28 if nb == 2 else 0.25
for i, b in enumerate(bars):
    lut = GetColorTransferFunction(f"bar{i}")
    lut.ApplyPreset(b["preset"], True)
    if b["invert"]:
        lut.InvertTransferFunction()
    lut.AutomaticRescaleRangeMode = "Never"
    lut.RescaleTransferFunction(b["lo"], b["hi"])
    lut.Discretize = 1
    lut.NumberOfTableValues = b["n"]
    sb = GetScalarBar(lut, v)
    sb.Title = b["title"]
    sb.ComponentTitle = ""
    sb.Visibility = 1
    sb.TitleColor = sb.LabelColor = [0, 0, 0]
    sb.TitleFontSize, sb.LabelFontSize = TITLE, LABEL
    sb.Orientation = "Horizontal"
    sb.WindowLocation = "Any Location"
    centre = (i + 0.5) / nb
    sb.Position = [centre - length / 2, 0.06]
    sb.ScalarBarLength = length
    sb.ScalarBarThickness = 24
    sb.AddRangeLabels = 0
    sb.UseCustomLabels = 1
    sb.CustomLabels = b["labels"]
    sb.LabelFormat = b["fmt"]
Render(v)
SaveScreenshot("/tmp/_field_colorbars_strip.png", v, ImageResolution=[W, H], TransparentBackground=0)
strip = Image.open("/tmp/_field_colorbars_strip.png").convert("RGB")
top = img.crop((0, 0, W, cut + 20))
rest = img.crop((0, resume, W, img.height)) if resume else None
outimg = Image.new("RGB", (W, top.height + strip.height + (rest.height if rest else 0)), "white")
outimg.paste(top, (0, 0))
outimg.paste(strip, (0, top.height))
if rest:
    outimg.paste(rest, (0, top.height + strip.height))
outimg.save(out)
print(name, "->", out, outimg.size)
