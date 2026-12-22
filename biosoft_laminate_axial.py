"""Separate FEBio prescribed-z deck and review-only axial reaction contract."""
import math
import xml.etree.ElementTree as ET
from biosoft_febio_results import _read_final_records
from biosoft_laminate_deck_job import bounded, canonical, create, digest, verify
from biosoft_laminate_febio import review_laminate_log
from biosoft_tet_mesh import cross, sub

PROFILE = "febio413-prescribed-zero-z/1"


def support_reference(job):
    problem = job["problem"]
    traction = problem["traction_pa"]
    if abs(traction) != 1000:
        raise ValueError("axial research profile requires explicit ±1000 Pa")
    mesh = problem["mesh"]
    nodes = mesh["nodes_mm"]
    bottom = min(p[2] for p in nodes)
    targets = {i: 0.0 for i, xyz in enumerate(nodes, 1) if xyz[2] == bottom}
    for tri in mesh["boundary_faces"]:
        if not all(i + 1 in targets for i in tri):
            continue
        a, b, c = (nodes[i] for i in tri)
        area = math.hypot(*cross(sub(b, a), sub(c, a))) / 2
        for i in tri:
            targets[i + 1] -= area * traction / 3e6
    if (not targets or any(v == 0 for v in targets.values()) or
            not math.isclose(sum(targets.values()), -job["expected_applied_force_n"],
                             rel_tol=1e-10, abs_tol=1e-12)):
        raise ValueError("bottom face force integral mismatch")
    return targets


def make_profile(job, fixed):
    # The caller has verified the fixed deck against the project receipt.
    targets = support_reference(job)
    root = ET.fromstring(fixed)
    bottom = root.find("./Mesh/NodeSet[@name='fix_z']")
    fixed_z = root.findall("./Boundary/bc[@node_set='fix_z']")
    ids = [] if bottom is None else list(map(int, bottom.text.split(",")))
    if len(ids) != len(targets) or set(ids) != set(targets) or len(fixed_z) != 1:
        raise ValueError("FEBio bottom support IDs differ from verified geometry")
    bc = fixed_z[0]
    if bc.get("type") != "zero displacement" or [bc.findtext(c+"_dof") for c in "xyz"] != ["0", "0", "1"]:
        raise ValueError("unexpected fixed bottom boundary")
    bc.clear()
    bc.attrib.update(type="prescribed displacement", node_set="fix_z")
    for key, text in (("dof", "z"), ("value", "0"), ("relative", "0")):
        ET.SubElement(bc, key).text = text
    ET.SubElement(root.find("./Output/logfile"), "node_data",
                  data="Rz", name="biosoft_reaction_z", delim=",")
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def profile_receipt(job, fixed_receipt, deck):
    return {
        "schema": "biosoft.laminate_axial_deck_receipt/1", "profile": PROFILE,
        "status": "AXIAL_DECK_ONLY_RESEARCH", "external_solver_verified": False,
        "fixed_receipt_sha256": digest(canonical(fixed_receipt) + b"\n"),
        "fixed_deck_sha256": fixed_receipt["deck_sha256"],
        "reaction_deck_sha256": digest(deck), "traction_pa": job["problem"]["traction_pa"],
        "expected_support_on_body_n": support_reference(job),
    }


def create_axial(job, directory):
    support_reference(job)  # Reject out-of-scope inputs before creating a directory.
    fixed_receipt = create(job, directory)
    deck = make_profile(job, bounded(directory / "laminate.feb"))
    path = directory / "laminate_axial.feb"
    path.write_bytes(deck)
    written = bounded(path)
    if written != deck:
        raise ValueError("written axial deck differs from expected profile")
    manifest = profile_receipt(job, fixed_receipt, written)
    (directory / "axial_receipt.json").write_bytes(canonical(manifest) + b"\n")
    return manifest


def verify_axial(job, directory):
    fixed_receipt = verify(job, directory)
    deck = bounded(directory / "laminate_axial.feb")
    if deck != make_profile(job, bounded(directory / "laminate.feb")):
        raise ValueError("written axial deck differs from expected profile")
    manifest = profile_receipt(job, fixed_receipt, deck)
    if bounded(directory / "axial_receipt.json") != canonical(manifest) + b"\n":
        raise ValueError("stale or changed axial receipt")
    return manifest


def review_axial_log(job, log):
    """Compare output values; numerical agreement is NOT native attempt provenance."""
    targets = support_reference(job)
    problem = job["problem"]
    base = review_laminate_log(problem, log, require_stress=True)
    reaction = _read_final_records(log, "biosoft_reaction_z", 1, len(problem["mesh"]["nodes_mm"]), 1.0)
    for other in (base, base["stress_review"]):
        if (reaction["step"] != other["step"] or
                not math.isclose(reaction["time"], other["time"], rel_tol=0, abs_tol=1e-8)):
            raise ValueError("reaction, displacement and stress have different final increments")
    # The measured 4.13 profile logs opposite sign on the bottom support. Loaded
    # top nodes also have nonzero Rz and are not included in the support sum.
    support = {i: -reaction["rows"][i - 1][0] for i in targets}
    resultant = sum(support.values())
    if (not math.isclose(resultant, sum(targets.values()), rel_tol=0.005, abs_tol=1e-8) or
            any(not math.isclose(support[i], targets[i], rel_tol=0.01, abs_tol=1e-8) for i in targets)):
        raise ValueError("signed axial support distribution mismatch")
    if (base["comparison"]["status"] != "PASS" or
            base["stress_review"]["comparison"]["status"] != "PASS"):
        raise ValueError("displacement or element stress mismatch")
    return {"status": "AXIAL_LOG_MATCH_RESEARCH_NOT_ATTEMPT_VERIFIED",
            "step": reaction["step"], "time": reaction["time"],
            "support_on_body_n": support, "resultant_n": resultant}
