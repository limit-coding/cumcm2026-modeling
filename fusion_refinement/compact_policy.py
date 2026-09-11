"""Observation-only experiments on the frozen guarded fusion policy."""
import numpy as np
from scipy.optimize import minimize
from guarded_policy import GuardedFusion
from geometry3 import clear_point, next_measure, cover_disk
from routing_fusion import length


class CompactFusion(GuardedFusion):
    def __init__(self, *args, refinement='near', **kwargs):
        super().__init__(*args, **kwargs)
        self.refinement = refinement
        self.compact_accepts = 0

    def choose_plan(self, points, search_cells):
        points = list(points)
        if self.refinement in ('actual', 'both'):
            for i, ch in enumerate(sorted(self.known)):
                poly = self.known[ch]
                q = clear_point(poly, self.position)
                if q is None:
                    mode = 'center' if self.poor.get(ch, 0) or self.local_steps.get(ch, 0) >= 3 else self.config.local
                    q = next_measure(poly, self.position, mode, self.config.lateral)
                points[i] = q
        order, coords, metrics = super().choose_plan(points, search_cells)
        if self.refinement in ('near', 'both') and order[0] in search_cells:
            i = order[0]
            cell = search_cells[i]
            hull = cell.convex_hull
            if hull.geom_type != 'Polygon':
                return order, coords, metrics
            vv = np.asarray(hull.exterior.coords)[:-1] / 1000.
            start = self.position / 1000.
            nxt = None if len(order) == 1 else coords[order[1]] / 1000.
            def objective(q):
                return 1.5 * np.linalg.norm(q - start) + (0 if nxt is None else np.linalg.norm(q - nxt))
            opt = minimize(objective, coords[i] / 1000., method='SLSQP',
                           constraints=[dict(type='ineq', fun=lambda q: .9996**2 - np.sum((vv-q)**2, axis=1))],
                           options={'maxiter':60, 'ftol':1e-10})
            q = opt.x * 1000.
            if np.all(np.isfinite(q)) and cell.difference(cover_disk(q)).is_empty:
                candidate = coords.copy()
                candidate[i] = q
                # Limit the full planned route increase while shortening the
                # next trip. Every scan keeps the original coverage certificate.
                if (objective(q / 1000.) < objective(coords[i] / 1000.) - 1e-8
                        and length(self.position, candidate, order) <= 1.02 * length(self.position, coords, order)):
                    coords = candidate
                    self.compact_accepts += 1
        return order, coords, metrics

    def run(self):
        result = super().run()
        result.update(refinement=self.refinement, compact_accepts=self.compact_accepts,
                      release_variant='compact_' + self.refinement)
        return result
