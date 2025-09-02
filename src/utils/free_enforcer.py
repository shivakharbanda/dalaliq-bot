import logging
import time
from datetime import datetime, timedelta, timezone

import redis.asyncio as redis

from src.utils.constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


class FreeEnforcer:
    def __init__(self, r: "redis.Redis"):
        self.r = r
        self.prefix = CONSTANTS.KEY_PREFIX
        self.quota = CONSTANTS.FREE_DAILY_QUOTA_PER_COMMAND
        self.burst = CONSTANTS.RATE_BURST
        self.rate_per_min = CONSTANTS.RATE_PER_MIN

        # Lua: token bucket in a single atomic op
        self._lua_token_bucket = """
        local key = KEYS[1]
        local now_ms = tonumber(ARGV[1])
        local burst = tonumber(ARGV[2])
        local rate_per_min = tonumber(ARGV[3])
        local rate_per_ms = rate_per_min / 60000.0

        local h = redis.call('HMGET', key, 'tokens', 'last_ms')
        local tokens = tonumber(h[1])
        local last_ms = tonumber(h[2])

        if tokens == nil then tokens = burst end
        if last_ms == nil then last_ms = now_ms end

        local elapsed = now_ms - last_ms
        if elapsed > 0 then
            tokens = math.min(burst, tokens + (elapsed * rate_per_ms))
        end

        local allowed = 0
        if tokens >= 1.0 then
            tokens = tokens - 1.0
            allowed = 1
        end

        redis.call('HMSET', key, 'tokens', tokens, 'last_ms', now_ms)
        redis.call('EXPIRE', key, 3600) -- keep short-lived
        return allowed
        """

    def _rl_key(self, user_id: int, cmd: str) -> str:
        return f"{self.prefix}:rl:{user_id}:{cmd}"

    def _quota_key(self, user_id: int, cmd: str) -> str:
        day = datetime.now(timezone.utc).strftime("%Y%m%d")  # daily window in UTC
        return f"{self.prefix}:q:{day}:{user_id}:{cmd}"

    async def _rate_allow(self, user_id: int, cmd: str) -> bool:
        key = self._rl_key(user_id, cmd)
        now_ms = int(time.time() * 1000)
        allowed = await self.r.eval(self._lua_token_bucket, 1, key, now_ms, self.burst, self.rate_per_min)
        return allowed == 1

    async def _quota_remaining(self, user_id: int, cmd: str) -> int:
        key = self._quota_key(user_id, cmd)
        current = await self.r.get(key)
        used = int(current) if current is not None else 0
        return max(0, self.quota - used)

    async def _quota_inc(self, user_id: int, cmd: str) -> int:
        key = self._quota_key(user_id, cmd)
        new_val = await self.r.incr(key)
        # expire at next UTC midnight
        now = datetime.now(timezone.utc)
        tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        ttl = int((tomorrow - now).total_seconds())
        await self.r.expire(key, ttl)
        return new_val

    async def allow(self, user_id: int, cmd: str) -> tuple[bool, str]:
        # 1) Rate-limit first (does not consume quota on denial)
        rl_ok = await self._rate_allow(user_id, cmd)
        if not rl_ok:
            rem = await self._quota_remaining(user_id, cmd)
            return False, f"Slow down. You are being rate limited. Remaining daily free uses for /{cmd}: {rem}."

        # 2) Quota check
        rem_before = await self._quota_remaining(user_id, cmd)
        if rem_before <= 0:
            return False, f"You have used your free daily quota for /{cmd}. Please come back later."

        # 3) Consume one unit
        await self._quota_inc(user_id, cmd)
        rem_after = rem_before - 1
        return True, f"OK (/{cmd}). Remaining daily free uses: {rem_after}."

