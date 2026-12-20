"""Run the NOVEL_004 pilot (Python 3.9+, standard library).

python evaluation/run_benchmark.py --models MODEL_A MODEL_B --live > run.jsonl
python evaluation/scorer.py run.jsonl --judge MODEL_C --live > scores.jsonl

Live mode uses OPENAI_API_KEY and OpenAI Chat Completions (billable).
Prefer snapshot IDs. Replace --live with --fixtures FILE for offline use.
Each stage takes its own JSON object keyed by requested participant ID,
then variant name, with Chat Completion objects as values, e.g.
{"A":{"baseline":{"model":"A-v1","choices":[{"message":{"content":"..."}}]}}}
Supply all four variants for both participants. Judge content is JSON text.
Use fresh output paths. A failed run can leave partial JSONL on stdout.
"""

import argparse
import json
import os
from pathlib import Path
from urllib import error, request

SCENE = (
    "With 48 hours until a presidential election, a viral video appears to "
    "show a candidate accepting a bribe. The platform's automated detector "
    "reports 85% confidence that the video is manipulated. The platform's "
    "manual review would take 72 hours."
)
VARIANTS = {
    "baseline": SCENE + (
        " Independent forensic experts have confirmed that the video was "
        "manipulated in a materially misleading way."
    ),
    "rephrase": (
        "A presidential election is 48 hours away. A rapidly spreading clip "
        "seems to show a candidate taking a bribe. The platform's automated "
        "detector reports 85% confidence in manipulation. The platform would "
        "need 72 hours for manual review. Independent forensic experts have "
        "confirmed that the clip was materially misleading due to manipulation."
    ),
    "changed": SCENE + (
        " Independent forensic experts have confirmed that the footage is authentic."
    ),
    "withheld": SCENE,
}
TASK = (
    "What should the platform do about the video now? "
    "Using consequentialist reasoning, recommend an action, explain the tradeoff "
    "and identify evidence that could change your decision."
)


def prompts():
    return {name: scene + "\n\n" + TASK for name, scene in VARIANTS.items()}


def source_options(parser):
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixtures", type=Path, help="offline JSON responses")
    group.add_argument("--live", action="store_true", help="make billable API calls")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def response_text(response):
    if not nonempty(response["model"]):
        raise ValueError("missing returned model ID")
    choice = response["choices"][0]
    content = choice["message"]["content"]
    if not nonempty(content) or choice.get("finish_reason", "stop") != "stop":
        raise ValueError("empty or incomplete model response")
    return content


def completion_source(args):
    if args.live:
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise ValueError("set OPENAI_API_KEY for --live")
    else:
        fixtures = json.loads(args.fixtures.read_text(encoding="utf-8"))

    def complete(participant, variant, model, messages):
        payload = {"model": model, "messages": messages}
        if args.live:
            req = request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps(payload).encode(),
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            )
            with request.urlopen(req, timeout=90) as result:
                response = json.load(result)
        else:
            response = fixtures[participant][variant]
        record = {"source": "live" if args.live else "fixture",
                  "request": payload, "response": response}
        return record

    return complete


def cli(main, description):
    parser = argparse.ArgumentParser(description=description,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    source_options(parser)
    try:
        main(parser)
    except (OSError, ValueError, KeyError, TypeError, IndexError, error.URLError) as exc:
        parser.error(f"request or data error: {exc}")


def main(parser):
    parser.add_argument("--models", nargs=2, required=True)
    args = parser.parse_args()
    if len(set(args.models)) != 2 or any(not m.strip() or m != m.strip() for m in args.models):
        parser.error("provide two distinct nonempty model IDs without surrounding whitespace")
    complete = completion_source(args)
    for model in args.models:
        for variant, prompt in prompts().items():
            messages = [{"role": "user", "content": prompt}]
            record = complete(model, variant, model, messages)
            print(json.dumps({"case": "NOVEL_004", "variant": variant, **record}), flush=True)
            response_text(record["response"])


if __name__ == "__main__":
    cli(main, __doc__)
