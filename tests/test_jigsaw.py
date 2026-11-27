"""Tests for Lasercut_jigsaw.py under inkex 1.4.

Every geometry test runs in three documents: mm (Inkscape 1.x default),
px (no viewBox) and scaled (2 mm per user unit).
"""

import importlib.util
import io
import os
import re
from pathlib import Path

import pytest

inkex = pytest.importorskip("inkex")
from lxml import etree  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("Lasercut_jigsaw", REPO / "Lasercut_jigsaw.py")
jigsaw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jigsaw)

DOCS = {
    # name: (svg attributes, page size in mm)
    "mm": ('width="210mm" height="297mm" viewBox="0 0 210 297"', (210, 297)),
    "px": ('width="1000" height="1000"', (1000 * 25.4 / 96, 1000 * 25.4 / 96)),
    "scaled": ('width="420mm" height="594mm" viewBox="0 0 210 297"', (420, 594)),
}

BASE = [
    "--width=100", "--height=80", "--units=mm", "--pieces_W=5", "--pieces_H=4",
    "--notch_percent=0.5", "--rand=0.4", "--use_seed=false", "--seed=12345",
    "--innerradius=5",
]


def make_doc(tmp_path, kind, layer_transform=None):
    attrs = DOCS[kind][0]
    tf = f' transform="{layer_transform}"' if layer_transform else ""
    path = tmp_path / f"{kind}.svg"
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        'xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd" '
        f"{attrs}>"
        '<sodipodi:namedview id="nv" inkscape:current-layer="layer1"/>'
        f'<g id="layer1" inkscape:groupmode="layer"{tf}/></svg>'
    )
    return path


def run(tmp_path, kind, *args, layer_transform=None):
    doc = make_doc(tmp_path, kind, layer_transform)
    out = io.BytesIO()
    jigsaw.LasercutJigsaw().run([*BASE, *args, str(doc)], output=out)
    return inkex.load_svg(io.BytesIO(out.getvalue())).getroot()


def by_label(svg, label):
    found = svg.xpath(f'//*[@inkscape:label="{label}"]')
    assert len(found) == 1, label
    return found[0]


def bbox_mm(svg, elem):
    bb = elem.bounding_box(elem.getparent().composed_transform())
    per_mm = svg.viewport_to_unit("1mm")
    return [v / per_mm for v in (bb.left, bb.top, bb.width, bb.height)]


@pytest.mark.parametrize("kind", list(DOCS))
def test_size_and_centred(tmp_path, kind):
    svg = run(tmp_path, kind)
    x, y, w, h = bbox_mm(svg, by_label(svg, "innerborder"))
    assert (w, h) == pytest.approx((100, 80), abs=0.01)
    page_w, page_h = DOCS[kind][1]
    assert (x + w / 2, y + h / 2) == pytest.approx((page_w / 2, page_h / 2), abs=0.01)


@pytest.mark.parametrize("kind", list(DOCS))
def test_border_and_radius_in_chosen_units(tmp_path, kind):
    svg = run(tmp_path, kind, "--border=true", "--borderwidth=10",
              "--outerradius=8", "--pack=Right")
    x, y, w, h = bbox_mm(svg, by_label(svg, "outerborder"))
    assert (w, h) == pytest.approx((120, 100), abs=0.01)
    # The rounded inner border starts at (0, radius).
    d = by_label(svg, "innerborder").get("d")
    start_y = float(re.match(r"M\s*\S+\s+(\S+)", d).group(1))
    assert start_y / svg.viewport_to_unit("1mm") == pytest.approx(5, abs=0.01)


@pytest.mark.parametrize("kind", ["mm", "px"])
def test_transformed_layer(tmp_path, kind):
    svg = run(tmp_path, kind, layer_transform="translate(20,30) scale(2)")
    x, y, w, h = bbox_mm(svg, by_label(svg, "innerborder"))
    assert (w, h) == pytest.approx((100, 80), abs=0.01)
    page_w, page_h = DOCS[kind][1]
    assert (x + w / 2, y + h / 2) == pytest.approx((page_w / 2, page_h / 2), abs=0.01)


@pytest.mark.parametrize("cols,rows", [(5, 4), (2, 7), (9, 3)])
def test_piece_count(tmp_path, cols, rows):
    svg = run(tmp_path, "mm", f"--pieces_W={cols}", f"--pieces_H={rows}")
    ids = [e.get("id") for e in svg.iter() if e.get("id")]
    assert len([i for i in ids if i.startswith("XDiv")]) == cols - 1
    assert len([i for i in ids if i.startswith("YDiv")]) == rows - 1


def test_seed_repeatable_and_random_differs(tmp_path):
    a = run(tmp_path, "mm", "--seed=42").tostring()
    b = run(tmp_path, "mm", "--seed=42").tostring()
    c = run(tmp_path, "mm", "--seed=43").tostring()
    assert a == b
    assert a != c
    r1 = run(tmp_path, "mm", "--use_seed=true").tostring()
    r2 = run(tmp_path, "mm", "--use_seed=true").tostring()
    assert r1 != r2


def no_inkscape(*args, **kwargs):
    raise inkex.command.CommandNotFound("inkscape")


@pytest.mark.parametrize("kind", list(DOCS))
def test_pieces_fallback_row_and_column_strips(tmp_path, kind, monkeypatch):
    """Without an Inkscape to run, the pieces option leaves closed row and
    column strips (one jigsaw width to the right) for manual boolean ops."""
    monkeypatch.setattr(inkex.command, "inkscape_command", no_inkscape)
    svg = run(tmp_path, kind, "--pieces=true")
    jx, jy, jw, jh = bbox_mm(svg, by_label(svg, "innerborder"))
    rows = [e for e in svg.iter() if (e.get("id") or "").startswith("RowPieces")]
    cols = [e for e in svg.iter() if (e.get("id") or "").startswith("ColPieces")]
    assert len(rows) == 4 and len(cols) == 5
    for e in rows:
        x, y, w, h = bbox_mm(svg, e)
        assert (x, w) == pytest.approx((jx + jw, jw), abs=0.01)
        assert jy - 0.01 <= y and y + h <= jy + jh + 0.01
    for e in cols:
        x, y, w, h = bbox_mm(svg, e)
        assert (y, h) == pytest.approx((jy, jh), abs=0.01)
        assert jx + jw - 0.01 <= x and x + w <= jx + 2 * jw + 0.01
        # a column strip is about one column wide, not the whole jigsaw
        assert w < jw / 5 * 1.6


def pieces_of(svg):
    pieces = {}
    for e in svg.iter():
        m = re.match(r"Piece_(\d+)_(\d+)$", e.get(inkex.addNS("label", "inkscape")) or "")
        if m:
            pieces[(int(m.group(1)), int(m.group(2)))] = e
    return pieces


needs_inkscape = pytest.mark.skipif(not inkex.command.is_inkscape_available()
                                    and not os.environ.get("REQUIRE_INKSCAPE"),
                                    reason="needs the inkscape executable")


@needs_inkscape
@pytest.mark.parametrize("kind", list(DOCS))
def test_separated_pieces(tmp_path, kind):
    """Each piece is a row strip intersected with a column strip by Inkscape,
    sitting in its own cell; the grid lines and inner border are gone."""
    svg = run(tmp_path, kind, "--pieces=true", "--border=true", "--pack=Right")
    pieces = pieces_of(svg)
    assert sorted(pieces) == [(r, c) for r in range(1, 5) for c in range(1, 6)]
    assert not svg.xpath('//*[@inkscape:label="innerborder"]')
    assert not [e for e in svg.iter() if (e.get("id") or "").startswith(("XDiv", "YDiv", "RowPieces", "ColPieces"))]
    by_label(svg, "outerborder")
    page_w, page_h = DOCS[kind][1]
    jx, jy = (page_w - 100) / 2, (page_h - 80) / 2
    cw, ch = 100 / 5, 80 / 4
    for (r, c), e in pieces.items():
        x, y, w, h = bbox_mm(svg, e)
        # a cell plus knobs, centred near the cell centre
        assert cw * 0.8 < w < cw * 1.6 and ch * 0.8 < h < ch * 1.6
        assert x + w / 2 == pytest.approx(jx + (c - 0.5) * cw, abs=cw * 0.25)
        assert y + h / 2 == pytest.approx(jy + (r - 0.5) * ch, abs=ch * 0.25)
    # the top-left piece starts at the corner of the jigsaw frame
    x, y, w, h = bbox_mm(svg, pieces[(1, 1)])
    assert (x, y) == pytest.approx((jx, jy), abs=0.01)


@needs_inkscape
def test_separated_pieces_shift(tmp_path):
    plain = run(tmp_path, "mm", "--pieces=true", "--pieces_W=3", "--pieces_H=2")
    spread = run(tmp_path, "mm", "--pieces=true", "--pieces_W=3", "--pieces_H=2", "--shift=50")
    a, b = pieces_of(plain), pieces_of(spread)
    cw, ch = 100 / 3, 80 / 2
    for (r, c) in a:
        xa, ya, _, _ = bbox_mm(plain, a[(r, c)])
        xb, yb, _, _ = bbox_mm(spread, b[(r, c)])
        assert xb - xa == pytest.approx((c - 2) * cw / 2, abs=0.01)
        assert yb - ya == pytest.approx((r - 1.5) * ch / 2, abs=0.01)


@pytest.mark.parametrize("kind", ["mm", "scaled"])
def test_part_size(tmp_path, kind):
    """sizetype=partsize: width and height are of one piece."""
    svg = run(tmp_path, kind, "--sizetype=partsize", "--width=20", "--height=15")
    x, y, w, h = bbox_mm(svg, by_label(svg, "innerborder"))
    assert (w, h) == pytest.approx((100, 60), abs=0.01)


def test_colours_and_label(tmp_path):
    svg = run(tmp_path, "mm", "--border=true", "--color_border=4278190335",
              "--color_jigsaw=16711935")
    for label in ("innerborder", "outerborder", "BG"):
        assert by_label(svg, label).style["stroke"] == "#ff0000"
    line = svg.getElementById("YDiv1")
    assert line.style["stroke"] == "#00ff00"
    assert float(line.style["stroke-opacity"]) == 1
    assert svg.xpath('//*[@inkscape:label="Jigsaw:X5:Y4 (20 pieces)"]')


def test_inx_matches_script():
    inx = etree.parse(str(REPO / "Lasercut_jigsaw.inx"))
    ns = {"i": "http://www.inkscape.org/namespace/inkscape/extension"}
    assert not inx.xpath('//i:param[@type="description"]', namespaces=ns)
    assert not inx.xpath("//i:item", namespaces=ns)
    names = [p.get("name") for p in inx.xpath("//i:param", namespaces=ns)]
    known = {a.dest for a in jigsaw.LasercutJigsaw().arg_parser._actions}
    assert set(names) <= known
