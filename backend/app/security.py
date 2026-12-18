import secrets
import threading
from collections import Counter

from fastapi import Depends, HTTPException, Request
from redis import RedisError
from sqlalchemy import delete

from .config import cfg
from .db import Login, User, dep, now
from .github import digest
from .rag import cache

lock = threading.Lock()
buckets = Counter()


def limit(key, maximum):
    key = "dp:rate:" + digest(key) + ":" + str(now() // 60)
    if cache:
        try:
            n = cache.pipeline(transaction=False).incr(key).expire(key, 90).execute()[0]
        except RedisError:
            raise HTTPException(503, "Rate limiter unavailable") from None
    else:
        with lock:
            if len(buckets) > 5000:
                buckets.clear()
            buckets[key] += 1
            n = buckets[key]
    if n > maximum:
        raise HTTPException(429, "Request limit reached. Try again next minute.")


def lookup(req, db):
    token = req.cookies.get("dp")
    if not token:
        return None
    session = db.get(Login, digest(token))
    if session and session.expires > now():
        return db.get(User, session.owner)


def user(request: Request, db=Depends(dep)):
    who = lookup(request, db)
    if not who:
        raise HTTPException(401, "Session expired. Reload the workspace.")
    return who


def sign_in(response, who, db):
    raw = secrets.token_urlsafe(40)
    db.execute(delete(Login).where(Login.expires <= now()))
    db.add(Login(id=digest(raw), owner=who.id, expires=now() + 86400 * 7))
    db.commit()
    response.set_cookie(
        "dp", raw, httponly=True, secure=cfg.production, samesite="lax", max_age=86400 * 7
    )


def provider(who):
    return "offline" if cfg.production and not who.github_id else cfg.model_provider
