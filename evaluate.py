"""Score local synthetic claims. Only this offline command reads labels."""
import json
from math import ceil
from pathlib import Path
from statistics import mean
from time import perf_counter

from app.pipeline import FIELDS, evaluator_result, process_documents
from app.rules import policy_terms
from app.soap_client import core


def main():
    data = Path("data")
    index = {row["claim_id"]: row for row in json.loads((data / "claims_index.json").read_text())}
    labels = json.loads((data / "gold_set_20.json").read_text())
    hits = {key: 0 for key in FIELDS}
    denominators = hits.copy()
    seen = set()
    timings, errors = [], []
    correct = 0
    for label in labels:
        key = label["claim_id"]
        entry = index[key]
        paths = [(data / "claims" / key / name, name) for name in entry["files"]]

        def register(keys):
            duplicate = bool(seen.intersection(keys))
            seen.update(keys)
            return duplicate

        start = perf_counter()
        for field in FIELDS:
            denominators[field] += int(field in label)
        try:
            metadata = core.get_policy(entry["policy_number"])
            detail = process_documents(paths, policy_terms(metadata, entry.get("network", True)),
                                       explain=False, register_bills=register)
            actual = evaluator_result(detail)
        except Exception as exc:
            print(key, "failed", type(exc).__name__, flush=True)
            continue
        elapsed = perf_counter() - start
        timings.append(elapsed)
        mismatch = []
        for field in FIELDS:
            if field in label:
                if actual["fields"][field] == label[field]:
                    hits[field] += 1
                else:
                    mismatch.append(field)
        error = abs(actual["payable_amount"] - label["payable_amount"])
        errors.append(error)
        correct += actual["decision"] == label["decision"]
        print(key, actual["decision"], label["decision"], actual["payable_amount"],
              round(error, 2), mismatch, round(elapsed, 2), flush=True)
    print("Completed", len(errors), "decision matches", correct, "/", len(labels))
    print("Field matches", hits, "out of", denominators)
    if errors:
        print("MAE INR", round(mean(errors), 4), "max", round(max(errors), 4),
              "within INR 1", sum(error <= 1 for error in errors))
        print("Mean seconds", round(mean(timings), 2), "p95 seconds",
              round(sorted(timings)[ceil(len(timings) * .95) - 1], 2))
    print("Paid model calls: 0. Infrastructure and SOAP costs unmetered.")


if __name__ == "__main__":
    main()
