"""Generate or verify a research-only FEBio deck from a trusted local design graph."""
import argparse
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biosoft_laminate_deck_job import bounded, create, prepare, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--patch-node", default="patch")
    parser.add_argument("--assignment-node", default="assignment")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        job = prepare(bounded(args.project), args.patch_node, args.assignment_node)
        result = verify(job, args.verify) if args.verify else create(job, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"Laminate deck rejected: {exc}\n")
    print(result["status"])


if __name__ == "__main__":
    main()
