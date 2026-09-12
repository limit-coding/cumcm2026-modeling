"""Re-execute existing independent Q4 geometry and physical-rule checks."""
import bootstrap_research
from bootstrap_research import HERE
import verify4

if __name__=='__main__':
    # Redirect only this verifier's output; leave historical results untouched.
    verify4.ROOT=HERE/'rules_audit'
    (verify4.ROOT/'results').mkdir(parents=True,exist_ok=True)
    verify4.verify()
