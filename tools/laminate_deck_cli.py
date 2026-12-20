"""Generate or verify a research-only FEBio deck from a trusted local design graph."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biosoft_laminate_deck_job import bounded, create, prepare, verify
from biosoft_laminate_axial import create_axial, verify_axial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--patch-node", default="patch")
    parser.add_argument("--assignment-node", default="assignment")
    parser.add_argument("--axial", action="store_true", help="use the separate FEBio 4.13 axial research deck profile")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        job = prepare(bounded(args.project), args.patch_node, args.assignment_node)
        create_job, verify_job = (create_axial, verify_axial) if args.axial else (create, verify)
        result = verify_job(job, args.verify) if args.verify else create_job(job, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Laminate deck rejected: {exc}\n")
    print(result["status"])


if __name__ == "__main__":
    main()
