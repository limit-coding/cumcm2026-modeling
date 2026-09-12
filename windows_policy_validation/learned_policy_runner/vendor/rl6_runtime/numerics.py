"""Conservative rollback for failed coverage set operations.

No coordinates are rounded and no unverified region is removed. Losing an
incremental coverage certificate can cost extra travel; it cannot certify an
unobserved region. The complete ring's vertex certificate remains available.
"""
from shapely.errors import GEOSException
from geometry4 import Certificate


class ConservativeCertificate(Certificate):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.numerical_failures=0
        self.last_update_rejected=False
        self.last_error=None

    def add(self,q):
        points,disks,remaining=self.points.copy(),self.disks.copy(),self.remaining
        self.last_update_rejected=False;self.last_error=None
        try:
            super().add(q)
        except GEOSException as exc:
            self.points,self.disks,self.remaining=points,disks,remaining
            self.numerical_failures+=1
            self.last_update_rejected=True;self.last_error=repr(exc)
            return False
        return True
