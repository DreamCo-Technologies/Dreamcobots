"""python -m reverse_engineer ./my-app "what libraries does it need?" --i-am-allowed user_owned"""

import argparse
import json

from . import deep
from .native import answer, inspect
from .policy_gate import PolicyGate


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m reverse_engineer")
    parser.add_argument("file")
    parser.add_argument("question", nargs="?", default="what is it")
    parser.add_argument("--find", help="search the readable text inside the file")
    look = parser.add_mutually_exclusive_group()
    look.add_argument(
        "--functions", action="store_true", help="list every function and who calls it"
    )
    look.add_argument(
        "--function", metavar="NAME", help="show one function's instructions"
    )
    look.add_argument(
        "--decompile",
        metavar="NAME",
        help="show one function as C-like text (needs Ghidra)",
    )
    look.add_argument(
        "--compare", metavar="FILE", help="show what changed in a newer version"
    )
    parser.add_argument(
        "--i-am-allowed",
        choices=sorted(PolicyGate.ALLOWED),
        help="why you may study this file",
    )
    parser.add_argument("--license", help="SPDX license, needed for open_source")
    opts = parser.parse_args(argv)
    permission = {
        "authorized": opts.i_am_allowed is not None,
        "target_kind": opts.i_am_allowed,
        "license_id": opts.license,
    }
    try:
        if opts.functions or opts.function or opts.decompile or opts.compare:
            if opts.functions:
                found = deep.functions(opts.file, permission)
            elif opts.function:
                found = deep.listing(opts.file, opts.function, permission)
            elif opts.decompile:
                found = deep.decompile(opts.file, opts.decompile, permission)
            else:
                found = deep.compare(opts.file, opts.compare, permission)
            print(json.dumps({"status": "ok", "report": found}, indent=2))
            return 0
        report = inspect(opts.file, permission, opts.find)
    except (PermissionError, ValueError, OSError, RuntimeError) as error:
        print(json.dumps({"status": "error", "summary": str(error)}))
        return 1
    said = answer(report, opts.question)
    print(
        json.dumps(
            {
                "status": "ok",
                "plain_answer": said
                or "This reader cannot answer that. Its full report is below.",
                "report": report,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
