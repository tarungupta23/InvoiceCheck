from hashlib import sha256


def sha256_file(content: bytes) -> str:
    return sha256(content).hexdigest()
