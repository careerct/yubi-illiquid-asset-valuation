"""Prints documented public data sources. It does not claim downloads occurred.
Use the dashboard upload flow to ingest files exported from these portals.
"""
import json
sources=[
 {"name":"NSE debt reports","url":"https://www.nseindia.com/all-reports-debt","category":"Daily/monthly debt reports, CBM security-wise trades","access":"Public report catalogue; individual files and schemas vary"},
 {"name":"SEBI corporate bond archives","url":"https://www.sebi.gov.in/debt/corpbondsarchives.html","category":"Corporate bond trades, including OTC and exchange-reported data","access":"Public archive page; historical formats vary"},
 {"name":"RBI DBIE","url":"https://data.rbi.org.in/DBIE/","category":"Government securities yields and financial market statistics","access":"Public statistical portal; Excel/PDF exports may require manual selection"},
 {"name":"BSE debt market","url":"https://www.bseindia.com/markets/debt/debt_search.aspx","category":"Debt market securities and historical information","access":"Public portal; access/download availability varies"}]
Path='reports/dataset_inventory.md'
with open(Path,'w') as f:
 f.write('# Dataset inventory\n\nNo external market file is bundled or represented as downloaded by this script.\n\n')
 for s in sources: f.write(f"## {s['name']}\n- URL: {s['url']}\n- Data: {s['category']}\n- Status: {s['access']}\n\n")
print(json.dumps(sources,indent=2))
