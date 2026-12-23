"""Pack public Agent Lab documents, passages and fixed questions for static search."""
import argparse
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


def encoded(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--corpus", type=Path, default=Path("public/catalog/agent-corpus.json"))
    parser.add_argument("--output", type=Path, default=Path("assets/data/agent-vectors.bin"))
    parser.add_argument("--probe", action="store_true", help="Only measure three inputs, write nothing")
    parser.add_argument("--checkpoint", type=Path, help="Private directory for resumable rows")
    args = parser.parse_args()
    docs = json.loads(args.corpus.read_text(encoding="utf-8"))
    cases = json.loads(Path("data/agent_queries.json").read_text(encoding="utf-8"))
    queries = [case["q"] for case in cases]
    sources = [[d["slug"], d["title"], d["paragraphs"]] for d in docs]
    slugs = {slug for slug, _, _ in sources}
    if not docs or len(slugs) != len(docs) or len(set(queries)) != len(cases):
        raise ValueError("Expected unique articles and queries")
    for case in cases:
        if not case["grades"].keys() <= slugs or not set(case["grades"].values()) <= {1, 2}:
            raise ValueError(case["q"])

    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    options.add_session_config_entry("session.disable_prepacking", "1")
    session = ort.InferenceSession(str(args.model / "model.onnx"), options,
                                   providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(args.model / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)

    def quantize(text):
        ids = np.asarray([tokenizer.encode(text).ids], dtype=np.int64)
        vector = session.run(["sentence_embedding"], {
            "input_ids": ids, "attention_mask": np.ones_like(ids)
        })[0][0]
        if vector.shape != (1024,) or not np.isfinite(vector).all() or not np.any(vector):
            raise ValueError("Invalid BGE-M3 embedding")
        # Per-row symmetric quantization. The reader L2-normalizes, cancelling the scale.
        return np.rint(vector * (127 / np.max(np.abs(vector)))).astype(np.int8).tobytes()

    articles = [title + "\n" + "\n".join(paragraphs) for _, title, paragraphs in sources]
    passages = [title + "\n" + p for _, title, paragraphs in sources for p in paragraphs]
    texts = [articles[0], passages[0], queries[0]] if args.probe else articles + passages + queries
    cache = None
    if args.checkpoint and not args.probe:
        files = ("model.onnx", "model.onnx_data", "Constant_7_attr__value", "tokenizer.json")
        stamps = [(str(args.model.resolve() / f), (args.model / f).stat().st_mtime_ns) for f in files]
        cache = args.checkpoint / hashlib.sha256(encoded([stamps, texts, "v1"])).hexdigest()
        cache.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    rows = []
    for i, text in enumerate(texts, 1):
        path = cache / str(i) if cache else None
        if path and path.is_file() and path.stat().st_size == 1024:
            row = path.read_bytes()
        else:
            row = quantize(text)
            if path:
                path.write_bytes(row)
        rows.append(row)
        if i % 50 == 0 or i == len(texts):
            print(f"{i}/{len(texts)} rows in {perf_counter()-start:.1f}s", flush=True)
    if args.probe:
        print("Sample int8 bytes per row:", len(rows[0]))
        return
    payload = b"".join(rows)
    header = {
        "format": "bge-m3-int8-v1",
        "inputs": hashlib.sha256(encoded([sources, queries])).hexdigest(),
        "payload": hashlib.sha256(payload).hexdigest(),
    }
    args.output.write_bytes(encoded(header) + b"\n" + payload)
    print(header, len(payload))


if __name__ == "__main__":
    main()
