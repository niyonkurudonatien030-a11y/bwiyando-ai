"""The command line: python -m pie.apec "write a C program that prints the factorial of 5"

Useful flags
  --language c|python|cpp|javascript|sql|html   force the language
  --ask            stop and ask about anything the request left out, instead of assuming it
  --no-run         only read and check the shape; do not compile or execute anything
  --attempts N     how many repairs the loop may try (1..8)
  --model          allow an optional model provider for the first draft (still tested afterwards)
  --json           the whole answer as JSON, for scripts
  --stats          what APEC has verified and learned so far
"""
import argparse
import json
import os
import sys

from pie.apec import VERSION, Apec

MARK = {"passed": "ok  ", "failed": "FAIL", "not run": "--  ", "did not compile": "NOCP"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pie.apec", description="Bwiyando APEC: plan, write, test, repair.")
    ap.add_argument("request", nargs="*", help="what you want programmed")
    ap.add_argument("--language")
    ap.add_argument("--file", help="a program to review and repair instead of writing a new one")
    ap.add_argument("--ask", action="store_true")
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--attempts", type=int, default=4)
    ap.add_argument("--model", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--stats", action="store_true")
    args = ap.parse_args(argv)

    core = Apec(allow_local=os.environ.get("APEC_LOCAL_EXEC") == "1", use_model=args.model,
                max_attempts=args.attempts)
    if args.stats:
        print(json.dumps({"version": VERSION, "backend": core.gate.backend.name if core.gate.backend else None,
                          "knowledge": core.stats()}, indent=2))
        return 0
    code = open(args.file, encoding="utf-8").read() if args.file else ""
    prompt = " ".join(args.request)
    if not prompt and not code:
        ap.error("say what you want, or give --file program_to_review.c")
    answer = core.solve(prompt, code, args.language, "ask" if args.ask else "assume", run=not args.no_run)
    if args.json:
        print(json.dumps(answer, indent=2, ensure_ascii=False))
        return 0 if answer.get("solved") else 1
    if answer.get("status") == "needs-input":
        print(f"BWIYANDO APEC {VERSION} — {prompt}")
        for i, event in enumerate(answer["trace"], 1):
            print(f"{i}. [{event['stage']}] {event['message']}")
        print("\nThe request is not finished yet, so no code was written:")
        print("\n".join(f"  - {q}" for q in answer["questions"]))
        print("\nAnswer these and ask again, or run without --ask to let PIE assume and state it.")
        return 2

    out = [f"BWIYANDO APEC {VERSION} — {prompt or args.file}"]
    if core.gate.notes:
        out.append("checks: " + "; ".join(core.gate.notes))
    for i, event in enumerate(answer["trace"], 1):
        out.append(f"{i}. [{event['stage']}] {event['message']}")
    out.append("")
    out.append(f"VERDICT: {answer['status'].upper()}   score {answer['score']}")
    out.append("  " + answer["short"])
    out.append("  " + answer["claim"])
    if answer.get("questions"):
        out.append("\nIt has to ask you first:")
        out += [f"  - {q}" for q in answer["questions"]]
    if answer.get("assumptions") and answer["status"] != "needs-input":
        out.append("\nAssumed (say so if you meant otherwise): "
                   + "; ".join(f"{a['field']}={a['value']}" for a in answer["assumptions"]))
    if answer.get("plan"):
        plan = answer["plan"]
        out.append(f"\nPlan: {plan.get('algorithm')}  [{plan.get('complexity')}]")
        out.append("Steps: " + " -> ".join(answer.get("steps") or []))
    if answer.get("tests"):
        out.append("\nTests run for real:")
        out += [f"  {MARK.get(t['verdict'], '??  ')} {t['name']}: {t['reason'][:110]}" for t in answer["tests"]]
    if answer.get("findings"):
        out.append("\nPoints from the checkers:")
        out += [f"  - [{f.get('level')}]{' line ' + str(f['line']) if f.get('line') else ''}: {f['message'][:140]}"
                for f in answer["findings"]]
    if answer.get("diagnosis"):
        out.append("\nWhat the tools said, in order:")
        out += [f"  - {d}" for d in answer["diagnosis"]]
    if answer.get("attempts") and len(answer["attempts"]) > 1:
        out.append("\nAttempts: " + ", ".join(f"{a['source']}→{a['status']}({a['tests']}/{a['of']})" for a in answer["attempts"]))
    if answer.get("code"):
        out.append(f"\nCode ({answer['language']}, {len(answer['code'])} characters):")
        out.append("```" + answer["language"] + "\n" + answer["code"].rstrip() + "\n```")
    if not answer.get("solved") and answer.get("trace"):
        out.append("\nWhy it stops here: the checks above are what actually happened. APEC does not "
                   "present untested code as a solution.")
    print("\n".join(out))
    return 0 if answer.get("solved") else 1


if __name__ == "__main__":
    sys.exit(main())
