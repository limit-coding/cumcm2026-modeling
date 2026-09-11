"""Conservative observation-only Q3 baseline, not a time-optimal solution.

9 search stations cover [-1800,1800]^2 within 600*sqrt(2) < 1000 m.
After a direction reading a second station is 750 m along and 150 m
perpendicular to that reading: every compatible target lies within 1000 m.
Two bearing wedges bound a polygon; a 20 m grid in its oriented bounding
rectangle guarantees a clear attempt within sqrt(200) < 20 m of the target.
"""
import math
import time

# Returned bearings are rounded to 0.01 degrees; include half a quantum.
BEARING_BOUND_DEG = 1.005000001


def clip(poly, a, b, c):
    """Clip to a*x+b*y <= c (a conservative convex positional constraint)."""
    result = []
    if not poly:
        return result
    previous = poly[-1]
    dp = a * previous[0] + b * previous[1] - c
    for current in poly:
        dc = a * current[0] + b * current[1] - c
        if (dp <= 0) != (dc <= 0):
            t = dp / (dp - dc)
            result.append((previous[0] + t * (current[0] - previous[0]),
                           previous[1] + t * (current[1] - previous[1])))
        if dc <= 0:
            result.append(current)
        previous, dp = current, dc
    return result


def constrain(poly, point, bearing):
    lo, hi = (math.radians(bearing + sign * BEARING_BOUND_DEG) for sign in (-1, 1))
    # cross(u_lo, target-point) >= 0; cross(u_hi, target-point) <= 0.
    for a, b in ((math.sin(lo), -math.cos(lo)), (-math.sin(hi), math.cos(hi))):
        poly = clip(poly, a, b, a * point[0] + b * point[1] + 1e-8)
    # Circumscribed 64-gon around the maximum reception disk, hence no true
    # target discarded. This is an outer approximation, not a posterior model.
    for i in range(64):
        t = 2 * math.pi * i / 64
        a, b = math.cos(t), math.sin(t)
        poly = clip(poly, a, b, 1500 + a * point[0] + b * point[1] + 1e-8)
    return poly


def coverage_stations(reverse=False):
    # Origin first, then snake through the remaining grid; order affects time only.
    points = [(x, y) for i, y in enumerate((-1200, 0, 1200))
              for x in ((-1200, 0, 1200) if i % 2 == 0 else (1200, 0, -1200))
              if (x, y) != (0, 0)]
    return [(0, 0)] + (list(reversed(points)) if reverse else points)


def _deadline(robot):
    if robot.deadline is not None and time.monotonic() >= robot.deadline - 2:
        raise TimeoutError("policy stopped before the real deadline")


def locate_and_clear(robot, channel, station, reading, log, grid_step=20):
    if reading["measure_result"] == "near":
        _deadline(robot)
        return robot.clear(*station, channel)["clear_result"] == "success"
    theta = math.radians(reading["svd_deg"])
    u, v = (math.cos(theta), math.sin(theta)), (-math.sin(theta), math.cos(theta))
    second = (station[0] + 750 * u[0] + 150 * v[0], station[1] + 750 * u[1] + 150 * v[1])
    poly = constrain([(-1800, -1800), (1800, -1800), (1800, 1800), (-1800, 1800)],
                     station, reading["svd_deg"])
    _deadline(robot)
    follow = robot.measure(*second, channel)
    if follow["measure_result"] == "near":
        _deadline(robot)
        return robot.clear(*second, channel)["clear_result"] == "success"
    if follow["measure_result"] != "direction":
        raise RuntimeError("guaranteed-signal second station returned no_signal; inspect rule/model mismatch")
    poly = constrain(poly, second, follow["svd_deg"])
    if not poly:
        raise RuntimeError("empty conservative localization polygon")
    xs = [p[0] * u[0] + p[1] * u[1] for p in poly]
    ys = [p[0] * v[0] + p[1] * v[1] for p in poly]
    xmin, xmax, ymin, ymax = min(xs), max(xs), min(ys), max(ys)
    nx, ny = max(1, math.ceil((xmax - xmin) / grid_step)), max(1, math.ceil((ymax - ymin) / grid_step))
    # Cell centres cover the entire rectangle, including its boundary.
    rows = []
    for j in range(ny):
        y = ymin + (j + 0.5) * (ymax - ymin) / ny
        indices = range(nx) if j % 2 == 0 else reversed(range(nx))
        for i in indices:
            x = xmin + (i + 0.5) * (xmax - xmin) / nx
            rows.append((x * u[0] + y * v[0], x * u[1] + y * v[1]))
    if math.dist(robot.position, rows[-1]) < math.dist(robot.position, rows[0]):
        rows.reverse()
    log(dict(kind="localization", channel=channel, polygon=[list(p) for p in poly],
             clear_candidates=len(rows), grid_step_m=grid_step,
             guaranteed_cover_distance_m=grid_step / math.sqrt(2)))
    for p in rows:
        _deadline(robot)
        if robot.clear(*p, channel)["clear_result"] == "success":
            return True
    raise RuntimeError("exhausted a proven covering rectangle without clearing the target")


def run(robot, log=None, reverse=False, grid_step=20):
    if not 0 < grid_step <= 20:
        raise ValueError("baseline grid_step must be in (0,20]")
    log = log or (lambda row: None)
    no_signal = {c: [] for c in range(1, 21)}
    for station in coverage_stations(reverse):
        found = []
        for channel in range(1, 21):
            if channel in robot.cleared_channels:
                continue
            _deadline(robot)
            reading = robot.measure(*station, channel)
            if reading["measure_result"] == "no_signal":
                no_signal[channel].append(list(station))
            else:
                found.append((channel, reading))
        for channel, reading in found:
            if not locate_and_clear(robot, channel, station, reading, log, grid_step):
                raise RuntimeError("near reading did not lead to a successful clear")
        if len(robot.cleared_channels) == 16:
            result = dict(reason="known_target_upper_bound", cleared_count=16)
            log(dict(kind="stop", **result))
            return result
    absent = [c for c in range(1, 21) if c not in robot.cleared_channels]
    if not all(len(no_signal[c]) == 9 for c in absent):
        raise RuntimeError("incomplete per-channel coverage evidence")
    result = dict(reason="per_channel_continuous_coverage", cleared_count=len(robot.cleared_channels),
                  absent_channels=absent, no_signal_stations={str(c): no_signal[c] for c in absent},
                  domain_enclosure=[-1800, 1800], maximum_distance_to_station_m=600 * math.sqrt(2))
    log(dict(kind="stop", **result))
    return result
