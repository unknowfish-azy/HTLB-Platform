# -*- coding: utf-8 -*-
"""
BGE-small-zh-v1.5 本地向量嵌入（onnxruntime 直连）
==================================================

为什么不用 fastembed / sentence-transformers
--------------------------------------------
* 官方 `BAAI/bge-small-zh-v1.5` 仓库**只有 PyTorch 权重，无 model.onnx**，
  fastembed 无法加载；
* sentence-transformers 需 torch（~2GB），本机未装且安装重；
* 故用社区 ONNX 转换 `onnx-community/bge-small-zh-v1.5-ONNX`
  + `onnxruntime` + `tokenizers`，零重依赖。

模型文件（手动下载到 .tmp/bge-model/，因 HF Xet/SSL 不稳）：
    model.onnx, model.onnx_data, config.json, tokenizer.json,
    tokenizer_config.json, special_tokens_map.json, 1_Pooling/config.json

池化：按 1_Pooling/config.json = **CLS token**（pooling_mode_cls_token=true）。
ONNX 图已内含池化，直接取 `sentence_embedding` 输出。

池化方式的实证结论（2026-10-21，8 组人工标注 query→目标 chunk 对的 MRR）：
    CLS   MRR=0.9062   （「喜用神」rank=4，其余 rank=1）
    mean  MRR=0.7953   （「休门」rank=3，「喜用神」rank=34）
即尽管 BGE 系列常见说法是均值池化，本模型权重 + 社区 ONNX 图的 CLS 输出
在本库检索上更优，故采用 CLS。改动池化方式须重跑 tools/embed_build.py。

用法：
    from embedding_model import BgeEmbedder
    m = BgeEmbedder()
    v = m.embed(["乾卦 自强不息"])
"""
import os

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

# 项目根：tools\ 的上一级。用动态解析而不是写死 E:\...，
# 否则换机器 / 上 Linux 部署时模型目录会找不到。
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MODEL_DIR = os.path.join(ROOT, ".tmp", "bge-model")


class BgeEmbedder:
    """BGE-small-zh-v1.5 本地嵌入器（CLS 池化，输出已 L2 归一化）。"""

    def __init__(self, model_dir=None):
        self.dir = model_dir or DEFAULT_MODEL_DIR
        self.tokenizer = Tokenizer.from_file(os.path.join(self.dir, "tokenizer.json"))
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        self.session = ort.InferenceSession(
            os.path.join(self.dir, "model.onnx"),
            sess_options=opts, providers=["CPUExecutionProvider"])
        self.dim = 512
        self.max_len = 512

    def _encode_batch(self, texts, max_len=None):
        max_len = max_len or self.max_len
        encoded = []
        longest = 0
        for t in texts:
            enc = self.tokenizer.encode(t, add_special_tokens=True)
            ids = enc.ids[:max_len]
            encoded.append(ids)
            longest = max(longest, len(ids))
        n = len(encoded)
        input_ids = np.zeros((n, longest), dtype=np.int64)
        attention = np.zeros((n, longest), dtype=np.int64)
        for i, ids in enumerate(encoded):
            input_ids[i, :len(ids)] = ids
            attention[i, :len(ids)] = 1
        token_type = np.zeros((n, longest), dtype=np.int64)
        return input_ids, attention, token_type

    def embed(self, texts, batch_size=16):
        """批量嵌入，返回 [n, 512] 的 L2 归一化向量。"""
        texts = list(texts)
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        out = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            input_ids, attention, token_type = self._encode_batch(batch)
            res = self.session.run(
                ["sentence_embedding"],
                {"input_ids": input_ids, "attention_mask": attention,
                 "token_type_ids": token_type})[0]
            out.append(res)
        vecs = np.concatenate(out, axis=0).astype(np.float32)
        norms = np.linalg.norm(vecs, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return vecs / norms

    def embed_query(self, text):
        return self.embed([text])[0]

    def cosine(self, a, b):
        """两向量的余弦相似度（已归一化 -> 点积）。"""
        return float(np.dot(a, b))


if __name__ == "__main__":
    m = BgeEmbedder()
    pairs = [
        ("乾卦 自强不息", "天行健 君子以自强不息"),
        ("乾卦 自强不息", "今天天气怎么样"),
        ("换工作 跳槽", "离职 转岗 换工作"),
    ]
    for a, b in pairs:
        va, vb = m.embed_query(a), m.embed_query(b)
        print("%.4f  %r  ~  %r" % (m.cosine(va, vb), a, b))
    print("dim:", m.dim)
