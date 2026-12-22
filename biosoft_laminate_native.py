"""One isolated FEBio axial research attempt, using an explicitly pinned executable."""
import hashlib
import re
import stat
import struct
import subprocess
import uuid

from biosoft_laminate_axial import verify_axial, make_profile, review_axial_log
from biosoft_laminate_deck_job import bounded, canonical, digest, receipt

_LOG_LIMIT = 20_000_000
_PLOT_LIMIT = 256_000_000
_EXE_LIMIT = 512_000_000
_VERSION = r"4\.13(?:\.\d+)?(?:\.[a-fA-F0-9]+)?"


def _open_regular(path, limit):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
        raise ValueError(f"missing, empty, oversized or non-regular file: {path.name}")
    return path.open("rb")


def _read(path, limit):
    with _open_regular(path, limit) as stream:
        data = stream.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise ValueError(f"invalid artifact size: {path.name}")
    return data


def _identify(exe, pin):
    if not re.fullmatch(r"[0-9a-fA-F]{64}", pin):
        raise ValueError("provide the independently verified executable SHA-256")
    with _open_regular(exe, _EXE_LIMIT) as f:
        marker = f.read(4)
        f.seek(0)
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if marker[:2] != b"MZ" and marker != b"\x7fELF":
        raise ValueError("expected a native Windows PE or Linux ELF executable")
    if actual != pin.lower():
        raise ValueError("FEBio executable SHA-256 mismatch")
    return actual


def _invoke(exe, args, cwd, name, timeout):
    with (cwd / name).open("xb") as log:
        result = subprocess.run([str(exe), *args], cwd=cwd, stdout=log,
                                stderr=subprocess.STDOUT, check=False, timeout=timeout)
    return result.returncode


def _probe(exe, cwd, pin, version):
    if not re.fullmatch(_VERSION, version):
        raise ValueError("expected an exact FEBio 4.13 version string")
    _identify(exe, pin)
    code = _invoke(exe, ["-noconfig", "-info", "-norun"], cwd, "probe.txt", 15)
    raw = _read(cwd / "probe.txt", 64_000)
    found = re.findall(r"(?m)^FEBio version[ \t]*=[ \t]*([^\r\n]+)", raw.decode("utf-8", errors="replace"))
    if code not in (0, 1) or [s.strip() for s in found] != [version]:
        raise ValueError("FEBio version probe did not match the pinned version")
    return {"exit_code": code, "version": version, "sha256": digest(raw)}


def _plot_identity(path):
    # Verify the FEBio magic and root prefix, not the numerical state chunks.
    with _open_regular(path, _PLOT_LIMIT) as stream:
        prefix = stream.read(12)
        if len(prefix) != 12:
            raise ValueError("truncated FEBio plot header")
        magic, root, size = struct.unpack("<III", prefix)
        stream.seek(0, 2)
        length = stream.tell()
        if (magic, root) != (0x00464542, 0x01000000) or not 0 < size <= length - 12:
            raise ValueError("invalid FEBio plot prefix")
        stream.seek(0)
        return {"sha256": hashlib.file_digest(stream, "sha256").hexdigest(), "size_bytes": length,
                "validation": "header_only"}


def execute(job, input_dir, out, executable, sha256, version):
    manifest = verify_axial(job, input_dir)
    # Reconfirm the snapshotted bytes, including across the initial readback.
    fixed = bounded(input_dir / "laminate.feb")
    planned = bounded(input_dir / "laminate_axial.feb")
    fixed_meta = receipt(job, fixed)
    if (digest(canonical(fixed_meta) + b"\n") != manifest["fixed_receipt_sha256"] or
            planned != make_profile(job, fixed) or digest(planned) != manifest["reaction_deck_sha256"]):
        raise ValueError("prepared deck changed before snapshot")
    if executable.suffix.lower() in {".bat", ".cmd", ".ps1"}:
        raise ValueError("native executable required")
    exe = executable.resolve(strict=True)
    executable_hash = _identify(exe, sha256)
    out.mkdir(parents=True, exist_ok=False)
    target = out / "attempt.feb"
    target.write_bytes(planned)
    probe = _probe(exe, out, sha256, version)
    log, plot = out / "attempt.log", out / "attempt.xplt"
    if any(path.exists() or path.is_symlink() for path in (log, plot, out / "accepted_attempt.json")):
        raise ValueError("unexpected files before solve")
    if _read(target, 2_000_000) != planned or _identify(exe, sha256) != executable_hash:
        raise ValueError("pinned solver input changed before solve")
    code = _invoke(exe, ["-noconfig", "-i", target.name, "-o", log.name, "-p", plot.name],
                   out, "solve.txt", 180)
    if code != 0:
        raise ValueError(f"FEBio solve exited {code}; no accepted receipt")
    if _read(target, 2_000_000) != planned or _identify(exe, sha256) != executable_hash:
        raise ValueError("pinned solver input changed during solve")
    raw = _read(log, _LOG_LIMIT)
    text = raw.decode("utf-8", errors="replace")
    banners = re.findall(r"(?m)^[ \t]*version[ \t]+([^\s]+)[ \t]*\r?$", text)
    if banners != [version]:
        raise ValueError("solver log version does not match executable probe")
    result = review_axial_log(job, text)
    plot_identity = _plot_identity(plot)
    accepted = {
        "schema": "biosoft.laminate_native_attempt/1", "attempt_id": str(uuid.uuid4()),
        "status": "AXIAL_ATTEMPT_MATCH_RESEARCH_ONLY",
        "project_sha256": job["project_sha256"], "profile": manifest["profile"],
        "axial_receipt_sha256": digest(canonical(manifest) + b"\n"),
        "fixed_deck_sha256": manifest["fixed_deck_sha256"],
        "executed_deck_sha256": digest(planned),
        "executable_sha256": executable_hash, "probe": probe, "solve_exit_code": code,
        "log": {"sha256": digest(raw), "size_bytes": len(raw)}, "plot": plot_identity,
        "review": result,
    }
    destination = out / "accepted_attempt.json"
    if destination.exists() or destination.is_symlink():
        raise ValueError("unexpected accepted receipt after solve")
    pending = out / ".accepted_attempt.pending"
    with pending.open("xb") as publication:
        publication.write(canonical(accepted) + b"\n")
    pending.replace(destination)
    return accepted
