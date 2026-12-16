"""Unit tests for the row partitioning (static split + dynamic chunks).

Run:  python3 -m pytest tests/      (or without pytest: python3 -m tests.test_partition)
"""

from src.partition import get_row_range, make_chunks


def _covered_rows(ranges):
    rows = []
    for start, end in ranges:
        rows.extend(range(start, end))
    return rows


def test_even_split_300_rows_6_ranks():
    ranges = [get_row_range(r, 6, 300) for r in range(6)]
    assert ranges == [(0, 50), (50, 100), (100, 150), (150, 200), (200, 250), (250, 300)]


def test_uneven_split_has_no_gaps_or_overlaps():
    for height in (1, 7, 101, 299, 300, 301):
        for size in range(1, 9):
            ranges = [get_row_range(r, size, height) for r in range(size)]
            assert _covered_rows(ranges) == list(range(height)), (height, size)
            counts = [e - s for s, e in ranges]
            assert max(counts) - min(counts) <= 1, (height, size, counts)


def test_more_ranks_than_rows():
    ranges = [get_row_range(r, 5, 3) for r in range(5)]
    assert _covered_rows(ranges) == [0, 1, 2]
    assert ranges[3] == (3, 3) and ranges[4] == (3, 3)


def test_dynamic_chunks_cover_every_row_once():
    for height in (1, 50, 299, 300):
        for chunk in (1, 2, 5, 7, 25, 300, 1000):
            assert _covered_rows(make_chunks(height, chunk)) == list(range(height))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
