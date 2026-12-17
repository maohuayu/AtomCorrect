"""Command-line interface."""
import argparse
from .pipeline import run


def main():
    parser=argparse.ArgumentParser(prog="atomcorrect",description="Atmospheric model bias correction")
    parser.add_argument("--version",action="version",version="AtomCorrect 0.1.0")
    sub=parser.add_subparsers(dest="command",required=True)
    cmd=sub.add_parser("run",help="Run an experiment from YAML")
    cmd.add_argument("config")
    args=parser.parse_args()
    if args.command=="run":
        print(f"Results: {run(args.config)}")

if __name__=="__main__":
    main()
