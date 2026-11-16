"""Print the benchmark table from results/*/summary.json as Markdown."""
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    runs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(HERE, "results", "*", "summary.json")))]
    print("| Model | Stop gate | Escape repair | Solved (hidden tests) | Passed visible only | Gate rejections | Mean turns | Tokens | Time |")
    print("|---|---|---|---|---|---|---|---|---|")
    for r in runs:
        s = r["summary"]
        print(f"| {s['model'].split('/')[-1]} | {'on' if s.get('verify_on_stop') else 'off'} | {'on' if s.get('repair_escapes', True) else 'off'} | {s['solved']} / {s['tasks']} | "
              f"{s['visible_only']} | {s.get('rejected_stops', 0)} | {s['mean_turns']} | {s['total_tokens']:,} | {s['total_seconds']:.0f} s |")
    print()
    tasks = [x["task"] for x in runs[0]["rows"]]
    print("| Task | " + " | ".join(f"{r['summary']['model'].split('/')[-1]}{' +gate' if r['summary'].get('verify_on_stop') else ''}{' -repair' if not r['summary'].get('repair_escapes', True) else ''}" for r in runs) + " |")
    print("|---|" + "---|" * len(runs))
    for t in tasks:
        cells = []
        for r in runs:
            x = next(x for x in r["rows"] if x["task"] == t)
            cells.append("solved" if x["solved"] else "visible only" if x["visible_only"] else "failed")
        print(f"| {t} | " + " | ".join(cells) + " |")
