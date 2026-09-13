import math

def safe_bounds(total):
    alpha=math.pi/(total-1)
    # Cover a superset of the polygonal annulus: radius from 999.6 to R.
    R=1800.000001/math.cos(math.pi/128)+.001
    intervals=[]
    for r in (999.6,R):
        delta=math.sqrt(999.6**2-(r*math.sin(alpha))**2)
        intervals.append((r*math.cos(alpha)-delta,r*math.cos(alpha)+delta))
    return max(a for a,b in intervals)+1.,min(b for a,b in intervals)-1.
