"""Run retrieval hit-rate evaluation against the prebuilt library."""

import json
from pathlib import Path

from backend.retrieve import retrieve


def main() -> None:
    questions_path = Path(__file__).with_name("questions.json")
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    if not questions:
        print("No evaluation questions found in eval/questions.json")
        return

    misses = []
    top1_hits = 0
    top4_hits = 0
    for item in questions:
        result = retrieve(item["question"], "prebuilt", None, 4)
        sources = result["sources"]
        top1_hit = bool(
            sources
            and sources[0]["filename"] == item["filename"]
            and sources[0]["page"] == item["page"]
        )
        top4_hit = any(
            source["filename"] == item["filename"] and source["page"] == item["page"]
            for source in sources
        )
        top1_hits += top1_hit
        top4_hits += top4_hit
        if not top4_hit:
            misses.append(item["question"])

    print(f"Top-1 hit rate: {top1_hits / len(questions):.1%}")
    print(f"Top-4 hit rate: {top4_hits / len(questions):.1%}")
    print(f"Questions: {len(questions)}")
    print("Misses:")
    for question in misses:
        print(f"- {question}")


if __name__ == "__main__":
    main()

