from __future__ import annotations

from kflow_db import DEFAULT_ORG_ID, Base


def test_every_table_except_organizations_references_the_organization() -> None:
    tables = Base.metadata.tables
    assert "organizations" in tables
    for name, table in tables.items():
        if name == "organizations":
            continue
        assert "org_id" in table.c, f"{name} is missing org_id"
        column = table.c.org_id
        assert {fk.target_fullname for fk in column.foreign_keys} == {"organizations.id"}
        assert column.default is not None
        assert column.default.arg == DEFAULT_ORG_ID
        assert column.nullable is False
