import hashlib
import itertools
import json
import zipfile
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7


def sqrt_mod(n, p):
    """One square root modulo an odd prime, or None (Tonelli–Shanks)."""
    n %= p
    if n == 0:
        return 0
    if pow(n, (p - 1) // 2, p) != 1:
        return None
    t, s = p - 1, 0
    while t % 2 == 0:
        t //= 2
        s += 1
    z = 2
    while pow(z, (p - 1) // 2, p) != p - 1:
        z += 1
    c, x, b, m = pow(z, t, p), pow(n, (t + 1) // 2, p), pow(n, t, p), s
    while b != 1:
        i, v = 1, b * b % p
        while v != 1:
            v = v * v % p
            i += 1
        d = pow(c, 1 << (m - i - 1), p)
        x, b, c, m = x * d % p, b * d * d % p, d * d % p, i
    return x


def roots(a, b, c, q):
    a, b, c = a % q, b % q, c % q
    if a == 0:
        return [(-c * pow(b, -1, q)) % q] if b else []
    d = sqrt_mod(b * b - 4 * a * c, q)
    if d is None:
        return []
    inv = pow(2 * a, -1, q)
    return [(-b + d) * inv % q, (-b - d) * inv % q]


archive = Path(__file__).parent / 'Журнал с подписями.zip'
with zipfile.ZipFile(archive) as z:
    data = json.loads(z.read(next(n for n in z.namelist() if n.endswith('.json'))))
q, p, g, y = (data[k] for k in ('q', 'p', 'g', 'y'))
sigs = data['sigs']
first = next(i for i, sig in enumerate(sigs) if data['first_signed'] in sig['m'])
# k_i = A_i * x + B_i (mod q)
coeffs = [(sig['r'] * pow(sig['s'], -1, q) % q,
           sig['h'] * pow(sig['s'], -1, q) % q) for sig in sigs]

for tail in itertools.permutations((i for i in range(len(sigs)) if i != first), 3):
    order = (first,) + tail
    d = [((coeffs[j][0] - coeffs[i][0]) % q,
          (coeffs[j][1] - coeffs[i][1]) % q) for i, j in zip(order, order[1:])]
    (a, b), (c, e), (f, h) = d
    # (k2-k1)(k4-k3) - (k3-k2)^2 = 0 mod q
    for x in roots(a*f-c*c, a*h+b*f-2*c*e, b*h-e*e, q):
        if pow(g, x, p) != y:
            continue
        key = hashlib.sha256(x.to_bytes(20, 'big')).digest()
        aes = data['aes']
        decryptor = Cipher(algorithms.AES(key), modes.CBC(bytes.fromhex(aes['iv']))).decryptor()
        padded = decryptor.update(bytes.fromhex(aes['ct'])) + decryptor.finalize()
        unpadder = PKCS7(128).unpadder()
        plaintext = unpadder.update(padded) + unpadder.finalize()
        print('x =', x)
        print('Первые четыре заказа:', *(sigs[i]['m'] for i in order), sep='\n  ')
        print('Сообщение:', plaintext.decode())
        raise SystemExit

raise RuntimeError('Ключ не найден')
