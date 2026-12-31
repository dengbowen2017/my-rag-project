import argparse
import sys
from pathlib import Path

from .generation import INSUFFICIENT, ModelError, format_answer
from .service import Corpus, generate


ENV_FILE = Path(".env")
PAPERS_DIR = Path("data/papers")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ask Gemini directly or use local research papers.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--search", action="store_true", help="Search local PDFs")
    modes.add_argument("--rag", action="store_true", help="Answer using cited PDF passages")
    parser.add_argument("--retriever", choices=("keyword", "vector"),
                        help="Search or RAG method (default: keyword, vector downloads BGE once)")
    parser.add_argument("question", help="Question or search terms")
    args = parser.parse_args(argv)
    if args.retriever and not (args.search or args.rag):
        parser.error("--retriever requires --search or --rag")
    method = args.retriever or "keyword"
    question = args.question.strip()
    if not question:
        parser.error("the question must contain text")

    try:
        if args.search:
            hits = Corpus(PAPERS_DIR).retrieve(question, method)
            if not hits:
                print(INSUFFICIENT)
            for i, (score, passage) in enumerate(hits, start=1):
                print(f"[{i}] {passage.location} ({method} score {score})\n{passage.text}\n")
        elif args.rag:
            result = Corpus(PAPERS_DIR).ask(question, method, ENV_FILE)
            print(format_answer(result.text or INSUFFICIENT, result.citations))
        else:
            print(generate(question, ENV_FILE))
    except (ModelError, TimeoutError) as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return 0
