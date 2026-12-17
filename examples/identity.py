"""Generate editable vector artwork with system fonts and fixed backgrounds."""

from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "docs" / "assets"
OUT.mkdir(exist_ok=True, parents=True)
navy = "#0c2842"
mint = "#52e2c3"


def svg(name, w, h, body, bg=navy):
    (OUT / f"{name}.svg").write_text(
        f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<rect width="100%" height="100%" rx="20" fill="{bg}"/>
<g font-family="DejaVu Sans,Arial,sans-serif">{body}</g></svg>''',
        encoding="utf-8",
    )


def label(x, y, s, size, color="white", weight=400):
    return f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" font-weight="{weight}">{s}</text>'


grid = "".join(
    f'<path d="M{i} 20V180 M20 {i}H180" stroke="#29506b" stroke-width="2"/>'
    for i in range(40, 181, 40)
)
mark = (
    grid
    + """<g fill="none" stroke-linecap="round" stroke-width="10">
<path d="M25 126 C90 126 78 57 156 57" stroke="#fff"/>
<path d="M45 150 C119 150 97 83 176 83" stroke="#52e2c3"/>
<path d="M25 98 Q58 98 77 60" stroke="#78a6cf"/></g>
<circle cx="83" cy="99" r="13" fill="#52e2c3" stroke="#0c2842" stroke-width="5"/>
<circle cx="156" cy="57" r="9" fill="white"/>
<path d="M155 144V112 M144 123L155 112L166 123" fill="none" stroke="#52e2c3" stroke-width="5"/>"""
)
svg("logo", 200, 200, mark)
waves = "".join(
    f'<path d="M715 {220 + i * 5} Q846 {180 + i * 6} 902 {97 + i * 6} T1150 {29 + i * 8}" fill="none" stroke="{mint}" opacity="{0.14 + i * 0.028}" stroke-width="2"/>'
    for i in range(19)
)
svg(
    "banner",
    1100,
    238,
    waves
    + f'<g transform="translate(24 19)">{mark}</g>'
    + label(254, 111, "AtomCorrect", 68, "white", 700)
    + label(258, 161, "Atmospheric Model Correction Toolkit", 25, mint),
)
for kind, title, rows in [
    (
        "architecture",
        "Software architecture",
        [
            ("Entry points", "Python  ·  run / predict_csv", "CLI  ·  run / predict"),
            (
                "Orchestration",
                "pipeline  ·  YAML experiments",
                "inference  ·  saved bundle",
            ),
            (
                "Scientific modules",
                "io + validation  ·  station and time keys",
                "models + calibration  ·  residuals",
            ),
            (
                "Evidence",
                "diagnostics + metrics  ·  grouped scores",
                "CSV / HTML / metadata / joblib",
            ),
        ],
    ),
    (
        "workflow",
        "How a holdout experiment works",
        [
            ("01    Align", "CSV or IOAPI + observations", "Station ID × UTC instant"),
            ("02    Partition", "Time / space / joint", "Record excluded rows"),
            (
                "03    Train",
                "Fit imputer and residual regressor",
                "Floor corrected values at zero",
            ),
            (
                "04    Calibrate",
                "Absolute errors on calibration pairs",
                "Freeze interval radius",
            ),
            (
                "05    Test",
                "Predict once on held-out rows",
                "Paired scores and episodes",
            ),
        ],
    ),
]:
    body = label(38, 51, title, 28, navy, 700)
    for i, (a, b, c) in enumerate(rows):
        y = 80 + i * 84
        body += f'<rect x="32" y="{y}" width="1036" height="64" rx="10" fill="white"/>'
        body += (
            label(49, y + 39, a, 18, "#00736d", 700)
            + label(273, y + 39, b, 17, navy)
            + label(698, y + 39, c, 17, navy)
        )
        if i:
            body += f'<path d="M65 {y - 20}v17m-6 -6l6 6 6 -6" stroke="#008579" stroke-width="2" fill="none"/>'
    svg(kind, 1100, 90 + 84 * len(rows), body, "#eaf3f6")
