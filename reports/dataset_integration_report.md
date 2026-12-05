# Dataset integration report

- Yield workbook: month/year + integer maturity-year columns -> observation_date, maturity_years, yield_pct, yield_decimal. No maturity points interpolated.
- CARE disclosure: observed issuer/security/ISIN/payment fields retained; payment dates and amounts normalized. No ratings inferred.
- NSE WDM: ISIN normalized; dates parsed; last traded price retained in INR; coupon rate parsed only where explicit percent is present in issue name.
- Primary repository: issuance price, issue size, coupon, maturity and rating detail preserved; market_segment=PRIMARY_ISSUANCE, never labelled secondary trade.

All records carry source_type=REAL_PUBLIC, source name and original filename. Primary issuance is not secondary-market trading. No unsupported joins or yield interpolation are performed.
