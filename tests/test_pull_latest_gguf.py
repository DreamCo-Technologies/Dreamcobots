import hashlib
from scripts.pull_latest_gguf import ReleaseError, activate, sha256_file, validate_manifest

def manifest():
    payload = b"buddy-gguf"
    return {"artifact":"buddy-q4_k_m.gguf", "quantization":"Q4_K_M",
            "sha256":hashlib.sha256(payload).hexdigest(), "size_bytes":len(payload),
            "released_at_utc":"2026-12-20T00:00:00+00:00",
            "approved_for_user_release":True}

def test_manifest_requires_explicit_approval():
    item = manifest()
    item.pop("approved_for_user_release")
    try:
        validate_manifest(item, "releases/a.release.json")
        assert False, "expected fail-closed rejection"
    except ReleaseError:
        pass

def test_manifest_requires_q4_k_m():
    item = manifest()
    item["quantization"] = "Q5_K_M"
    try:
        validate_manifest(item, "releases/a.release.json")
        assert False, "expected rejection"
    except ReleaseError:
        pass

def test_manifest_rejects_path_traversal():
    item = manifest()
    item["artifact"] = "../model.gguf"
    try:
        validate_manifest(item, "releases/a.release.json")
        assert False, "expected rejection"
    except ReleaseError:
        pass

def test_manifest_accepts_complete_verified_record():
    assert validate_manifest(manifest(), "releases/buddy-q4_k_m.release.json")["quantization"] == "Q4_K_M"

def test_sha256_file(tmp_path):
    path = tmp_path / "model.gguf"
    path.write_bytes(b"buddy-gguf")
    assert sha256_file(path) == manifest()["sha256"]

def test_activation_switches_current_symlink(tmp_path):
    old, new = tmp_path/"old.gguf", tmp_path/"new.gguf"
    old.write_bytes(b"old")
    new.write_bytes(b"new")
    current = tmp_path/"current.gguf"
    current.symlink_to(old.name)
    activate(new, current, None, None, 1.0, 1)
    assert current.resolve() == new
