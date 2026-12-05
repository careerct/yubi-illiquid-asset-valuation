import sys,time,statistics,platform,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from src.backend.services.state import bootstrap,model
bootstrap(); df=bootstrap()
if model.pipeline is None:
 raise SystemExit("No trained model. Load at least 60 observations from one source type and train first.")
row=df.iloc[-1].to_dict(); samples=[]
source_type=model.metrics.get("trained_source_type","UNKNOWN")
for _ in range(250):
 t=time.perf_counter(); model.predict(row); samples.append((time.perf_counter()-t)*1000)
samples.sort()
report={"environment":{"os":platform.platform(),"python":platform.python_version(),"logical_cpu_count":os.cpu_count()},
 "dataset":{"records":len(df),"source_type":source_type,"train_records":model.metrics.get('train_records'),"calibration_records":model.metrics.get('calibration_records'),"test_records":model.metrics.get('test_records')},
 "inference_benchmark":{"calls":len(samples),"p50_ms":statistics.median(samples),"p95_ms":samples[int(.95*(len(samples)-1))],"p99_ms":samples[int(.99*(len(samples)-1))]},
 "model_metrics":model.metrics,"note":"Local in-process inference only; not end-to-end API or concurrent throughput benchmark. Memory and CPU utilization were not sampled."}
Path('reports/benchmark_report.json').write_text(json.dumps(report,indent=2)); print(json.dumps(report,indent=2))
