import uuid
from typing import List, Set
from django.core.cache import cache
from django.utils import timezone
from django.contrib.auth import get_user_model
from channels.db import database_sync_to_async
from apps.friends.services.friends import get_friends

User = get_user_model()

PRESENCE_TTL = 60  # seconds

def get_presence_key(user_id: uuid.UUID | str) -> str:
    return f"presence:user:{user_id}"

def get_connections_key(user_id: uuid.UUID | str) -> str:
    return f"presence:connections:{user_id}"

@database_sync_to_async
def set_user_online_status_in_db(user_id: uuid.UUID | str, is_online: bool) -> None:
    update_kwargs = {"is_online": is_online}
    if not is_online:
        update_kwargs["last_online"] = timezone.now()
    User.objects.filter(id=user_id).update(**update_kwargs)

async def mark_user_online(user_id: uuid.UUID | str, channel_name: str | None = None) -> bool:
    """
    Marks user online in cache with multi-connection awareness and updates DB status.
    """
    presence_key = get_presence_key(user_id)
    conn_key = get_connections_key(user_id)

    # Set presence heartbeat TTL
    await cache.aset(presence_key, True, timeout=PRESENCE_TTL)

    # Track active WebSocket channel if provided
    if channel_name:
        connections: Set[str] = await cache.aget(conn_key) or set()
        if not isinstance(connections, set):
            connections = set()
        connections.add(channel_name)
        await cache.aset(conn_key, connections, timeout=PRESENCE_TTL * 2)

    await set_user_online_status_in_db(user_id, is_online=True)
    return True

async def refresh_user_heartbeat(user_id: uuid.UUID | str) -> bool:
    """
    Refreshes presence TTL on heartbeat.
    """
    presence_key = get_presence_key(user_id)
    conn_key = get_connections_key(user_id)
    await cache.aset(presence_key, True, timeout=PRESENCE_TTL)
    connections = await cache.aget(conn_key)
    if connections:
        await cache.aset(conn_key, connections, timeout=PRESENCE_TTL * 2)
    return True

async def mark_user_offline(user_id: uuid.UUID | str, channel_name: str | None = None) -> bool:
    """
    Marks user offline if no active connections remain.
    """
    presence_key = get_presence_key(user_id)
    conn_key = get_connections_key(user_id)

    if channel_name:
        connections: Set[str] = await cache.aget(conn_key) or set()
        if isinstance(connections, set) and channel_name in connections:
            connections.discard(channel_name)
            if connections:
                # Other connections still active for this user
                await cache.aset(conn_key, connections, timeout=PRESENCE_TTL * 2)
                return False
        # No more active connections
        await cache.adelete(conn_key)

    await cache.adelete(presence_key)
    await set_user_online_status_in_db(user_id, is_online=False)
    return True

def get_online_friends(user) -> list:
    """
    Retrieves the list of online friend User instances for the user in a single batch cache operation.
    """
    friends = get_friends(user)
    if not friends:
        return []
    
    key_map = {get_presence_key(friend.id): friend for friend in friends}
    active_keys = cache.get_many(list(key_map.keys()))
    return [key_map[key] for key in active_keys if active_keys.get(key)]

def get_online_friend_ids(user) -> List[uuid.UUID]:
    """
    Retrieves the list of online friend IDs for the user in a single batch cache operation.
    """
    return [friend.id for friend in get_online_friends(user)]
