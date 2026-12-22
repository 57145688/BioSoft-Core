"""Graph-to-FEBio deck receipt for synthetic laminate research; no solver execution."""
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from biosoft_design_graph import evaluate
from biosoft_graph_document import validate_graph
from biosoft_laminate_febio import build_laminate_deck, laminate_problem
from biosoft_operations import OPERATIONS

LIMIT = 2_000_000


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def bounded(path):
    with path.open("rb") as stream:
        contents = stream.read(LIMIT + 1)
    if len(contents) > LIMIT:
        raise ValueError("file exceeds inspection limit")
    return contents


def prepare(source, patch_id, assignment_id):
    """Build from a single explicitly selected, consistent graph chain."""
    if len(source) > LIMIT:
        raise ValueError("project exceeds inspection limit")
    doc = validate_graph(json.loads(source))
    by = {node["id"]: node for node in doc["nodes"]}
    patch, assignment = by.get(patch_id), by.get(assignment_id)
    if (not patch or patch["op"] != "laminate_constrained_patch" or
            not assignment or assignment["op"] != "laminate_grade_assignment"):
        raise ValueError("select a laminate patch and grade assignment")
    mesh_id = patch["inputs"]["mesh"]
    if mesh_id != assignment["inputs"]["mesh"]:
        raise ValueError("patch and grade assignment must share the same mesh node")
    recipe_id = assignment["inputs"]["recipe"]
    part_id = by[mesh_id]["inputs"]["partition"]
    if by[recipe_id]["inputs"]["partition"] != part_id:
        raise ValueError("mesh and recipe must share the same partition node")
    params = patch.get("parameters", {})
    if "traction_pa" not in params:
        raise ValueError("explicit research traction_pa required")
    # Evaluate only the selected chain. Legacy graphs and unrelated nodes are not run or edited.
    selected = {patch_id, assignment_id, mesh_id, recipe_id, part_id}
    values, fingerprints = evaluate(
        [node for node in doc["nodes"] if node["id"] in selected], OPERATIONS)
    problem = laminate_problem(values[mesh_id], **params)
    part = values[part_id]["parameters"]
    force = params["traction_pa"] * part["length_mm"] * part["width_mm"] / 1e6
    return {
        "problem": problem, "fingerprints": fingerprints,
        "project_sha256": digest(source), "recipe": values[recipe_id],
        "assignment": values[assignment_id], "expected_applied_force_n": force,
    }


def check_deck_identity(problem, deck):
    """Read exact written node/connectivity/region data independently of exporter tags."""
    try:
        root = ET.fromstring(deck)
    except ET.ParseError as exc:
        raise ValueError("invalid FEBio XML") from exc
    mesh = problem["mesh"]
    regions = mesh["partition"]["regions"]
    blocks = root.findall("./Mesh/Elements")
    names = [block.attrib.get("name") for block in blocks]
    expected_names = {r["id"] for r in regions}
    if set(names) != expected_names or len(names) != len(expected_names):
        raise ValueError("duplicate, missing or unknown FEBio element set")
    deck_nodes = {}
    for node in root.findall("./Mesh/Nodes/node"):
        i = int(node.attrib["id"])
        if i in deck_nodes:
            raise ValueError("duplicate FEBio node")
        deck_nodes[i] = tuple(map(float, node.text.split(",")))
    if deck_nodes != {i: tuple(xyz) for i, xyz in enumerate(mesh["nodes_mm"], 1)}:
        raise ValueError("FEBio node identity mismatch")
    actual = {}
    for block in blocks:
        if block.get("type") != "tet4":
            raise ValueError("expected Tet4 elements")
        for elem in block.findall("elem"):
            i = int(elem.attrib["id"])
            if i in actual:
                raise ValueError("duplicate FEBio element")
            actual[i] = (block.get("name"), tuple(map(int, elem.text.split(","))))
    expected = {}
    for i, tet in enumerate(mesh["elements"], 1):
        z = [mesh["nodes_mm"][j][2] for j in tet]
        layers = [r["id"] for r in regions
                  if r["lower_mm"][2] <= min(z) and max(z) <= r["upper_mm"][2]]
        if len(layers) != 1 or not min(z) < max(z):
            raise ValueError("Tet4 must occupy one geometric layer")
        expected[i] = (layers[0], tuple(j + 1 for j in tet))
    if actual != expected:
        raise ValueError("FEBio element layer or connectivity mismatch")
    domains = [(e.get("name"), e.get("mat")) for e in root.findall("./MeshDomains/SolidDomain")]
    if len(domains) != len(regions) or dict(domains) != {r["id"]: r["role"] for r in regions}:
        raise ValueError("FEBio layer material mismatch")


def receipt(job, deck):
    problem = job["problem"]
    check_deck_identity(problem, deck)
    # A separately derived identity test above gives precise diagnostics; byte pairing
    # below also binds constraint, loads and the precise supported synthetic cards.
    if not math.isclose(sum(force[2] for force in problem["nodal_forces_n"]),
                        job["expected_applied_force_n"], rel_tol=1e-10, abs_tol=1e-12):
        raise ValueError("FEBio applied force does not match the reference integral")
    if deck != build_laminate_deck(problem).encode():
        raise ValueError("FEBio deck differs from expected research inputs")
    return {
        "schema": "biosoft.laminate_deck_receipt/1", "status": "DECK_ONLY_RESEARCH",
        "external_solver_verified": False,
        "project_sha256": job["project_sha256"],
        "node_fingerprints": job["fingerprints"],
        "mesh_sha256": digest(canonical(problem["mesh"])),
        "recipe_sha256": digest(canonical(job["recipe"])),
        "assignment_sha256": digest(canonical(job["assignment"])),
        "problem_sha256": digest(canonical(problem)),
        "deck_sha256": digest(deck),
        "traction_pa": problem["traction_pa"],
        "expected_applied_force_n": job["expected_applied_force_n"],
        "catalog_region_grades": job["assignment"]["region_grades"],
        "synthetic_young_pa_by_region": problem["young_pa_by_region"],
    }


def create(job, directory):
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "laminate.feb"
    path.write_bytes(build_laminate_deck(job["problem"]).encode())
    manifest = receipt(job, bounded(path))
    (directory / "receipt.json").write_bytes(canonical(manifest) + b"\n")
    return manifest


def verify(job, directory):
    manifest = receipt(job, bounded(directory / "laminate.feb"))
    if bounded(directory / "receipt.json") != canonical(manifest) + b"\n":
        raise ValueError("stale or changed project receipt")
    return manifest
