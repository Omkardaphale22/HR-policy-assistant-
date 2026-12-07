"""Try it:  python -m assistant "How many earned leaves do I get?"   (no argument = interactive)"""
import sys

from .qa import answer


def show(q: str) -> None:
    r = answer(q)
    print(f"\nA: {r['answer']}\n   [section: {r['section']}]\n")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
    else:
        print("Ask the HR assistant (empty line to quit)")
        while (q := input("Q: ").strip()):
            show(q)
