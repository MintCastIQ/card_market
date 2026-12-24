import hashlib
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

@dataclass(frozen=True)
class ImageFingerprint:
    file_sha256: str
    dhash_hex: str
    width: int
    height: int

@dataclass(frozen=True)
class PairFingerprint:
    front: ImageFingerprint
    back: ImageFingerprint
    pair_sha256: str

def compute_dhash_hex(image_path: Path, hash_size: int = 8) -> tuple[str, int, int]:
    """Compute a 64-bit horizontal difference hash (16 hex chars) plus dimensions."""
    with Image.open(image_path) as img:
        oriented = ImageOps.exif_transpose(img)
        width, height = oriented.size
        gray = oriented.convert("L").resize(
            (hash_size + 1, hash_size),
            Image.Resampling.LANCZOS,
        )
        pixels = list(gray.getdata())

    bits = 0
    row_stride = hash_size + 1
    for row in range(hash_size):
        offset = row * row_stride
        for col in range(hash_size):
            bits = (bits << 1) | int(pixels[offset + col] > pixels[offset + col + 1])

    hex_width = (hash_size * hash_size) // 4
    return f"{bits:0{hex_width}x}", width, height

def fingerprint_image(image_path: Path) -> ImageFingerprint:
    digest = hashlib.sha256(image_path.read_bytes()).hexdigest()
    dhash_hex, width, height = compute_dhash_hex(image_path)
    return ImageFingerprint(
        file_sha256=digest,
        dhash_hex=dhash_hex,
        width=width,
        height=height,
    )

def fingerprint_pair(front_path: Path, back_path: Path) -> PairFingerprint:
    front_fp = fingerprint_image(front_path)
    back_fp = fingerprint_image(back_path)
    pair_digest = hashlib.sha256(
        f"{front_fp.file_sha256}:{back_fp.file_sha256}".encode("ascii")
    ).hexdigest()
    return PairFingerprint(front=front_fp, back=back_fp, pair_sha256=pair_digest)

def hamming_distance(hex_a: str, hex_b: str) -> int:
    return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()
