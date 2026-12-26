"""Tests for dynamic BCB SGS date chunk builder."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from macro_nowcast.config import BCB_DATE_CHUNKS, build_bcb_date_chunks


def _parse_br_date(s: str) -> date:
    return datetime.strptime(s, "%d/%m/%Y").date()


def test_bcb_date_chunks_never_exceed_10_years_and_cover_today() -> None:
    today = date.today()
    chunks = build_bcb_date_chunks(start_year=2010)

    assert len(chunks) >= 2
    assert chunks == BCB_DATE_CHUNKS

    prev_end: date | None = None
    for start_str, end_str in chunks:
        start_dt = _parse_br_date(start_str)
        end_dt = _parse_br_date(end_str)
        assert start_dt <= end_dt
        # BCB SGS enforces <= 10 years per request
        assert (end_dt.year - start_dt.year) < 10
        assert (end_dt - start_dt).days <= 3653
        if prev_end is not None:
            assert (start_dt - prev_end).days == 1
        prev_end = end_dt

    assert _parse_br_date(chunks[0][0]) == date(2010, 1, 1)
    last_end = _parse_br_date(chunks[-1][1])
    assert last_end == today
    assert last_end.year == today.year


def test_bcb_date_chunks_multi_decade_and_invalid_end_date() -> None:
    chunks = build_bcb_date_chunks(start_year=2010, end_date=date(2035, 6, 15))
    assert chunks == [
        ("01/01/2010", "31/12/2019"),
        ("01/01/2020", "31/12/2029"),
        ("01/01/2030", "15/06/2035"),
    ]

    with pytest.raises(ValueError, match="end_date"):
        build_bcb_date_chunks(start_year=2010, end_date=date(2009, 12, 31))
