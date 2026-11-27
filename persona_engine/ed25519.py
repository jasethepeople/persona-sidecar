"""RFC 8032 Ed25519. Stdlib only — no pip on the VM."""
import hashlib

q = 2**255 - 19
l = 2**252 + 27742317777372353535851937790883648493


def _H(m):
    return hashlib.sha512(m).digest()


def _inv(x):
    return pow(x, q - 2, q)


_d = -121665 * _inv(121666) % q
_I = pow(2, (q - 1) // 4, q)


def _xrecover(y):
    xx = (y * y - 1) * _inv(_d * y * y + 1)
    x = pow(xx, (q + 3) // 8, q)
    if (x * x - xx) % q != 0:
        x = (x * _I) % q
    return q - x if x % 2 != 0 else x


_By = 4 * _inv(5) % q
_B = (_xrecover(_By), _By, 1, _xrecover(_By) * _By % q)


def _add(P, Q):
    x1, y1, z1, t1 = P
    x2, y2, z2, t2 = Q
    x3 = (x1 * y2 + x2 * y1) * _inv(1 + _d * t1 * t2) % q
    y3 = (y1 * y2 + x1 * x2) * _inv(1 - _d * t1 * t2) % q
    return (x3, y3, z1 * z2 % q, x3 * y3 % q)


def _mul(P, e):
    Q = (0, 1, 1, 0)
    for i in range(e.bit_length() - 1, -1, -1):
        Q = _add(Q, Q)
        if (e >> i) & 1:
            Q = _add(Q, P)
    return Q


def _enc(P):
    x, y, z, _ = P
    zi = _inv(z)
    x, y = x * zi % q, y * zi % q
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _scalar(h):
    return 2**254 + sum(2**i * ((h[i // 8] >> (i % 8)) & 1) for i in range(3, 254))


def public_key(sk: bytes) -> bytes:
    return _enc(_mul(_B, _scalar(_H(sk))))


def sign(sk: bytes, msg: bytes) -> bytes:
    h = _H(sk)
    a = _scalar(h)
    A = _enc(_mul(_B, a))
    r = int.from_bytes(_H(h[32:] + msg), "little") % l
    Rs = _enc(_mul(_B, r))
    k = int.from_bytes(_H(Rs + A + msg), "little") % l
    return Rs + ((r + k * a) % l).to_bytes(32, "little")


def verify(pub: bytes, msg: bytes, sig: bytes) -> bool:
    if len(sig) != 64 or len(pub) != 32:
        return False
    y = int.from_bytes(pub, "little")
    x = _xrecover(y & ((1 << 255) - 1))
    if (x & 1) != (y >> 255):
        x = q - x
    A = (x, y & ((1 << 255) - 1), 1, x * (y & ((1 << 255) - 1)) % q)
    Rs, S = sig[:32], int.from_bytes(sig[32:], "little")
    if S >= l:
        return False
    ry = int.from_bytes(Rs, "little")
    rx = _xrecover(ry & ((1 << 255) - 1))
    if (rx & 1) != (ry >> 255):
        rx = q - rx
    R = (rx, ry & ((1 << 255) - 1), 1, rx * (ry & ((1 << 255) - 1)) % q)
    k = int.from_bytes(_H(Rs + pub + msg), "little") % l
    return _enc(_mul(_B, S)) == _enc(_add(R, _mul(A, k)))
