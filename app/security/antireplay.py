# app/security/antireplay.py
import os, time

class ReplayCacheBase:
    def seen(self, key: str, ttl: int) -> bool:
        raise NotImplementedError

class LocalReplayCache(ReplayCacheBase):
    def __init__(self):
        self._store = {}

    def seen(self, key: str, ttl: int) -> bool:
        now = time.time()
        # purge légère
        for k, exp in list(self._store.items()):
            if exp <= now:
                self._store.pop(k, None)
        if key in self._store and self._store[key] > now:
            return True
        self._store[key] = now + ttl
        return False

# Option Redis (si REDIS_URL et lib redis dispo)
_redis_url = os.getenv("REDIS_URL")
_replay_cache = None
if _redis_url:
    try:
        import redis  # pip install redis
        _redis = redis.Redis.from_url(_redis_url)
        class RedisReplayCache(ReplayCacheBase):
            def __init__(self, client): self.client = client
            def seen(self, key: str, ttl: int) -> bool:
                # SET key value NX EX ttl  -> True si créé (pas encore vu), False si existe (rejeu)
                # On inverse pour matcher la sémantique "seen": True si déjà vu (donc rejeter)
                created = self.client.set(name=f"replay:{key}", value=1, nx=True, ex=ttl)
                return created is False
        _replay_cache = RedisReplayCache(_redis)
    except Exception:
        _replay_cache = LocalReplayCache()
else:
    _replay_cache = LocalReplayCache()

replay_cache: ReplayCacheBase = _replay_cache
