"""SpecTrace command line.

  python -m spectrace check SPEC.pdf SUBMITTAL.pdf [--json F] [--csv F] [--html F]
  python -m spectrace serve [--host H] [--port P]
  python -m spectrace eval  [--fixtures DIR] [--write FILE]
  python -m spectrace fixtures [DIR]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COLORS = {"meets": "\033[32m", "deviates": "\033[31m", "missing": "\033[33m", "needs_review": "\033[35m"}


def _check(a):
    from .report import check, to_csv, to_html
    res = check(a.spec, a.submittal, a.runs)
    tty = sys.stdout.isatty()
    for f in res["findings"]:
        v = f["verdict"]
        tag = f"{COLORS[v]}{v:<12}\033[0m" if tty else f"{v:<12}"
        print(f"{f['id']}  {tag}  {f['parameter']:<34} {f['reason']}")
    c = res["counts"]
    print(f"\n{c['deviates']} deviates · {c['missing']} missing · {c['needs_review']} needs review · "
          f"{c['meets']} meets   [{res['elapsed_ms']} ms, model: none, cost $0.00, run {res['run_id']}]")
    if a.json:
        open(a.json, "w").write(json.dumps(res, indent=1, ensure_ascii=False))
    if a.csv:
        open(a.csv, "w").write(to_csv(res))
    if a.html:
        open(a.html, "w").write(to_html(res, a.spec, a.submittal))
    if a.strict and (c["deviates"] or c["missing"] or c["needs_review"]):
        return 1
    return 0


def _serve(a):
    from .server import serve, Config
    if not os.path.isfile(os.path.join(Config.fixtures, "submittal_A.pdf")):
        _fixtures(argparse.Namespace(dir=Config.fixtures))
    serve(a.host, a.port)
    return 0


def _eval(a):
    from .evaluate import run, to_markdown
    res = run(a.fixtures)
    md = to_markdown(res)
    print(md)
    if a.write:
        open(a.write, "w").write(md + "\n")
    if a.json:
        open(a.json, "w").write(json.dumps(res, indent=1, ensure_ascii=False))
    held = res.get("all_heldout", {}).get("spectrace", {})
    return 1 if held.get("false_pass", 0) else 0


def _fixtures(a):
    import runpy
    sys.argv = ["make_fixtures.py", a.dir]
    runpy.run_path(os.path.join(ROOT, "scripts", "make_fixtures.py"), run_name="__main__")
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="spectrace", description="Check a submittal against a spec, row by row.")
    p.add_argument("--version", action="version", version=f"spectrace {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check SUBMITTAL against SPEC")
    c.add_argument("spec"); c.add_argument("submittal")
    c.add_argument("--json"); c.add_argument("--csv"); c.add_argument("--html")
    c.add_argument("--runs", default=None, help="persist inputs and report under this directory")
    c.add_argument("--strict", action="store_true", help="exit 1 unless every row meets")
    c.set_defaults(fn=_check)

    s = sub.add_parser("serve", help="start the local web UI")
    s.add_argument("--host", default=os.environ.get("SPECTRACE_HOST", "127.0.0.1"))
    s.add_argument("--port", type=int, default=int(os.environ.get("SPECTRACE_PORT", "8000")))
    s.set_defaults(fn=_serve)

    e = sub.add_parser("eval", help="score against fixtures/labels.json")
    e.add_argument("--fixtures", default=os.path.join(ROOT, "fixtures"))
    e.add_argument("--write"); e.add_argument("--json")
    e.set_defaults(fn=_eval)

    f = sub.add_parser("fixtures", help="regenerate the synthetic document pack")
    f.add_argument("dir", nargs="?", default=os.path.join(ROOT, "fixtures"))
    f.set_defaults(fn=_fixtures)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
