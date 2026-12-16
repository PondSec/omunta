"""Byte-budgeted pages of an append-only, peer-local history."""
from ..core.codec import MAX_WIRE, Reject, encode

PAGE_RECORDS = 32


def page(records, envelope, start, end, limit=PAGE_RECORDS, budget=None):
    """Include the exact canonical envelope and separators in the byte budget.

    An oversized object stops the cursor. Skipping it would falsely imply
    coverage, even when later records can be processed independently. Since
    v0.22 the receiver then fetches that single object in authenticated
    fragments (chunks.py) and the cursor continues after it.
    """
    budget = MAX_WIRE if budget is None else budget
    selected = []
    byte_count = 0
    index = start
    while index < end and len(selected) < limit:
        record = records(index)
        try:
            size = len(encode(record))
            candidate = envelope(index + 1, index + 1 < end, False)
            fits = len(encode(candidate)) + byte_count + size + len(selected) <= budget
        except Reject:
            fits = False
        if not fits:
            if not selected:
                return envelope(index, False, True)
            break
        selected.append(record)
        byte_count += size
        index += 1
    result = envelope(index, index < end, False)
    result["records"] = selected
    return result
