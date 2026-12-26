"""The Facebook and Instagram evidence must stay complete and must not name shops or the falsely entered payer."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import build_poland  # noqa: E402

DATA = json.loads((ROOT / "evidence" / "meta-ads.json").read_text())
REMOVED = json.loads((ROOT / "evidence" / "meta-removed.json").read_text())["removed"]


def test_every_ad_is_unique_and_has_a_picture():
    ids = [a["id"] for a in DATA["ads"]]
    assert len(ids) == len(set(ids))
    assert all((ROOT / "docs" / "meta" / f"{i}.jpg").exists() for i in ids)


def test_core_ads_all_hide_behind_decoys_and_reached_poland():
    core, other = build_poland.split(DATA["ads"])
    assert len(core) + len(other) == len(DATA["ads"])
    assert all(a["decoy_versions"] == a["versions"] - 1 for a in core)
    assert all(a["targeted"] == ["Poland"] for a in core)


def test_no_shop_address_or_payer_in_public_files():
    public = (json.dumps(DATA) + build_poland.build(DATA, REMOVED)).lower()
    for word in ("payer\"", "red bull", ".store", "netlify", "vapezona.com", "t.me/"):
        assert word not in public
