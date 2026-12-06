"""Извлекает скрытый архив из предоставленного файла traffic.pcap."""
import struct
from pathlib import Path

folder = Path(__file__).resolve().parent
data = bytearray()

with (folder / 'traffic.pcap').open('rb') as capture:
    header = capture.read(24)
    if len(header) != 24 or header[:4] != b'\xd4\xc3\xb2\xa1':
        raise ValueError('Ожидался PCAP с little-endian заголовком')
    while record := capture.read(16):
        if len(record) != 16:
            raise ValueError('Неполный заголовок пакета')
        _, _, length, _ = struct.unpack('<IIII', record)
        packet = capture.read(length)
        if len(packet) != length or length < 78:
            raise ValueError('Неполный или короткий пакет')
        data.extend(packet[62:78])

password = data[:16].decode('ascii')
archive = data[16:]
if not archive.startswith(b'7z\xbc\xaf\x27\x1c'):
    raise ValueError('Сигнатура архива 7z не найдена')
output = folder / 'recovered.7z'
output.write_bytes(archive)
print('Пароль:', password)
print('Архив:', output)
