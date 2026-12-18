import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np
from rank_bm25 import BM25Okapi
from redis import Redis, RedisError
from sqlalchemy import select

from .config import cfg, event
from .db import Chunk, File, pg

cache = (
    Redis.from_url(cfg.redis_url, socket_connect_timeout=3, socket_timeout=3)
    if cfg.redis_url
    else None
)


def tokens(text):
    return [
        x
        for x in re.findall("[a-z0-9]+", re.sub("([a-z])([A-Z])", r"\1 \2", text).lower())
        if len(x) > 1
        and x
        not in {
            "the",
            "is",
            "in",
            "do",
            "does",
            "to",
            "it",
            "are",
            "what",
            "how",
            "this",
            "of",
            "and",
            "for",
            "with",
            "me",
            "about",
            "where",
        }
    ]


@lru_cache(maxsize=1)
def encoder():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name="sentence-transformers/all-MiniLM-L6-v2", threads=2)


def hash_vector(text):
    vector = np.zeros(384, dtype=np.float32)
    for word, n in Counter(tokens(text)).items():
        index = int.from_bytes(hashlib.blake2b(word.encode(), digest_size=4).digest(), "big")
        vector[index % 384] += (1 + math.log(n)) * (1 if index & 512 else -1)
    return (vector / max(float(np.linalg.norm(vector)), 1e-6)).tolist()


def vectors(texts):
    if cfg.embeddings == "minilm":
        return [v.tolist() for v in encoder().embed(texts, batch_size=16)]
    return [hash_vector(x) for x in texts]


def search(db, repo, query, k=6):
    if cfg.embeddings != repo.encoder:
        raise ValueError("Refresh the index after changing embedding mode.")
    key = (
        "dp:search:"
        + repo.id
        + ":"
        + repo.head
        + ":"
        + repo.encoder
        + ":"
        + hashlib.sha256(f"{query}:{k}".encode()).hexdigest()
    )
    if cache:
        try:
            hit = cache.get(key)
            if hit:
                return json.loads(hit)
        except RedisError:
            event("cache_miss", reason="unavailable")
    q = tokens(query)
    vector = vectors([query])[0]
    cols = [Chunk.id, File.path, Chunk.name, Chunk.start, Chunk.end, Chunk.body]
    if not pg:
        cols.append(Chunk.embedding)
    rows = db.execute(
        select(*cols).join(File, File.id == Chunk.file).where(Chunk.repo == repo.id)
    ).all()
    if not rows:
        return []
    corpus = [tokens(f"{r.path} {r.name} {r.name} {r.body}") for r in rows]
    bm = BM25Okapi([t or ["_"] for t in corpus])
    scores = bm.get_scores(q)
    lexical = [
        i
        for i in sorted(range(len(rows)), key=lambda i: -scores[i])
        if set(q).intersection(corpus[i])
    ][:50]
    if pg:
        distance = Chunk.embedding.cosine_distance(vector)
        matches = db.execute(
            select(Chunk.id).where(Chunk.repo == repo.id).order_by(distance).limit(50)
        ).scalars()
        positions = {r.id: i for i, r in enumerate(rows)}
        semantic = [positions[x] for x in matches if x in positions]
    else:
        sims = np.array([r.embedding for r in rows]) @ np.array(vector)
        semantic = np.argsort(-sims)[:50].tolist()
    ranks = Counter()
    for group in (lexical, semantic):
        for rank, i in enumerate(group):
            ranks[i] += 1 / (25 + rank)
    for i in ranks:
        if rows[i].name and rows[i].name.lower() in query.lower():
            ranks[i] += 0.05
    result = [
        dict(
            path=rows[i].path,
            name=rows[i].name,
            start=rows[i].start,
            end=rows[i].end,
            body=rows[i].body,
            score=round(score, 5),
        )
        for i, score in ranks.most_common(k)
    ]
    if cache:
        try:
            cache.setex(key, 180, json.dumps(result))
        except RedisError:
            event("cache_write_failed")
    return result
