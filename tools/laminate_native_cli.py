"""Run a prepared FEBio 4.13 research axial deck in a fresh attempt directory."""
import argparse
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from biosoft_laminate_deck_job import bounded, prepare
from biosoft_laminate_native import execute


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--input", type=Path, required=True, help="verified axial deck directory")
    parser.add_argument("--output", type=Path, required=True, help="new attempt directory")
    parser.add_argument("--febio", type=Path, required=True)
    parser.add_argument("--sha256", required=True, help="independently verified executable SHA-256")
    parser.add_argument("--version", required=True, help="exact verified FEBio 4.13 build string")
    parser.add_argument("--patch-node", default="patch")
    parser.add_argument("--assignment-node", default="assignment")
    args = parser.parse_args()
    try:
        job = prepare(bounded(args.project), args.patch_node, args.assignment_node)
        result = execute(job, args.input, args.output, args.febio, args.sha256, args.version)
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"FEBio attempt rejected: {exc}\n")
    print(result["status"])


if __name__ == "__main__":
    main()
