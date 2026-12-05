from pathlib import Path
import pandas as pd
import numpy as np
import json, re, hashlib

ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/"data/raw"; OUT=ROOT/"data/processed"; REPORT=ROOT/"reports"
OUT.mkdir(parents=True,exist_ok=True); REPORT.mkdir(parents=True,exist_ok=True)
SRC="REAL_PUBLIC"

def clean_columns(df):
    df=df.copy()
    df.columns=[re.sub(r"\s+"," ",str(c).replace("\u200b","").replace("\n"," ")).strip() for c in df.columns]
    return df

def isin_norm(s):
    return s.astype("string").str.upper().str.replace(r"[^A-Z0-9]","",regex=True)

def main():
    inventory=[]; quality=[]; mappings=[]
    # Yield workbook: first row containing Year/Month and maturity headers defines the table.
    p=next((RAW/"market").glob("*.xlsx"))
    raw=pd.read_excel(p,header=None)
    hdr=None
    for i,row in raw.iterrows():
        vals=[str(x).strip() for x in row.tolist()]
        if any("Year/Month" in x for x in vals) and any("Term to maturity" in x for x in vals):
            hdr=i+1; break
    if hdr is None: raise ValueError("Could not identify yield workbook header row")
    tab=pd.read_excel(p,header=hdr)
    tab=clean_columns(tab)
    datecol=tab.columns[1]
    termcol=tab.columns[2]
    rows=[]
    for _,r in tab.iterrows():
        period=pd.to_datetime(r[datecol],format="%b-%Y",errors="coerce")
        if pd.isna(period): continue
        for c in tab.columns:
            m=re.fullmatch(r"(\d+)\s+Years?",str(c).strip())
            if not m: continue
            val=pd.to_numeric(r[c],errors="coerce")
            if pd.notna(val):
                rows.append({"observation_date":period.date().isoformat(),"maturity_years":int(m.group(1)),
                    "yield_pct":float(val),"yield_decimal":float(val)/100,"currency":"INR",
                    "source_type":SRC,"source_name":"RBI SGL month-end yield table","original_filename":p.name})
    rates=pd.DataFrame(rows)
    rates.to_csv(OUT/"market_rates.csv",index=False)
    inventory.append({"file":p.name,"sheet_names":pd.ExcelFile(p).sheet_names,"raw_rows":len(raw),"raw_columns":len(raw.columns),"columns":list(tab.columns),"processed_rows":len(rates),"date_min":rates.observation_date.min() if len(rates) else None,"date_max":rates.observation_date.max() if len(rates) else None,"missing":int(rates.isna().sum().sum()),"duplicates":int(rates.duplicated(["observation_date","maturity_years"]).sum()),"units":"percent per annum converted to decimal"})
    mappings.append("Yield workbook: month/year + integer maturity-year columns -> observation_date, maturity_years, yield_pct, yield_decimal. No maturity points interpolated.")

    # CARE payment disclosures: preserve observed columns and create normalized names; do not infer ratings.
    p=next((RAW/"credit").glob("*.xlsx")); care=clean_columns(pd.read_excel(p))
    rename={"Credit Rating Agency (CRA) Name":"cra_name","Issuer Name":"issuer_name","Name of the Security":"security_name","ISIN":"isin","Amount to be Paid":"amount_due","Due Date of Payment":"due_date","Amount of Payment Made":"amount_paid","Amount of Payment Failed":"amount_failed","Reasons for Failure of Payment":"failure_reason"}
    care=care.rename(columns=rename)
    care["isin"]=isin_norm(care["isin"])
    care["due_date"]=pd.to_datetime(care["due_date"],errors="coerce").dt.date.astype("string")
    for c in ["amount_due","amount_paid","amount_failed"]: care[c]=pd.to_numeric(care[c],errors="coerce")
    care["source_type"]=SRC; care["source_name"]="CARE Ratings payment disclosure"; care["original_filename"]=p.name
    care.to_csv(OUT/"credit_disclosures.csv",index=False)
    inventory.append({"file":p.name,"sheet_names":pd.ExcelFile(p).sheet_names,"raw_rows":len(care),"raw_columns":len(care.columns)-3,"columns":list(care.columns),"processed_rows":len(care),"date_min":care.due_date.min(),"date_max":care.due_date.max(),"missing":int(care.isna().sum().sum()),"duplicates":int(care.duplicated().sum()),"note":"Payment disclosures only; no rating history inferred."})
    mappings.append("CARE disclosure: observed issuer/security/ISIN/payment fields retained; payment dates and amounts normalized. No ratings inferred.")

    # NSE WDM security master.
    p=next((RAW/"bonds").glob("wdmlist*.csv")); bonds=clean_columns(pd.read_csv(p,encoding_errors="replace"))
    original=list(bonds.columns)
    bonds=bonds.rename(columns={"ISIN NO.":"isin","SECURITY":"security_id","ISSUE_NAME":"issue_name","ISSUE_DESC":"security_description","ISSUE_DATE":"issue_date","MAT_DATE":"maturity_date","Last IP Dt":"last_interest_date","Next IP Dt":"next_interest_date","Cpn Freq":"coupon_frequency","Last Traded Date":"last_traded_date","Last Traded Price (in Rs.)":"last_traded_price_inr","SECTYPE":"security_type","STATUS":"status"})
    bonds["isin"]=isin_norm(bonds["isin"])
    for c in ["issue_date","maturity_date","last_interest_date","next_interest_date","last_traded_date"]:
        if c in bonds: bonds[c]=pd.to_datetime(bonds[c],errors="coerce").dt.date.astype("string")
    bonds["last_traded_price_inr"]=pd.to_numeric(bonds.get("last_traded_price_inr"),errors="coerce")
    bonds["coupon_rate_pct"]=pd.to_numeric(bonds["issue_name"].astype(str).str.extract(r"(\d+(?:\.\d+)?)\s*%")[0],errors="coerce")
    bonds["source_type"]=SRC; bonds["source_name"]="NSE WDM security master"; bonds["original_filename"]=p.name
    bonds.to_csv(OUT/"bond_master.csv",index=False)
    inventory.append({"file":p.name,"raw_rows":len(bonds),"raw_columns":len(original),"columns":original,"processed_rows":len(bonds),"date_min":bonds.maturity_date.min(),"date_max":bonds.maturity_date.max(),"missing":int(bonds.isna().sum().sum()),"duplicates":int(bonds.duplicated("isin").sum()),"note":"Coupon parsed from issue name only where a percent expression exists."})
    mappings.append("NSE WDM: ISIN normalized; dates parsed; last traded price retained in INR; coupon rate parsed only where explicit percent is present in issue name.")

    # Primary issuance repository; not secondary trades.
    p=next((RAW/"transactions").glob("*.csv")); primary=clean_columns(pd.read_csv(p,encoding_errors="replace"))
    original=list(primary.columns)
    primary=primary.rename(columns={"ISIN":"isin","TEMPORARY ISIN":"temporary_isin","ISSUER NAME":"issuer_name","ISSUE DESCRIPTION":"issue_description","ISSUE TYPE":"issue_type","ISSUE SIZE (₹ Crores)":"issue_size_inr_crore","ISSUE PRICE (In ₹)":"issue_price_inr","ISSUE/ALLOTMENT DATE":"issue_date","MATURITY DATE":"maturity_date","COUPON (%)":"coupon_pct","MODE OF ISSUE":"mode_of_issue","CREDIT RATING DETAIL":"credit_rating_detail"})
    # account for normalized source column whitespace
    primary=primary.rename(columns={c:c.strip() for c in primary.columns})
    primary["isin"]=isin_norm(primary["isin"])
    for c in ["issue_date","maturity_date"]:
        if c in primary: primary[c]=pd.to_datetime(primary[c],errors="coerce").dt.date.astype("string")
    for c in ["issue_size_inr_crore","issue_price_inr","coupon_pct"]:
        if c in primary: primary[c]=pd.to_numeric(primary[c].astype(str).str.replace(",","",regex=False),errors="coerce")
    primary["source_type"]=SRC; primary["source_name"]="MarketWatch primary trade repository"; primary["original_filename"]=p.name; primary["market_segment"]="PRIMARY_ISSUANCE"
    primary.to_csv(OUT/"primary_issuance.csv",index=False)
    inventory.append({"file":p.name,"raw_rows":len(primary),"raw_columns":len(original),"columns":original,"processed_rows":len(primary),"date_min":primary.issue_date.min(),"date_max":primary.issue_date.max(),"missing":int(primary.isna().sum().sum()),"duplicates":int(primary.duplicated().sum()),"note":"Primary issuance records, not secondary-market trades."})
    mappings.append("Primary repository: issuance price, issue size, coupon, maturity and rating detail preserved; market_segment=PRIMARY_ISSUANCE, never labelled secondary trade.")

    # Additional debt-list source retained separately, no unverified merge.
    p=next((RAW/"bonds").glob("debt-*.csv")); debt=clean_columns(pd.read_csv(p,encoding_errors="replace"))
    debt=debt.rename(columns={"COMPANY NAME":"issuer_name","ISIN":"isin","FACE VALUE":"face_value_inr","TOTAL NO OF BONDS":"total_bonds","LISTING DATE":"listing_date","MATURITY DATE":"maturity_date","NEXT INTEREST PAYMENT DATE":"next_interest_payment_date","CREDIT RATING":"credit_rating","COUPON RATE":"coupon_rate","ADMISSION STATUS":"admission_status","TRADING STATUS":"trading_status","SUSPENSION DATE":"suspension_date","CREDIT RATING AGENCY":"credit_rating_agency"})
    debt["isin"]=isin_norm(debt["isin"])
    debt["source_type"]=SRC; debt["source_name"]="Uploaded debt list"; debt["original_filename"]=p.name
    debt.to_csv(OUT/"debt_list.csv",index=False)
    inventory.append({"file":p.name,"raw_rows":len(debt),"raw_columns":13,"columns":list(debt.columns),"processed_rows":len(debt),"missing":int(debt.isna().sum().sum()),"duplicates":int(debt.duplicated("isin").sum()),"note":"Additional uploaded debt list; kept separate pending field/date semantics validation."})

    (REPORT/"dataset_inventory.md").write_text("# Dataset inventory\n\n| Source | Rows | Columns | Notes |\n|---|---:|---:|---|\n"+ "\n".join(f"| {x['file']} | {x['processed_rows']} | {len(x.get('columns',[]))} | {x.get('note',x.get('units',''))} |" for x in inventory)+"\n\nCounts reflect the uploaded files at preprocessing time; dates and column mappings are recorded below.\n")
    (REPORT/"data_quality_report.md").write_text("# Data quality report\n\n"+ "\n".join(f"## {x['file']}\n- Rows: {x['processed_rows']}; columns: {len(x.get('columns',[]))}\n- Missing cells after normalization: {x['missing']}\n- Duplicate keys/rows: {x['duplicates']}\n- Date coverage: {x.get('date_min','not available')} to {x.get('date_max','not available')}\n- Note: {x.get('note','')}\n" for x in inventory))
    (REPORT/"dataset_integration_report.md").write_text("# Dataset integration report\n\n"+ "\n".join("- "+x for x in mappings)+"\n\nAll records carry source_type=REAL_PUBLIC, source name and original filename. Primary issuance is not secondary-market trading. No unsupported joins or yield interpolation are performed.\n")
    (REPORT/"dataset_inventory.json").write_text(json.dumps(inventory,indent=2,default=str))
    print(json.dumps([{"file":x["file"],"rows":x["processed_rows"],"cols":len(x.get("columns",[])),"missing":x["missing"],"duplicates":x["duplicates"]} for x in inventory],indent=2))
if __name__=="__main__": main()
