"""Row-partitioning helpers (pure Python, no MPI needed, so they are unit-testable)."""


def get_row_range(rank: int, size: int, height: int) -> tuple:
    """Static block split: return [start_row, end_row) owned by `rank`.

    The first `height % size` ranks get one extra row, so no row is lost
    and no row is computed twice, even when height is not divisible by size.
    """
    if size <= 0:
        raise ValueError("size must be positive")
    if not 0 <= rank < size:
        raise ValueError("rank must be in [0, size)")
    base_rows, remainder = divmod(height, size)
    start_row = rank * base_rows + min(rank, remainder)
    row_count = base_rows + (1 if rank < remainder else 0)
    return start_row, start_row + row_count


def make_chunks(height: int, chunk_size: int) -> list:
    """Dynamic split: list of [start, end) chunks handed out by the master in order."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    return [(s, min(s + chunk_size, height)) for s in range(0, height, chunk_size)]
