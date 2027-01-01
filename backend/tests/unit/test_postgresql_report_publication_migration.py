"""Exact G17AJ migration graph, predecessor bytes and offline permission SQL."""

from __future__ import annotations

import hashlib
import io
import runpy
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from alembic import command

BACKEND = Path(__file__).resolve().parents[2]
MIGRATION = BACKEND / "alembic/versions/g17aj0013_add_report_publication_permissions.py"


def test_linear_graph_and_twelve_file_sha256_predecessors() -> None:
    module = runpy.run_path(str(MIGRATION))
    expected = module["_PREDECESSOR_HASHES"]
    assert len(expected) == 12
    assert {
        name: hashlib.sha256((MIGRATION.parent / name).read_bytes()).hexdigest()
        for name in expected
    } == expected
    script = ScriptDirectory.from_config(Config(str(BACKEND / "alembic.ini")))
    revisions = tuple(script.walk_revisions())
    assert script.get_heads() == ["r6rp0220"]
    assert script.get_bases() == ["g16b0001"]
    assert len(revisions) == 219
    for head, parent in (
        ("r6rp0220", "r6ex0219"),
        ("r6ex0219", "r6su0218"),
        ("r6su0218", "r6tw0217"),
        ("r6tw0217", "r6el0216"),
        ("r6el0216", "r6tn0215"),
        ("r6tn0215", "r6pz0214"),
        ("r6pz0214", "r6rt0213"),
        ("r6rt0213", "r6re0212"),
        ("r6re0212", "r6sr0211"),
        ("r6sr0211", "r6sz0210"),
        ("r6sz0210", "r6nz0209"),
        ("r6nz0209", "r6fz0208"),
        ("r6fz0208", "r6ov0207"),
        ("r6ov0207", "r6rp0206"),
        ("r6rp0206", "r6sf0205"),
        ("r6sf0205", "r6pa0204"),
        ("r6pa0204", "r6pn0203"),
        ("r6pn0203", "r6pb0202"),
        ("r6pb0202", "r6pi0201"),
        ("r6pi0201", "r6pr0200"),
        ("r6pr0200", "r6pe0199"),
        ("r6pe0199", "r6pc0198"),
        ("r6pc0198", "r6rp0197"),
        ("r6rp0197", "r6ct0196"),
        ("r6ct0196", "r6op0195"),
        ("r6op0195", "r6cp0194"),
        ("r6cp0194", "r6ip0193"),
        ("r6ip0193", "r6fs0192"),
        ("r6fs0192", "r6th0191"),
        ("r6th0191", "r6sr0190"),
        ("r6sr0190", "r6or0189"),
        ("r6or0189", "r6sx0188"),
        ("r6sx0188", "r6rg0187"),
        ("r6rg0187", "r6dr0186"),
        ("r6dr0186", "r6cy0185"),
        ("r6cy0185", "r6cr0184"),
        ("r6cr0184", "r6or0183"),
        ("r6or0183", "r6sl0182"),
        ("r6sl0182", "r6lr0181"),
        ("r6lr0181", "r6sp0180"),
        ("r6sp0180", "r6cd0179"),
        ("r6cd0179", "r6sr0178"),
        ("r6sr0178", "r6ko0177"),
        ("r6ko0177", "r6rt0176"),
        ("r6rt0176", "r6it0175"),
        ("r6it0175", "r6rv0174"),
        ("r6rv0174", "r6rr0173"),
        ("r6rr0173", "r6rc0172"),
        ("r6rc0172", "r6dr0171"),
        ("r6dr0171", "r6ac0170"),
        ("r6ac0170", "r6st0169"),
        ("r6st0169", "r6sr0168"),
        ("r6sr0168", "r6cc0167"),
        ("r6cc0167", "r6sc0166"),
        ("r6sc0166", "r6it0165"),
        ("r6it0165", "r6pd0164"),
        ("r6pd0164", "r6pi0163"),
        ("r6pi0163", "r6po0162"),
        ("r6po0162", "r6so0161"),
        ("r6so0161", "r6pt0160"),
        ("r6pt0160", "r6al0159"),
        ("r6al0159", "r6sp0158"),
        ("r6sp0158", "r6cp0157"),
        ("r6cp0157", "r6ce0156"),
        ("r6ce0156", "r6rr0155"),
        ("r6rr0155", "r6vr0154"),
        ("r6vr0154", "r6rc0153"),
        ("r6rc0153", "r6ra0152"),
        ("r6ra0152", "r6rd0151"),
        ("r6rd0151", "r6rh0150"),
        ("r6rh0150", "r6pd0149"),
        ("r6pd0149", "r6es0148"),
        ("r6es0148", "r6af0147"),
        ("r6af0147", "r6be0146"),
        ("r6be0146", "r6lf0145"),
        ("r6lf0145", "r6qf0144"),
        ("r6qf0144", "r6fc0143"),
        ("r6fc0143", "r6fs0142"),
        ("r6fs0142", "r6vp0141"),
        ("r6vp0141", "r6re0140"),
        ("r6re0140", "r6sf0139"),
        ("r6sf0139", "r6ar0138"),
        ("r6ar0138", "r6fe0137"),
        ("r6fe0137", "r6rf0136"),
        ("r6rf0136", "r6rd0135"),
        ("r6rd0135", "r6sf0134"),
        ("r6sf0134", "r6vr0133"),
        ("r6vr0133", "r6vq0132"),
        ("r6vq0132", "r6pf0131"),
        ("r6pf0131", "r6rd0130"),
        ("r6rd0130", "r6sv0129"),
        ("r6sv0129", "r6cg0128"),
        ("r6cg0128", "r6re0127"),
        ("r6re0127", "r6tr0126"),
        ("r6tr0126", "r6sf0125"),
        ("r6sf0125", "r6tf0124"),
        ("r6tf0124", "r6rb0123"),
        ("r6rb0123", "r6lr0122"),
        ("r6lr0122", "r6lf0121"),
        ("r6lf0121", "r6hk0120"),
        ("r6hk0120", "r6fg0119"),
        ("r6fg0119", "r6cg0118"),
        ("r6cg0118", "r6sg0117"),
        ("r6sg0117", "r6rr0116"),
        ("r6rr0116", "r6rf0115"),
        ("r6rf0115", "r6sq0114"),
        ("r6sq0114", "r6pr0113"),
        ("r6pr0113", "r6er0112"),
        ("r6er0112", "r6cf0111"),
        ("r6cf0111", "r6uw0110"),
        ("r6uw0110", "r6ob0109"),
        ("r6ob0109", "r6fp0108"),
        ("r6fp0108", "r6qf0107"),
        ("r6qf0107", "r6pr0106"),
        ("r6pr0106", "r6qp0105"),
        ("r6qp0105", "r6qr0104"),
    ):
        assert (revisions[0].revision, revisions[0].down_revision) == (head, parent)
        assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
        revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6qr0104",
        "r6md0103",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6md0103",
        "r6of0102",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6of0102",
        "r6vo0101",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vo0101",
        "r6rr0100",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rr0100",
        "r6hs0099",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6hs0099",
        "r6ds0098",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ds0098",
        "r6ei0097",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ei0097",
        "r6sb0096",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sb0096",
        "r6sr0095",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sr0095",
        "r6eo0094",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6eo0094",
        "r6ef0093",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ef0093",
        "r6oa0092",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6oa0092",
        "r6os0091",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6os0091",
        "r4mf0089",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4mf0089",
        "r6sr0088",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sr0088",
        "r6pr0087",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pr0087",
        "r6rw0086",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rw0086",
        "r6cr0085",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6cr0085",
        "r6es0084",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6es0084",
        "r6sd0083",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sd0083",
        "r6nr0082",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6nr0082",
        "r6wv0081",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wv0081",
        "r6wr0080",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wr0080",
        "r6wa0079",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6wa0079",
        "r6ew0078",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ew0078",
        "r6gc0077",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6gc0077",
        "r6po0076",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6po0076",
        "r6af0075",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6af0075",
        "r6np0074",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6np0074",
        "r6da0073",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6da0073",
        "r6hr0072",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6hr0072",
        "r6mc0071",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6mc0071",
        "r6pq0070",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pq0070",
        "r6sv0069",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sv0069",
        "r6st0068",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6st0068",
        "r6pe0067",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pe0067",
        "r5or0066",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5or0066",
        "r6rc0065",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6rc0065",
        "r6ar0064",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ar0064",
        "r6bp0063",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6bp0063",
        "r6bc0062",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6bc0062",
        "r1bc0061",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1bc0061",
        "r6an0060",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6an0060",
        "r4ar0059",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ar0059",
        "r6cp0058",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6cp0058",
        "r6am0057",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6am0057",
        "r5si0056",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5si0056",
        "r5ir0055",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ir0055",
        "r6ss0054",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6ss0054",
        "r4qw0053",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4qw0053",
        "r1dp0052",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1dp0052",
        "r1ar0051",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1ar0051",
        "r1ci0050",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r1ci0050",
        "r4fr0049",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4fr0049",
        "r6vs0048",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vs0048",
        "r4fq0047",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4fq0047",
        "r4ri0046",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ri0046",
        "r4me0045",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4me0045",
        "r4mr0044",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4mr0044",
        "r4sr0043",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4sr0043",
        "r6vc0042",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6vc0042",
        "r12lv0041",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r12lv0041",
        "r11tp0040",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r11tp0040",
        "r10jr0039",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r10jr0039",
        "r9rt0038",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r9rt0038",
        "r8da0037",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r8da0037",
        "r7dr0036",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r7dr0036",
        "r6pv0035",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6pv0035",
        "r6nv0034",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6nv0034",
        "r4wb0033",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4wb0033",
        "r4ni0032",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4ni0032",
        "r5ic0031",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ic0031",
        "r4pa0030",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4pa0030",
        "r4tr0029",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r4tr0029",
        "r6sc0028",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r6sc0028",
        "r5na0027",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5na0027",
        "r5ri0026",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5ri0026"
    assert revisions[0].down_revision == "r5ae0025"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert (revisions[0].revision, revisions[0].down_revision) == (
        "r5ae0025",
        "r5pt0024",
    )
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5pt0024"
    assert revisions[0].down_revision == "r5pc0023"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5pc0023"
    assert revisions[0].down_revision == "r5ir0022"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5ir0022"
    assert revisions[0].down_revision == "r5su0021"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r5su0021"
    assert revisions[0].down_revision == "r4jg0020"
    assert not revisions[0].is_branch_point and not revisions[0].is_merge_point
    revisions = revisions[1:]
    assert revisions[0].revision == "r4jg0020"
    assert revisions[0].down_revision == "r4oc0019"
    assert revisions[1].revision == "r4oc0019"
    assert revisions[1].down_revision == "r1lm0018"
    assert revisions[2].revision == "r1lm0018"
    assert revisions[2].down_revision == "r5ps0017"
    assert revisions[3].revision == "r5ps0017"
    assert revisions[3].down_revision == "r4it0016"
    assert revisions[4].revision == "r4it0016"
    assert revisions[4].down_revision == "r4ad0015"
    assert revisions[5].down_revision == "g18m0014"
    assert revisions[6].down_revision == "g17aj0013"
    assert revisions[7].down_revision == "g17ai0012"
    assert revisions[8].down_revision == "g16v0011"
    assert all(not row.is_branch_point and not row.is_merge_point for row in revisions)


def test_offline_sql_is_only_the_selected_permission_bridge() -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.output_buffer = io.StringIO()
    command.upgrade(config, "g17ai0012:g17aj0013", sql=True)
    upgrade = config.output_buffer.getvalue()
    config.output_buffer = io.StringIO()
    command.downgrade(config, "g17aj0013:g17ai0012", sql=True)
    downgrade = config.output_buffer.getvalue()
    assert upgrade.count("CREATE FUNCTION ") == 1
    assert upgrade.count("CREATE POLICY ") == 1
    assert upgrade.count("GRANT UPDATE (") == 1
    assert "CREATE OR REPLACE" not in upgrade
    assert "SECURITY DEFINER" in upgrade
    assert "CALLED ON NULL INPUT" in upgrade
    assert "VOLATILE PARALLEL UNSAFE" in upgrade
    assert "search_path = pg_catalog, gmi, pg_temp" in upgrade
    assert upgrade.index("SET LOCAL ROLE gmi_auth_function_owner") < upgrade.index(
        "CREATE FUNCTION gmi.lock_automatic_report_owner"
    )
    assert upgrade.index("REVOKE ALL ON FUNCTION") < upgrade.index(
        "GRANT EXECUTE ON FUNCTION"
    )
    assert "EXCEPTION WHEN invalid_text_representation" in upgrade
    assert "FOR UPDATE;" in upgrade
    assert "RETURN FOUND;" in upgrade
    assert "FROM PUBLIC, gmi_preauth_runtime, gmi_auth_runtime" in upgrade
    for forbidden in (
        "CREATE TABLE",
        "CREATE INDEX",
        "CREATE ROLE",
        "CREATE TRIGGER",
        "CREATE EXTENSION",
        "UPDATE gmi.users",
        "CASCADE",
        "IF EXISTS",
        "IF NOT EXISTS",
        "ON CONFLICT",
        "NOWAIT",
        "SKIP LOCKED",
    ):
        assert forbidden not in upgrade
    assert "DROP FUNCTION gmi.lock_automatic_report_owner(uuid) RESTRICT" in downgrade
    assert "DROP POLICY automatic_reports_authenticated_retire" in downgrade
    assert "REVOKE UPDATE (" in downgrade
    for forbidden in (
        "DROP TABLE",
        "DELETE FROM gmi.",
        "TRUNCATE",
        "CASCADE",
        "NO FORCE ROW LEVEL SECURITY",
        "DISABLE ROW LEVEL SECURITY",
    ):
        assert forbidden not in downgrade
    columns = runpy.run_path(str(MIGRATION))["RETIREMENT_COLUMNS"]
    assert len(columns) == 13
    assert not {
        "owner_user_id",
        "report_id",
        "scope_sha256",
        "root_report_id",
        "generation_number",
        "saved_at",
        "generated_at",
    }.intersection(columns)
