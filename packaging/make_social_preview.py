"""Build docs/social-preview.png (1280x640) for GitHub's social preview and the website.

    python packaging/make_social_preview.py
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shot = mpimg.imread(os.path.join(ROOT, "docs", "screenshots", "water_table_tab.png"))
h, w = shot.shape[:2]
# Crop to the map area of the water-table tab (drop toolbar, settings dock and data table).
crop = shot[int(h * 0.30):int(h * 0.76), int(w * 0.215):int(w * 0.77)]

fig = plt.figure(figsize=(12.8, 6.4), dpi=100)
fig.patch.set_facecolor("#f7fafb")
ax = fig.add_axes([0.53, 0.08, 0.44, 0.84])
ax.imshow(crop)
ax.set_axis_off()
for side in ("left", "right", "top", "bottom"):
    ax.spines[side].set_visible(True)

fig.text(0.05, 0.74, "GroundFlow Pro", fontsize=40, fontweight="bold", color="#13212b")
fig.text(0.05, 0.62, "Free groundwater modeling\nfrom a well spreadsheet", fontsize=24, color="#1f6f9f",
         va="top", linespacing=1.25)
lines = ["Hydrogeologic cross sections", "Kriged water-table maps",
         "Calibrated MODFLOW-compatible model", "Sensitivity analysis + MODFLOW 6 export"]
for i, t in enumerate(lines):
    fig.text(0.05, 0.40 - i * 0.065, "•  " + t, fontsize=16, color="#50606b")
fig.text(0.05, 0.08, "Open source · Apache-2.0 · Windows, macOS, Linux", fontsize=13, color="#50606b")

out = os.path.join(ROOT, "docs", "social-preview.png")
fig.savefig(out, dpi=100, facecolor=fig.get_facecolor())
print("wrote", out)
