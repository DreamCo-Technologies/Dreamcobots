"""Offline proof of original asset geometry, packaging and safe local writes."""

import hashlib
import json
import math
import struct
import zlib
from pathlib import Path
from xml.etree import ElementTree

import pytest

from divisions.gaming_studio.asset_foundry import CATALOG, generate_pack


@pytest.fixture(scope="module")
def generated(tmp_path_factory):
    root = tmp_path_factory.mktemp("props") / "pack"
    return root, generate_pack(root)


def _glb(path):
    raw = path.read_bytes()
    magic, version, length = struct.unpack_from("<4sII", raw)
    assert (magic, version, length) == (b"glTF", 2, len(raw))
    size, kind = struct.unpack_from("<I4s", raw, 12)
    assert kind == b"JSON"
    doc = json.loads(raw[20 : 20 + size])
    size2, kind2 = struct.unpack_from("<I4s", raw, 20 + size)
    assert kind2 == b"BIN\x00"
    data = raw[28 + size :]
    assert len(data) == size2 == doc["buffers"][0]["byteLength"]

    def view(i):
        item = doc["bufferViews"][i]
        assert item["byteOffset"] % 4 == 0
        data_slice = data[item["byteOffset"] : item["byteOffset"] + item["byteLength"]]
        assert len(data_slice) == item["byteLength"]
        return data_slice

    def read_accessor(i):
        acc = doc["accessors"][i]
        dimension = {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[acc["type"]]
        code = {5125: "I", 5126: "f"}[acc["componentType"]]
        binary = view(acc["bufferView"])
        return list(struct.iter_unpack("<" + code * dimension, binary))

    primitive = doc["meshes"][0]["primitives"][0]
    attrs = primitive["attributes"]
    points = read_accessor(attrs["POSITION"])
    normals = read_accessor(attrs["NORMAL"])
    uv = read_accessor(attrs["TEXCOORD_0"])
    colors = read_accessor(attrs["COLOR_0"])
    indices = [x[0] for x in read_accessor(primitive["indices"])]
    assert len(points) == len(normals) == len(uv) == len(colors)
    assert len(indices) % 3 == 0 and len(indices) >= 36
    assert min(indices) == 0 and max(indices) < len(points)
    assert all(math.isclose(sum(x * x for x in n), 1, abs_tol=1e-5) for n in normals)
    assert all(math.isfinite(x) for row in points + uv + colors for x in row)
    for index in range(0, len(indices), 3):
        a, b, c = (points[i] for i in indices[index : index + 3])
        assert a != b and b != c and a != c
    material = doc["materials"][primitive["material"]]["pbrMetallicRoughness"]
    image = doc["images"][
        doc["textures"][material["baseColorTexture"]["index"]]["source"]
    ]
    png = view(image["bufferView"])
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    offset = 8
    pixels = b""
    while offset < len(png):
        length, kind = struct.unpack_from(">I4s", png, offset)
        payload = png[offset + 8 : offset + 8 + length]
        (checksum,) = struct.unpack_from(">I", png, offset + 8 + length)
        assert zlib.crc32(kind + payload) == checksum
        if kind == b"IHDR":
            assert struct.unpack(">IIBBBBB", payload) == (16, 16, 8, 6, 0, 0, 0)
        if kind == b"IDAT":
            pixels += payload
        offset += 12 + length
    assert offset == len(png)
    decoded = zlib.decompress(pixels)
    assert len(decoded) == 16 * (16 * 4 + 1)
    assert {196, 235, 255}.issubset(decoded)
    assert all(
        decoded[y * 65 + 1 + x * 4 + 3] == 255 for y in range(16) for x in range(16)
    )
    return len(indices) // 3, png


def test_all_pack_geometry_and_integrity(generated):
    root, manifest = generated
    assert len(CATALOG) == manifest["total_assets"] == len(manifest["assets"]) >= 100
    assert len(manifest["categories"]) == 7
    assert len({a["asset_id"] for a in manifest["assets"]}) == len(CATALOG)
    assert json.loads((root / "master_asset_catalog.json").read_text())[
        "total_assets"
    ] == len(CATALOG)
    meshes = set()
    for asset in manifest["assets"]:
        assert asset["runtime_behavior"] == "not_included"
        for receipt in asset["files"].values():
            path = Path(receipt["path"])
            assert not path.is_absolute() and ".." not in path.parts
            assert (
                hashlib.sha256((root / path).read_bytes()).hexdigest()
                == receipt["sha256"]
            )
        paths = {k: root / v["path"] for k, v in asset["files"].items()}
        triangles, embedded_png = _glb(paths["glb"])
        assert triangles == asset["triangle_count"]
        assert paths["png"].read_bytes() == embedded_png
        meshes.add(asset["files"]["glb"]["sha256"])
        obj = paths["obj"].read_text().splitlines()
        vertices = [line for line in obj if line.startswith("v ")]
        faces = [line for line in obj if line.startswith("f ")]
        assert len(faces) == asset["triangle_count"]
        assert len(vertices) == len(faces) * 3
        svg = ElementTree.parse(paths["svg"]).getroot()
        assert len(svg.findall("{http://www.w3.org/2000/svg}polygon")) == len(faces)
        scene = paths["tscn"].read_text()
        assert "res://" + asset["files"]["glb"]["path"] in scene
        assert "instance=ExtResource" in scene
        assert ("CollisionShape3D" in scene) == (asset["collision"] != "none")
    assert len(meshes) == len(CATALOG)


def test_repeat_generation_deterministic(generated, tmp_path):
    root, manifest = generated
    second = tmp_path / "pack"
    generate_pack(second)
    for asset in manifest["assets"]:
        for receipt in asset["files"].values():
            path = receipt["path"]
            assert (root / path).read_bytes() == (second / path).read_bytes()


def test_refuses_overwrite(tmp_path):
    root = tmp_path / "existing"
    root.mkdir()
    marker = root / "keep.txt"
    marker.write_text("untouched")
    with pytest.raises(FileExistsError):
        generate_pack(root)
    assert marker.read_text() == "untouched"
