"""Tests for Lasercut_jigsaw.py under inkex 1.4.

Every geometry test runs in three documents: mm (Inkscape 1.x default),
px (no viewBox) and scaled (2 mm per user unit).
"""

import importlib.util
import io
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


@pytest.mark.parametrize("kind", list(DOCS))
def test_pieces_are_row_and_column_strips(tmp_path, kind):
    """The experimental pieces option makes closed row and column strips
    (placed one jigsaw width to the right) for manual boolean ops."""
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


def test_inx_matches_script():
    inx = etree.parse(str(REPO / "Lasercut_jigsaw.inx"))
    ns = {"i": "http://www.inkscape.org/namespace/inkscape/extension"}
    assert not inx.xpath('//i:param[@type="description"]', namespaces=ns)
    assert not inx.xpath("//i:item", namespaces=ns)
    names = [p.get("name") for p in inx.xpath("//i:param", namespaces=ns)]
    known = {a.dest for a in jigsaw.LasercutJigsaw().arg_parser._actions}
    assert set(names) <= known
