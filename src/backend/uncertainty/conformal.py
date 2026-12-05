import math
import numpy as np

class SplitConformalRegressor:
    """Split conformal intervals from absolute calibration residuals.
    Finite-sample rank k=ceil((n+1)*(1-alpha)); k>n yields an infinite radius.
    Exchangeability is required for the usual marginal coverage statement.
    """
    def __init__(self): self.scores=np.array([],dtype=float); self.n=0
    def calibrate(self, y_true, y_pred):
        y=np.asarray(y_true,dtype=float); p=np.asarray(y_pred,dtype=float)
        if len(y)==0 or len(y)!=len(p): raise ValueError("Calibration arrays must be non-empty and equal length")
        if not np.isfinite(y).all() or not np.isfinite(p).all(): raise ValueError("Calibration values must be finite")
        self.scores=np.sort(np.abs(y-p)); self.n=len(self.scores); return self
    def quantile(self, alpha: float):
        if not 0 < alpha < 1: raise ValueError("alpha must be between 0 and 1")
        if self.n==0: raise ValueError("Calibrator has no calibration scores")
        k=math.ceil((self.n+1)*(1-alpha))
        return float("inf") if k>self.n else float(self.scores[k-1])
    def interval(self, prediction: float, alpha: float):
        q=self.quantile(alpha)
        return (float(prediction-q), float(prediction+q))
    def metrics(self, y_true, predictions, alpha=.1):
        lo=[]; hi=[]
        for p in predictions:
            a,b=self.interval(float(p),alpha); lo.append(a); hi.append(b)
        y=np.asarray(y_true,dtype=float); lo=np.asarray(lo); hi=np.asarray(hi)
        return {"nominal_coverage":1-alpha,"empirical_coverage":float(np.mean((y>=lo)&(y<=hi))),
                "mean_interval_width":float(np.mean(hi-lo)),"median_interval_width":float(np.median(hi-lo))}
