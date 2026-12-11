"""Reading a Postgres dump as a stream (P2-T05.1), on a small made-up dump."""

from __future__ import annotations

import pytest

from vetai.ontology.dump import DumpError, fields, lines

DUMP = rb"""SET x = 1;
COPY kb.term (id, "name", note) FROM stdin;
1	first\tname	\N
2	COPY not.a_table (id) FROM stdin;	back@slash
\.
SELECT 1;
COPY kb.empty (id) FROM stdin;
\.
""".replace(b"@", b"\x5c\x5c").splitlines(keepends=True)


def test_rows_are_read_table_by_table() -> None:
    read = list(lines(DUMP))
    assert [(t, c) for t, c, row in read if row is None] == [
        ("kb.term", ("id", "name", "note")),
        ("kb.empty", ("id",)),
    ]
    assert [fields(row) for _, _, row in read if row is not None] == [
        ["1", "first\tname", None],
        ["2", "COPY not.a_table (id) FROM stdin;", "back\x5cslash"],
    ]


def test_a_dump_cut_short_is_an_error() -> None:
    with pytest.raises(DumpError, match=r"kb\.term"):
        list(lines(DUMP[:3]))
