"""Numerical checks for the detector-count lemma; the proof is analytic."""
from pathlib import Path
import json
import math
import numpy as np
from geometry import bearing_halfplanes, solve, serializable
from experiments import triangle_input


ROOT = Path(__file__).resolve().parents[1]
V = np.array([[0., 0.], [40., 0.], [20., 20 * math.sqrt(3)]])
G = V.mean(axis=0)
RHO = 40 / math.sqrt(3)


def circle_stations(count):
    j = np.arange(1, count + 1)
    theta = 2 * np.pi / (j + 1)
    stations = G + 1400 * np.column_stack((np.cos(theta), np.sin(theta)))
    bearings = (np.rad2deg(theta) + 180) % 360
    return stations, bearings


def vertex_error(actual, expected):
    distance = np.linalg.norm(actual[:, None] - expected[None, :], axis=2)
    return float(max(distance.min(axis=0).max(), distance.min(axis=1).max()))


def main():
    base = triangle_input()
    records = []
    for n in (3, 4, 10, 100, 1000):
        added, directions = circle_stations(n - 3)
        for rounded in (False, True):
            angles = np.round(directions, 2) % 360 if rounded else directions
            stations = np.vstack((base['stations'], added))
            bearings = np.r_[base['bearings_deg'], angles]
            assert len(np.unique(stations, axis=0)) == n
            ranges = np.linalg.norm(stations - G, axis=1)
            assert ranges.min() > 5 and ranges.max() < 1500
            A, b = bearing_halfplanes(added, angles)
            slack = float(np.min(b[:, None] - A @ V.T)) if len(added) else None
            assert slack is None or slack > 0
            answer = solve(stations, bearings)
            error = vertex_error(answer['vertices'], V)
            assert len(answer['vertices']) == 3 and error < 1e-7
            assert abs(answer['diameter_m'] - 40) < 1e-7
            assert abs(answer['mec_radius_m'] - RHO) < 1e-7
            records.append(dict(n=n, rounded_to_2_decimals=rounded,
                                vertex_error_m=error, added_min_slack_m=slack,
                                diameter_m=answer['diameter_m'],
                                mec_radius_m=answer['mec_radius_m']))

    # An alternative construction retains the report's 1200 m receiver radius.
    t = np.linspace(1, 100, 100)
    extra = np.column_stack((-1000 - t, np.zeros_like(t)))
    alternative = solve(np.vstack((base['stations'], extra)),
                        np.r_[base['bearings_deg'], np.ones(len(t))])
    assert vertex_error(alternative['vertices'], V) < 1e-7
    assert np.linalg.norm(extra - G, axis=1).max() < 1200

    # Perturbed triangles are realized by legal 2-degree wedges, using L=1300.
    rng = np.random.default_rng(20260910)
    added, directions = circle_stations(17)
    gaps, errors = [], []
    for _ in range(200):
        theta = rng.uniform(0, 2 * np.pi, 3)
        shift = rng.uniform(0, 1, 3)[:, None] * np.column_stack((np.cos(theta), np.sin(theta)))
        vertices = V + shift
        edges = np.roll(vertices, -1, axis=0) - vertices
        unit = edges / np.linalg.norm(edges, axis=1)[:, None]
        stations = vertices - 1300 * unit
        angles = (np.rad2deg(np.arctan2(unit[:, 1], unit[:, 0])) + 1) % 360
        all_stations = np.vstack((stations, added))
        all_angles = np.r_[angles, directions]
        A, b = bearing_halfplanes(all_stations, all_angles)
        assert np.max(A @ vertices.T - b[:, None]) < 1e-8
        assert np.max(A @ G - b) < 0
        ranges = np.linalg.norm(all_stations - G, axis=1)
        assert ranges.min() > 5 and ranges.max() < 1500
        result = solve(all_stations, all_angles)
        error = vertex_error(result['vertices'], vertices)
        assert len(result['vertices']) == 3 and error < 1e-7
        gap = result['mec_radius_m'] - result['diameter_m'] / 2
        delta = float(np.linalg.norm(shift, axis=1).max())
        assert gap >= RHO - 20 - 2 * delta - 1e-7
        gaps.append(gap)
        errors.append(error)

    output = dict(
        constants=dict(rho_m=RHO, gap_m=RHO - 20,
                       base_range_m=float(np.linalg.norm(base['stations'][0] - G)),
                       r_lower_m=RHO / math.sin(math.radians(1)),
                       r_lower_rounded_m=RHO / math.sin(math.radians(.995)),
                       half_angle_at_1400_deg=math.degrees(math.asin(RHO / 1400)),
                       half_angle_delta1_deg=math.degrees(math.asin((RHO + 1) / 1400)),
                       hausdorff_threshold_m=(RHO - 20) / 2),
        count_checks=records,
        receiver_1200_check=dict(n=103, vertex_error_m=vertex_error(alternative['vertices'], V)),
        perturbation_checks=dict(seed=20260910, trials=200, max_vertex_shift_m=1,
                                 min_gap_m=min(gaps), max_vertex_error_m=max(errors)),
    )
    destination = ROOT / 'results' / 'detector_count_lemma_verification.json'
    destination.write_text(json.dumps(serializable(output), ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(serializable(output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
