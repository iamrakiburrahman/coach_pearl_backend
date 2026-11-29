# -*- coding: utf-8 -*-
import struct


def pack_uint16(x):
    """Pack a value as a little-endian unsigned 16-bit integer."""
    return struct.pack('<H', int(x))


def unpack_uint16(buffer):
    """Unpack a little-endian uint16 and return it with the remaining buffer."""
    data_length = struct.calcsize('H')
    return struct.unpack('<H', buffer[:data_length])[0], buffer[data_length:]


def pack_uint32(x):
    """Pack a value as a little-endian unsigned 32-bit integer."""
    return struct.pack('<I', int(x))


def unpack_uint32(buffer):
    """Unpack a little-endian uint32 and return it with the remaining buffer."""
    data_length = struct.calcsize('I')
    return struct.unpack('<I', buffer[:data_length])[0], buffer[data_length:]


def pack_string(string):
    """Pack a byte string prefixed by its 16-bit length."""
    if isinstance(string, str):
        string = string.encode('utf-8')
    return pack_uint16(len(string)) + string


def unpack_string(buffer):
    """Unpack a length-prefixed byte string and return it with the remaining buffer."""
    length, buffer = unpack_uint16(buffer)
    return buffer[:length], buffer[length:]


def pack_map_uint32(extra):
    """Pack a dictionary of uint16 keys and uint32 values."""
    if not extra:
        return pack_uint16(0)

    res = pack_uint16(len(extra))
    for k, v in extra.items():
        res += pack_uint16(k) + pack_uint32(v)
    return res


def unpack_map_uint32(buffer):
    """Unpack a dictionary of uint16 keys and uint32 values."""
    res = {}
    length, buffer = unpack_uint16(buffer)
    for _ in range(length):
        k, buffer = unpack_uint16(buffer)
        v, buffer = unpack_uint32(buffer)
        res[k] = v
    return res, buffer
