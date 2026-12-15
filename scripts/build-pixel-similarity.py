"""Precompute example-to-document similarities with a local BGE-M3 ONNX export.

Run after building the bilingual Pixel Lab preview. No weights or user inputs
are published. Run from the repository root, with numpy, tokenizers, and
onnxruntime installed. The model directory must include the tokenizer.
"""
import argparse
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


# Visible search terms are a manual segmentation of each question. The dense
# encoder always gets the unmodified question, never these terms.
EXAMPLES = [
    (
        ("如何判断田间问题该查哪份资料？", "田间 问题 资料"),
        ("How does CropWise choose evidence for a crop diagnosis?", "CropWise evidence crop diagnosis"),
    ),
    (
        ("两条扣库存消息乱序到达会怎样？", "库存 消息 乱序"),
        ("What happens when inventory updates arrive out of order?", "inventory updates order"),
    ),
    (
        ("编辑刷新页面后怎样恢复写作任务？", "编辑 刷新 写作 任务"),
        ("How can an editor resume a writing task after refreshing?", "editor resume writing task refreshing"),
    ),
    (
        ("养老设备的上报如何入库和缓存？", "养老 设备 上报 入库 缓存"),
        ("How does the care platform store device readings?", "care platform store device readings"),
    ),
    (
        ("SSE 客户端断开后如何释放资源？", "SSE 客户端 断开 资源"),
        ("How should an SSE endpoint clean up after a disconnect?", "SSE endpoint disconnect"),
    ),
    (
        ("如何降低大模型回答中的幻觉？", "大模型 回答 幻觉"),
        ("How can I reduce hallucinations in model answers?", "hallucinations model answers"),
    ),
    (
        ("向量检索与关键词检索怎样融合？", "向量 检索 关键词 融合"),
        ("How can we combine vector search and keyword retrieval?", "vector search keyword retrieval"),
    ),
    (
        ("如何限制智能体的工具调用？", "智能体 工具 调用"),
        ("How can I limit an agent’s tool calls?", "agent tool calls"),
    ),
    (
        ("Spring Boot 怎样处理一个请求？", "Spring Boot 请求"),
        ("How does Spring Boot handle an HTTP request?", "Spring Boot HTTP request"),
    ),
    (
        ("为什么 MySQL 查询没有用到索引？", "MySQL 查询 索引"),
        ("Why is MySQL ignoring an index?", "MySQL index"),
    ),
]


class Corpus(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.docs = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.active = dict(attrs).get("id") == "pw-corpus"

    def handle_endtag(self, tag):
        if tag == "script":
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.docs = json.loads(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--site", type=Path, default=Path("public/themes/ai-pixel-world"))
    parser.add_argument("--output", type=Path, default=Path("data/pixel_similarity.json"))
    args = parser.parse_args()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.enable_cpu_mem_arena = False
    session = ort.InferenceSession(str(args.model / "model.onnx"), options,
                                   providers=["CPUExecutionProvider"])
    tokenizer = Tokenizer.from_file(str(args.model / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=256)

    def encode(text):
        ids = np.asarray([tokenizer.encode(text).ids], dtype=np.int64)
        vector = session.run(["sentence_embedding"], {
            "input_ids": ids, "attention_mask": np.ones_like(ids)
        })[0][0]
        return vector / np.linalg.norm(vector)

    output = {}
    for index, (lang, folder) in enumerate([("zh", ""), ("en", "en")]):
        page = Corpus()
        page.feed((args.site / folder / "index.html").read_text(encoding="utf-8"))
        docs = {item["url"].rstrip("/").split("/")[-1]: item for item in page.docs}
        if not docs or len(docs) != len(page.docs):
            raise ValueError("Expected unique document slugs in the preview")
        texts = {slug: doc["title"] + " " + doc["summary"] for slug, doc in docs.items()}
        vectors = np.stack([encode(text) for text in texts.values()])
        examples = []
        output[lang] = {
            "hashes": {slug: hashlib.sha256(text.encode()).hexdigest() for slug, text in texts.items()},
            "examples": examples,
        }
        for example in EXAMPLES:
            question, keywords = example[index]
            scores = vectors @ encode(question)
            if not np.all(np.isfinite(scores)):
                raise ValueError("Invalid similarity values")
            examples.append({
                "question": question,
                "keywords": keywords,
                "scores": {key: round(float(score), 5) for key, score in zip(docs, scores)}
            })
            print(lang, question, list(docs)[int(np.argmax(scores))], flush=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
