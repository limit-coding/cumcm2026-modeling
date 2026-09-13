import math
from jammer_sim.engine import Session

class DirectionalSession(Session):
    def __init__(self,scenario,directions,**kwargs):
        super().__init__(scenario,**kwargs);self.directions=directions

    def _execute(self,path,data):
        target=None
        if path=='/measure':
            ch=data['channel'];target=self._targets.get(ch)
            ang=self.directions.get(ch)
            if target is not None and ang is not None:
                dx=data['position']['x']-target.x;dy=data['position']['y']-target.y
                # Closed half-plane; exact zero-distance is inside every half-plane.
                dot=math.cos(ang)*dx+math.sin(ang)*dy
                if dot < -1e-10:self._targets.pop(ch)
                else:target=None
            else:target=None
        try:return super()._execute(path,data)
        finally:
            if target is not None:self._targets[target.channel]=target
