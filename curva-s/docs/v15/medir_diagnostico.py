import statistics,time
from datetime import datetime
from box_release import OFFICE_TZ
from operational_insights import diagnostics
state={'tasks':[{'id':str(i),'fleet':str(i),'stage':'1'} for i in range(1500)],'actual':{str(i):{'status':'Encerrada','pct':90} for i in range(1500)}}
elapsed=[]
for _ in range(5):
 start=time.perf_counter(); found=diagnostics(state,datetime(2026,11,30,tzinfo=OFFICE_TZ));elapsed.append(1000*(time.perf_counter()-start))
print(len(found),round(statistics.median(elapsed),2))
