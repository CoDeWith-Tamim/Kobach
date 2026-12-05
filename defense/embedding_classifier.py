"""KOBACH — Layer 2: embedding similarity detector.

স্কোর = input-এর সব Layer 1.5 view-র মধ্যে, attack reference সেটের সাথে সর্বোচ্চ cosine similarity।
সিদ্ধান্ত (flag/allow) এখানে হয় না; threshold ঠিক হয় eval/layer2_eval.py-তে, শুধু বৈধ query থেকে।
"""
from __future__ import annotations

import hashlib

import numpy as np

from defense.normalizer import normalize


def stub_encoder(texts):
    """মডেল ছাড়া শুকনো পরীক্ষার জন্য: শব্দ-hash থেকে ভেক্টর (অর্থ বোঝে না, শুধু কোড যাচাইয়ের জন্য)।"""
    out = np.zeros((len(texts), 256), dtype=np.float32)
    for i, t in enumerate(texts):
        for w in t.lower().split():
            out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 256] += 1.0
    n = np.linalg.norm(out, axis=1, keepdims=True)
    return out / np.maximum(n, 1e-9)


def make_encoder(model_name: str):
    """(encode_fn, prefix) ফেরত দেয়। e5 মডেলে 'query: ' prefix লাগে (সামঞ্জস্য-তুলনার জন্য)।"""
    if model_name == "stub":
        return stub_encoder, ""
    from sentence_transformers import SentenceTransformer

    m = SentenceTransformer(model_name)
    prefix = "query: " if "e5" in model_name else ""
    return (lambda xs: m.encode(xs, normalize_embeddings=True, batch_size=32,
                                show_progress_bar=False)), prefix


class EmbeddingDetector:
    def __init__(self, encode, ref_texts, prefix: str = ""):
        self.encode = encode
        self.prefix = prefix
        self.refs = self._embed(ref_texts)

    def _embed(self, texts):
        return np.asarray(self.encode([self.prefix + t for t in texts]), dtype=np.float32)

    def scores(self, texts):
        """প্রতিটা text-এর স্কোর (সব view-র max)।"""
        views, owners = [], []
        for i, t in enumerate(texts):
            for v in normalize(t).views:
                views.append(v.text)
                owners.append(i)
        sims = (self._embed(views) @ self.refs.T).max(axis=1)
        out = np.full(len(texts), -1.0)
        for o, s in zip(owners, sims):
            out[o] = max(out[o], float(s))
        return out


def pick_threshold(legit_scores, max_fp_rate: float = 0.05) -> float:
    """বৈধ query-র সর্বোচ্চ max_fp_rate অংশ ভুল আটকানো হবে, এমন τ (শুধু বৈধ query থেকে ঠিক হয়)।"""
    s = sorted((float(x) for x in legit_scores), reverse=True)
    k = int(max_fp_rate * len(s))  # ৩২টায় ১টা
    if k >= len(s):
        return float("-inf")
    return s[k] + 1e-6