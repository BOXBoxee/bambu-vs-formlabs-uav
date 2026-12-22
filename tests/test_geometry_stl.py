"""Unit tests verifying generated binary STL meshes are valid, non-degenerate, and positively oriented."""

import struct
from pathlib import Path

import numpy as np

from src.geometry_3d import GENERATORS, export_all_stls, signed_volume


def test_all_generators_produce_valid_positive_volume_meshes():
    for part_id, fn in GENERATORS.items():
        tris = fn()
        assert tris.ndim == 3 and tris.shape[1:] == (3, 3), f"Bad shape for {part_id}"
        assert len(tris) >= 200, f"Too few triangles for {part_id}"
        assert np.isfinite(tris).all(), f"NaN/Inf detected in {part_id}"
        assert signed_volume(tris) > 0.0, f"Expected positive outward volume for {part_id}"


def test_binary_stl_export_format(tmp_path: Path):
    stats = export_all_stls(tmp_path)
    assert set(stats.keys()) == set(GENERATORS.keys())
    for part_id, info in stats.items():
        stl_path = Path(info["path"])
        data = stl_path.read_bytes()
        tri_count = struct.unpack("<I", data[80:84])[0]
        assert tri_count == info["triangles"]
        assert len(data) == 84 + 50 * tri_count
