"""Split conformal absolute residual intervals with finite-sample rank."""
import numpy as np


class SplitConformal:
    def __init__(self, coverage=0.9):
        if not 0 < coverage < 1:
            raise ValueError("coverage must be in (0, 1)")
        self.coverage = float(coverage)

    def fit(self, observed, predicted):
        y, p = np.asarray(observed,float), np.asarray(predicted,float)
        if y.ndim != 1 or y.shape != p.shape:
            raise ValueError("Expected equal-length vectors")
        scores = np.sort(abs(y-p)[np.isfinite(y)&np.isfinite(p)])
        rank = int(np.ceil((len(scores)+1)*self.coverage))
        if rank > len(scores):
            raise ValueError("Insufficient calibration pairs for requested finite interval coverage")
        self.radius_ = float(scores[rank-1])
        self.n_ = len(scores)
        return self

    def predict(self, predicted):
        if not hasattr(self,"radius_"):
            raise ValueError("Calibrator is not fitted")
        p = np.asarray(predicted,float)
        return np.maximum(0,p-self.radius_), p+self.radius_
