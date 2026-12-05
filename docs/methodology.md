# Methodology and assumptions

- DCF: coupon and principal cash flows discounted at benchmark yield + credit spread. Nominal periodic compounding, ACT/365 time-to-payment, frequencies 1/2/4/12. Simplified regular schedule; no accrued-interest clean-price conversion or irregular-stub convention.
- Comparable scoring: rating agreement, relative maturity proximity, coupon proximity and sector agreement. No comparable is returned as reliable without at least three filtered peers for the valuation estimate.
- ML: chronological 65% train / 17% calibration / remainder test. Candidate estimators: Linear Regression, Random Forest, Gradient Boosting. Select by calibration MAE against DCF baseline.
- Conformal: split conformal absolute residuals. Finite-sample order statistic rank `ceil((n+1)(1-alpha))`; rank beyond n returns infinite radius.
- Caveats: exchangeability is not guaranteed for financial time series; sparse data, changing regimes and synthetic-only calibration preclude claims of real-market coverage.
