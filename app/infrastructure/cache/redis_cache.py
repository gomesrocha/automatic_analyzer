"""Redis cache implementation."""

import json
import logging
from typing import Any, Dict, List, Optional

try:
    import redis.asyncio as redis
except ImportError:
    redis = None

logger = logging.getLogger(__name__)


class RedisCache:
    """Redis-based cache implementation with advanced features."""
    
    def __init__(self, redis_url: str, key_prefix: str = "ado_cache:"):
        if redis is None:
            raise ImportError("redis package is required for RedisCache")
        
        self.redis_url = redis_url
        self.key_prefix = key_prefix
        self.redis_client = None
        self._stats_key = f"{key_prefix}stats"
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize Redis client."""
        try:
            self.redis_client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30
            )
            logger.info(f"Redis client initialized: {self.redis_url}")
        except Exception as e:
            logger.error(f"Failed to initialize Redis client: {e}")
            raise
    
    def _prefixed_key(self, key: str) -> str:
        """Add prefix to key."""
        return f"{self.key_prefix}{key}"
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from Redis cache."""
        if not self.redis_client:
            return None
        
        prefixed_key = self._prefixed_key(key)
        
        try:
            value = await self.redis_client.get(prefixed_key)
            if value is None:
                await self._increment_stat('misses')
                return None
            
            # Deserialize JSON
            result = json.loads(value)
            await self._increment_stat('hits')
            return result
            
        except json.JSONDecodeError as e:
            logger.warning(f"Redis JSON decode failed for key {key}: {e}")
            # Delete corrupted entry
            await self.redis_client.delete(prefixed_key)
            await self._increment_stat('misses')
            return None
        except Exception as e:
            logger.warning(f"Redis get failed for key {key}: {e}")
            await self._increment_stat('errors')
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in Redis cache."""
        if not self.redis_client:
            return False
        
        prefixed_key = self._prefixed_key(key)
        
        try:
            # Serialize to JSON
            serialized_value = json.dumps(value, default=str, ensure_ascii=False)
            
            if ttl:
                await self.redis_client.setex(prefixed_key, ttl, serialized_value)
            else:
                await self.redis_client.set(prefixed_key, serialized_value)
            
            await self._increment_stat('sets')
            return True
            
        except Exception as e:
            logger.warning(f"Redis set failed for key {key}: {e}")
            await self._increment_stat('errors')
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete value from Redis cache."""
        if not self.redis_client:
            return False
        
        prefixed_key = self._prefixed_key(key)
        
        try:
            result = await self.redis_client.delete(prefixed_key)
            await self._increment_stat('deletes')
            return result > 0
        except Exception as e:
            logger.warning(f"Redis delete failed for key {key}: {e}")
            await self._increment_stat('errors')
            return False
    
    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern."""
        if not self.redis_client:
            return 0
        
        prefixed_pattern = self._prefixed_key(pattern)
        
        try:
            # Get all matching keys
            keys = await self.redis_client.keys(prefixed_pattern)
            if not keys:
                return 0
            
            # Delete in batches
            deleted_count = 0
            batch_size = 100
            
            for i in range(0, len(keys), batch_size):
                batch = keys[i:i + batch_size]
                result = await self.redis_client.delete(*batch)
                deleted_count += result
            
            await self._increment_stat('deletes', deleted_count)
            return deleted_count
            
        except Exception as e:
            logger.warning(f"Redis pattern delete failed for pattern {pattern}: {e}")
            await self._increment_stat('errors')
            return 0
    
    async def get_keys(self, pattern: str = '*') -> List[str]:
        """Get all keys matching a pattern."""
        if not self.redis_client:
            return []
        
        prefixed_pattern = self._prefixed_key(pattern)
        
        try:
            keys = await self.redis_client.keys(prefixed_pattern)
            # Remove prefix from keys
            return [key[len(self.key_prefix):] for key in keys]
        except Exception as e:
            logger.warning(f"Redis keys failed for pattern {pattern}: {e}")
            return []
    
    async def clear(self) -> bool:
        """Clear all cache entries with our prefix."""
        if not self.redis_client:
            return False
        
        try:
            # Delete all keys with our prefix
            pattern = f"{self.key_prefix}*"
            keys = await self.redis_client.keys(pattern)
            
            if keys:
                await self.redis_client.delete(*keys)
            
            # Reset stats
            await self.redis_client.delete(self._stats_key)
            
            return True
            
        except Exception as e:
            logger.warning(f"Redis clear failed: {e}")
            await self._increment_stat('errors')
            return False
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        if not self.redis_client:
            return {}
        
        try:
            # Get basic Redis info
            info = await self.redis_client.info('memory')
            
            # Get our stats
            stats = await self.redis_client.hgetall(self._stats_key)
            stats = {k: int(v) for k, v in stats.items()} if stats else {}
            
            # Count our keys
            our_keys = await self.redis_client.keys(f"{self.key_prefix}*")
            key_count = len([k for k in our_keys if k != self._stats_key])
            
            total_requests = stats.get('hits', 0) + stats.get('misses', 0)
            hit_rate = stats.get('hits', 0) / total_requests if total_requests > 0 else 0
            
            return {
                'type': 'redis',
                'entries': key_count,
                'hit_rate': hit_rate,
                'memory_used_bytes': info.get('used_memory', 0),
                'memory_peak_bytes': info.get('used_memory_peak', 0),
                'stats': stats
            }
            
        except Exception as e:
            logger.warning(f"Redis stats failed: {e}")
            return {'type': 'redis', 'error': str(e)}
    
    async def _increment_stat(self, stat_name: str, increment: int = 1):
        """Increment a statistic counter."""
        try:
            await self.redis_client.hincrby(self._stats_key, stat_name, increment)
            # Set expiration on stats key (24 hours)
            await self.redis_client.expire(self._stats_key, 86400)
        except Exception as e:
            logger.debug(f"Failed to increment stat {stat_name}: {e}")
    
    async def ping(self) -> bool:
        """Test Redis connection."""
        try:
            await self.redis_client.ping()
            return True
        except Exception:
            return False