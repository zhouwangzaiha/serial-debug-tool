"""CRC-16/Modbus calculation for serial communication."""


def crc16_modbus(data: bytes) -> int:
    """Calculate CRC-16/Modbus for given data bytes.

    Polynomial: 0x8005 (reflected: 0xA001)
    Initial value: 0xFFFF, no final XOR.

    Returns the 16-bit CRC value. On Modbus wire, the low byte is sent first.
    """
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def crc16_modbus_bytes(data: bytes) -> bytes:
    """Calculate CRC-16/Modbus and return as 2 bytes (low byte first)."""
    crc = crc16_modbus(data)
    return bytes([crc & 0xFF, (crc >> 8) & 0xFF])
