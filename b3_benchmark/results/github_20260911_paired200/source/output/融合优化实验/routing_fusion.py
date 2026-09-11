"""Open-route improvement and conservatively certified coverage neighborhoods."""
import bootstrap_fusion
import numpy as np
from scipy.optimize import minimize
from geometry3 import route_order,flexible_route,cover_disk,sectors

def coverage_cells(rotation):
    # Overlap by 1 mm instead of discarding floating-point seam slivers.
    return [c.buffer(.001) for c in sectors(rotation)]

def length(position,coords,order):
    return float(sum(np.linalg.norm(coords[j]-(position if k==0 else coords[order[k-1]])) for k,j in enumerate(order)))

def improved_order(position,points):
    if not points:return []
    n=len(points);coords=np.array(points);dist=np.linalg.norm(coords[:,None]-coords[None,:],axis=2);start=np.linalg.norm(coords-position,axis=1)
    def cost(route):return float(start[route[0]]+sum(dist[a,b] for a,b in zip(route,route[1:])))
    initial=route_order(position,points,True);choices=[initial]
    for first in np.argsort(start)[:min(4,n)]:
        route=[int(first)];left=set(range(n))-{int(first)}
        while left:
            j=min(left,key=lambda j:(dist[route[-1],j],j));route.append(j);left.remove(j)
        choices.append(route)
    best=list(initial);value=cost(best)
    for route in choices:
        current=cost(route)
        for iteration in range(6):
            changed=False
            for i in range(n-1):
                for j in range(i+1,n):
                    before=start[route[i]] if i==0 else dist[route[i-1],route[i]]
                    after=start[route[j]] if i==0 else dist[route[i-1],route[j]]
                    if j+1<n:before+=dist[route[j],route[j+1]];after+=dist[route[i],route[j+1]]
                    if after<before-1e-7:route[i:j+1]=reversed(route[i:j+1]);changed=True
            current=cost(route)
            # Best single-node relocate in an open path.
            candidate=route;candidate_cost=current
            for i in range(n):
                rest=route[:i]+route[i+1:]
                for j in range(n):
                    if i==j:continue
                    rr=rest[:j]+[route[i]]+rest[j:];v=cost(rr)
                    if v<candidate_cost-1e-7:candidate=rr;candidate_cost=v
            if candidate_cost<current-1e-7:route=candidate;changed=True
            if not changed:break
        v=cost(route)
        if v<value-1e-7:best=list(route);value=v
    assert value<=cost(initial)+1e-6
    return best

def optimize_point(q,prev,nxt,vertices):
    # Kilometre scaling keeps nonlinear constraint derivatives well-conditioned.
    vv=vertices/1000.;pp=prev/1000.;nn=None if nxt is None else nxt/1000.
    def fun(z):return np.linalg.norm(z-pp)+(0. if nn is None else np.linalg.norm(z-nn))
    def jac(z):return (z-pp)/max(np.linalg.norm(z-pp),1e-10)+(0. if nn is None else (z-nn)/max(np.linalg.norm(z-nn),1e-10))
    def cons(z):return .9996**2-np.sum((vv-z)**2,axis=1)
    def cjac(z):return 2*(vv-z)
    opt=minimize(fun,q/1000.,jac=jac,constraints=[dict(type='ineq',fun=cons,jac=cjac)],method='SLSQP',options={'maxiter':60,'ftol':1e-10})
    if not np.all(np.isfinite(opt.x)) or np.min(cons(opt.x))<-1e-9:return None
    return opt.x*1000.

def plan(position,points,search_cells,region=False,route=False):
    order,coords=flexible_route(position,points,set(search_cells),True)
    order_fn=improved_order if route else lambda p,q:route_order(p,q,True)
    # Ensure a valid starting point independently of an old radial bound.
    for i,cell in search_cells.items():
        if not cell.difference(cover_disk(coords[i])).is_empty:
            direction=np.asarray(points[i])/np.linalg.norm(points[i]);safe=np.clip(np.linalg.norm(coords[i]),1127.,1724.)*direction
            if not cell.difference(cover_disk(safe)).is_empty:safe=1300.*direction
            if not cell.difference(cover_disk(safe)).is_empty:raise RuntimeError('No certified covering point for residual sector')
            coords[i]=safe
    if not region:
        order=order_fn(position,list(coords))
        return order,coords,dict(region_accepts=0,region_rejects=0,static_saving_m=0.)
    order=order_fn(position,list(coords));initial=length(position,coords,order);accepts=rejects=0
    vertices={i:np.asarray(cell.convex_hull.exterior.coords)[:-1] for i,cell in search_cells.items() if cell.convex_hull.geom_type=='Polygon'}
    for _ in range(2):
        for k,i in enumerate(order):
            if i not in vertices:continue
            prev=position if k==0 else coords[order[k-1]];nxt=None if k==len(order)-1 else coords[order[k+1]]
            q=optimize_point(coords[i],prev,nxt,vertices[i])
            old=np.linalg.norm(coords[i]-prev)+(0 if nxt is None else np.linalg.norm(coords[i]-nxt))
            new=np.inf if q is None else np.linalg.norm(q-prev)+(0 if nxt is None else np.linalg.norm(q-nxt))
            if q is not None and new<old-1e-6 and search_cells[i].difference(cover_disk(q)).is_empty:
                coords[i]=q;accepts+=1
            else:rejects+=1
        candidate=order_fn(position,list(coords))
        if length(position,coords,candidate)<length(position,coords,order)-1e-6:order=candidate
    final=length(position,coords,order)
    assert final<=initial+1e-5
    assert all(cell.difference(cover_disk(coords[i])).is_empty for i,cell in search_cells.items())
    return order,coords,dict(region_accepts=accepts,region_rejects=rejects,static_saving_m=initial-final)
