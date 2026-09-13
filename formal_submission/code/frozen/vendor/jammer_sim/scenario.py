"""Evaluator-only scenario and stationary, bounded error fields."""
from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import random

ERROR_MODELS = ("zero", "constant_positive", "constant_negative", "hashed", "smooth")
LAYOUTS = ("uniform", "boundary", "clustered", "minimum_radius")


def finite(value):
    try:
        return (isinstance(value, (int, float)) and not isinstance(value, bool)
                and math.isfinite(value))
    except OverflowError:
        return False


@dataclass(frozen=True)
class Target:
    channel: int
    x: float
    y: float
    radius: float


@dataclass(frozen=True)
class Scenario:
    seed: int
    targets: tuple[Target, ...]
    error_model: str = "smooth"
    layout: str = "custom"
    error_scale_m: float = 200.0
    error_per_channel: bool = False
    fixture: bool = False

    def __post_init__(self):
        if type(self.seed) is not int:
            raise ValueError("seed must be an integer")
        if self.error_model not in ERROR_MODELS:
            raise ValueError("unknown error model")
        if not finite(self.error_scale_m) or self.error_scale_m <= 0:
            raise ValueError("error_scale_m must be positive and finite")
        if type(self.fixture) is not bool or type(self.error_per_channel) is not bool:
            raise ValueError("fixture and error_per_channel must be boolean")
        if not isinstance(self.layout, str):
            raise ValueError("layout must be a string")
        if not (0 <= len(self.targets) <= 20 if self.fixture else 10 <= len(self.targets) <= 16):
            raise ValueError("Q3 requires 10..16 targets; tiny rule tests must set fixture=true")
        channels = set()
        for t in self.targets:
            if type(t.channel) is not int or not 1 <= t.channel <= 20 or t.channel in channels:
                raise ValueError("target channels must be unique integers in 1..20")
            channels.add(t.channel)
            if not all(finite(v) for v in (t.x, t.y, t.radius)):
                raise ValueError("nonfinite target geometry")
            if math.hypot(t.x, t.y) > 1800.000000001 or not 1000 <= t.radius <= 1500:
                raise ValueError("target outside Q3 geometry/radius bounds")

    def to_dict(self):
        return {"schema_version": 1, "source": "synthetic_not_official", **asdict(self)}

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.pop("schema_version", None) != 1 or data.pop("source", None) != "synthetic_not_official":
            raise ValueError("unsupported or unlabelled scenario")
        data["targets"] = tuple(Target(**t) for t in data["targets"])
        return cls(**data)


def generate(seed=42, count=None, layout="uniform", error_model="smooth", **kwargs):
    if layout not in LAYOUTS:
        raise ValueError("unknown layout")
    rng = random.Random(seed)
    count = rng.randint(10, 16) if count is None else count
    if type(count) is not int or not 10 <= count <= 16:
        raise ValueError("count must be an integer in 10..16")
    cluster_angle = rng.uniform(0, 2 * math.pi)
    cluster = (1200 * math.cos(cluster_angle), 1200 * math.sin(cluster_angle))
    targets = []
    for channel in sorted(rng.sample(range(1, 21), count)):
        angle = rng.uniform(0, 2 * math.pi)
        if layout == "boundary":
            radius = rng.uniform(1750, 1800)
            x, y = radius * math.cos(angle), radius * math.sin(angle)
        elif layout == "clustered":
            radius = 200 * math.sqrt(rng.random())
            x, y = cluster[0] + radius * math.cos(angle), cluster[1] + radius * math.sin(angle)
        else:
            radius = 1800 * math.sqrt(rng.random())
            x, y = radius * math.cos(angle), radius * math.sin(angle)
        targets.append(Target(channel, x, y, 1000.0 if layout == "minimum_radius" else rng.uniform(1000, 1500)))
    return Scenario(seed, tuple(targets), error_model, layout, **kwargs)


class ErrorField:
    """No evolving RNG: revisiting a point always returns the same error.

    Default field is shared across channels; per-channel fields are an explicit
    alternative assumption. Neither correlation model is claimed to be official.
    """
    def __init__(self, scenario):
        self.scenario = scenario

    def _sample(self, *parts):
        key = json.dumps([self.scenario.seed, *parts], separators=(",", ":"))
        value = int.from_bytes(hashlib.blake2b(key.encode(), digest_size=8).digest(), "big")
        return 2 * (value / (2**64 - 1)) - 1

    def value(self, x, y, channel):
        s = self.scenario
        mode = s.error_model
        if mode == "zero":
            return 0.0
        if mode.startswith("constant_"):
            return 1.0 if mode == "constant_positive" else -1.0
        key = channel if s.error_per_channel else 0
        # Canonicalize signed zero and int/float representations of coordinates.
        x, y = float(x) + 0.0, float(y) + 0.0
        if mode == "hashed":
            return self._sample(key, x.hex(), y.hex())
        gx, gy = x / s.error_scale_m, y / s.error_scale_m
        ix, iy = math.floor(gx), math.floor(gy)
        tx, ty = gx - ix, gy - iy
        tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
        return sum(self._sample(key, ix + dx, iy + dy) * wx * wy
                   for dx, wx in ((0, 1 - tx), (1, tx))
                   for dy, wy in ((0, 1 - ty), (1, ty)))
