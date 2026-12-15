"""Deterministic protocol core: no I/O, no clocks, no network.

Every function in this package is a pure function of its inputs (plus the
cryptographic provider), so that independent nodes reach identical results.
"""
