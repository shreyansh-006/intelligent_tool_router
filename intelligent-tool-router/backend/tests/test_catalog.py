"""G-0a: catalog loads N tools dynamically; derived indexes are correct."""
from app.catalog.loader import Catalog
from app.catalog.mutation_handler import generate_synthetic_tools, scaled_catalog


def test_catalog_loads(catalog):
    assert catalog.count() == 64
    assert "finance" in catalog.clusters
    assert catalog.get("fin.get_revenue_report") is not None


def test_dedup_groups_discovered(catalog):
    assert len(catalog.near_duplicate_groups) >= 1
    grp = catalog.dedup_group_of.get("user.get_user")
    assert grp and "user.fetch_profile" in grp


def test_version_families_discovered(catalog):
    fams = catalog.version_families
    assert any(f.get("current") == "fin.create_invoice_v2" for f in fams)


def test_scales_to_arbitrary_n(catalog_raw):
    raw = scaled_catalog(catalog_raw, 200)
    cat = Catalog(raw)
    assert cat.count() == 200


def test_synthetic_tools_unique_ids():
    tools = generate_synthetic_tools(50)
    ids = [t["id"] for t in tools]
    assert len(ids) == len(set(ids))


def test_mutations(catalog):
    n = catalog.count()
    catalog.add_tool({"id": "x.new_tool", "name": "new_tool", "cluster": "finance",
                      "description": "brand new tool for testing add", "parameters": [],
                      "returns": {}})
    assert catalog.count() == n + 1
    catalog.remove_tool("x.new_tool")
    assert catalog.count() == n
