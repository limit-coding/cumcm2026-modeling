"""Optional CUDA candidate-position filtering, NOT a GPU simulator backend.

Only hypothetical positions and public observations enter this kernel. The
existing baseline does not call it. A future particle/grid policy can use its
mask for candidate screening, not as a continuous coverage certificate.
"""
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import math
import multiprocessing as mp
import os
from pathlib import Path
import statistics
import time

from .scheduler import atomic_json

KINDS = {"direction": 0, "near": 1, "no_signal": 2, "no_target_in_range": 3}
EPS = math.radians(1.005000001)
KERNEL = r'''
extern "C" __global__ void feasible(
    const double* points, const double* obs, const int n, const int m,
    const double tan_eps, unsigned char* mask) {
    int i = blockDim.x * blockIdx.x + threadIdx.x;
    if (i >= n) return;
    double x = points[2*i], y = points[2*i+1];
    bool ok = x*x + y*y <= 1800.0*1800.0;
    double lower = 1000.0, upper = 1.7976931348623157e308;
    for (int j=0; j<m && ok; ++j) {
        const double* o = obs + 5*j;
        double dx=x-o[0], dy=y-o[1], d=hypot(dx,dy);
        int kind=(int)o[2];
        if (kind==2) upper=fmin(upper,d);
        else if (kind==3) ok=d>20.0;
        else {
            lower=fmax(lower,d);
            if (kind==1) ok=d<=5.0;
            else {
                double along=dx*o[3]+dy*o[4], cross=dx*o[4]-dy*o[3];
                ok=d>5.0 && along>=0.0 && fabs(cross)<=tan_eps*along;
            }
        }
        ok=ok && lower<=1500.0 && lower<upper;
    }
    mask[i]=ok;
}
'''


def encode_observations(observations):
    rows = []
    for obs in observations:
        kind = obs["kind"]
        if kind not in KINDS:
            raise ValueError("unsupported observation; cleared targets must leave the candidate filter")
        x, y = obs["station"]
        beta = float(obs["bearing_deg"]) if kind == "direction" else 0.0
        if not all(math.isfinite(float(v)) for v in (x, y, beta)):
            raise ValueError("nonfinite observation")
        rows.append([float(x), float(y), KINDS[kind], math.cos(math.radians(beta)), math.sin(math.radians(beta))])
    return rows


def filter_scalar(points, observations):
    """Independent angular CPU oracle for small correctness fixtures."""
    encode_observations(observations)
    answers = []
    for x, y in points:
        ok, lower, upper = math.hypot(x, y) <= 1800, 1000.0, math.inf
        for obs in observations:
            dx, dy = x - obs["station"][0], y - obs["station"][1]
            d, kind = math.hypot(dx, dy), obs["kind"]
            if kind == "no_signal":
                upper = min(upper, d)
            elif kind == "no_target_in_range":
                ok &= d > 20
            else:
                lower = max(lower, d)
                if kind == "near":
                    ok &= d <= 5
                else:
                    delta = math.atan2(dy, dx) - math.radians(obs["bearing_deg"])
                    ok &= d > 5 and abs(math.atan2(math.sin(delta), math.cos(delta))) <= EPS
            ok &= lower <= 1500 and lower < upper
            if not ok:
                break
        answers.append(bool(ok))
    return answers


def filter_numpy(points, observations):
    """Vectorized CPU reference, shrinking the active index set after each constraint."""
    import numpy as np
    p = np.asarray(points, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 2 or not np.isfinite(p).all():
        raise ValueError("points must be a finite N by 2 array")
    rows = encode_observations(observations)
    ok = np.sum(p*p, axis=1) <= 1800**2
    lower, upper = np.full(len(p), 1000.0), np.full(len(p), np.inf)
    for x, y, kind, cosine, sine in rows:
        indices = np.flatnonzero(ok)
        if not len(indices):
            break
        dx, dy = p[indices, 0]-x, p[indices, 1]-y
        d = np.hypot(dx, dy)
        valid = np.ones(len(indices), dtype=bool)
        if kind == 2:
            upper[indices] = np.minimum(upper[indices], d)
        elif kind == 3:
            valid &= d > 20
        else:
            lower[indices] = np.maximum(lower[indices], d)
            if kind == 1:
                valid &= d <= 5
            else:
                delta = np.arctan2(dy, dx) - math.atan2(sine, cosine)
                angle = np.arctan2(np.sin(delta), np.cos(delta))
                valid &= (d > 5) & (np.abs(angle) <= EPS)
        valid &= (lower[indices] <= 1500) & (lower[indices] < upper[indices])
        ok[indices] = valid
    return ok


class CudaCandidateFilter:
    """Caller owns device-resident positions; float64, no fast-math, no silent CPU fallback."""
    def __init__(self, observations, device=0):
        import cupy as cp
        self.cp, self.device = cp, int(device)
        rows = encode_observations(observations)
        with cp.cuda.Device(self.device):
            self.observations = cp.asarray(rows, dtype=cp.float64).reshape((-1, 5))
            self.kernel = cp.RawKernel(KERNEL, "feasible", options=("--fmad=false",))

    def resident(self, points):
        cp = self.cp
        if (not isinstance(points, cp.ndarray) or points.dtype != cp.float64
                or points.ndim != 2 or points.shape[1] != 2 or not points.flags.c_contiguous
                or points.device.id != self.device or len(points) > 2_147_483_647):
            raise ValueError("requires contiguous float64 N by 2 data on the configured GPU")
        with cp.cuda.Device(self.device):
            output = cp.empty(len(points), dtype=cp.uint8)
            if len(points):
                self.kernel(((len(points)+255)//256,), (256,),
                            (points, self.observations, cp.int32(len(points)), cp.int32(len(self.observations)), math.tan(EPS), output))
            return output

    def host(self, points):
        import numpy as np
        p = np.ascontiguousarray(points, dtype=np.float64)
        if p.ndim != 2 or p.shape[1] != 2 or not np.isfinite(p).all():
            raise ValueError("points must be a finite N by 2 array")
        with self.cp.cuda.Device(self.device):
            return self.cp.asnumpy(self.resident(self.cp.asarray(p))).astype(bool)


def benchmark_observations():
    target = (500, 200)
    stations = [(-400, -300), (100, -300), (800, 500), (0, 900)]
    obs = [dict(kind="direction", station=p, bearing_deg=math.degrees(math.atan2(target[1]-p[1], target[0]-p[0])) % 360)
           for p in stations]
    obs += [dict(kind="no_signal", station=(-1800, 0)), dict(kind="no_target_in_range", station=(900, 800))]
    return obs


def _device_benchmark(device, count, repeats, out):
    os.environ["CUDA_VISIBLE_DEVICES"] = str(device)
    os.environ["CUPY_CACHE_DIR"] = str(Path(out) / f"cuda-cache-{device}")
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[name] = "1"
    started = time.perf_counter()
    import numpy as np
    import cupy as cp
    points = np.random.default_rng(42).uniform(-1800, 1800, (count, 2))
    observations = benchmark_observations()
    candidate = CudaCandidateFilter(observations, device=0)
    expected = filter_numpy(points, observations)
    actual = candidate.host(points)
    # Separate exact rule fixtures; avoid angular half-quantum equality in this
    # comparison because last-bit transcendental differences are not certified.
    fixtures = [([[-1e-6,0], [0,0], [1e-6,0]], [dict(kind="no_signal",station=[1000,0])]),
                ([[0,0],[5,0],[5+1e-8,0]], [dict(kind="near",station=[0,0])]),
                ([[20,0],[20+1e-8,0],[19.999,0]], [dict(kind="no_target_in_range",station=[0,0])]),
                ([[1800,0],[1800+1e-8,0],[0,1800]], []),
                ([[1500,0],[1500+1e-8,0],[1000,0]], [dict(kind="direction",station=[0,0],bearing_deg=0)])]
    for test_points, history in fixtures:
        answer = CudaCandidateFilter(history).host(test_points)
        if answer.tolist() != filter_scalar(test_points, history):
            raise RuntimeError("CUDA boundary fixture mismatch")
    if not np.array_equal(expected, actual) or expected[:2000].tolist() != filter_scalar(points[:2000], observations):
        raise RuntimeError("CUDA/NumPy/scalar candidate masks disagree")
    resident_points = cp.asarray(points)
    candidate.resident(resident_points)
    cp.cuda.get_current_stream().synchronize()
    initialization = time.perf_counter()-started
    cpu_times, kernel_times, transfer_times = [], [], []
    for _ in range(repeats):
        t = time.perf_counter()
        filter_numpy(points, observations)
        cpu_times.append(time.perf_counter()-t)
        t = time.perf_counter()
        candidate.resident(resident_points)
        cp.cuda.get_current_stream().synchronize()
        kernel_times.append(time.perf_counter()-t)
        t = time.perf_counter()
        candidate.host(points)
        transfer_times.append(time.perf_counter()-t)
    props = cp.cuda.runtime.getDeviceProperties(0)
    cpu, kernel, transfer = map(statistics.median, (cpu_times, kernel_times, transfer_times))
    result = dict(device_index=device, name=props["name"].decode(), points=count, observations=len(observations), repeats=repeats,
                  dtype="float64", mask_equal=True, feasible_count=int(actual.sum()),
                  mask_sha256=hashlib.sha256(actual.tobytes()).hexdigest(),
                  cpu_numpy_median_s=cpu, gpu_resident_median_s=kernel, gpu_with_transfers_median_s=transfer,
                  speedup_resident=cpu/kernel, speedup_with_transfers=cpu/transfer,
                  initialization_and_validation_s=initialization, cupy_version=cp.__version__, numpy_version=np.__version__)
    atomic_json(Path(out) / f"device-{device}.json", result)
    return result


def gpu_benchmark(out, devices=(0,), points=1_000_000, repeats=7):
    if not devices or len(set(devices)) != len(devices) or min(devices) < 0 or not 1 <= points <= 5_000_000 or repeats < 1:
        raise ValueError("distinct GPU indices, 1..5000000 points and positive repeats required")
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    results = []
    with ProcessPoolExecutor(max_workers=len(devices), mp_context=mp.get_context("spawn")) as pool:
        futures = [pool.submit(_device_benchmark, device, points, repeats, str(out)) for device in devices]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(f"GPU {result['device_index']} verified: end-to-end candidate filter {result['speedup_with_transfers']:.2f}x versus NumPy", flush=True)
    summary = dict(scope="candidate_filter_only_not_full_simulation", source="synthetic_not_official",
                   devices=sorted(results, key=lambda r: r["device_index"]),
                   total_wall_s=time.perf_counter()-started,
                   all_masks_equal=len({r["mask_sha256"] for r in results}) == 1,
                   note="Per-device microbenchmarks run concurrently. Full policy does not use this kernel. CPU/GPU transfers and initialization reported separately.")
    atomic_json(out / "gpu_benchmark.json", summary)
    return summary
