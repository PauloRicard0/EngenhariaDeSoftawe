import sqlite3, time, statistics, tracemalloc
import agenda_storage as a
db=sqlite3.connect(':memory:'); db.executescript(a.SCHEMA)
db.execute("insert into agenda_meta values(1,1,'{}')")
for i in range(100):
 f=str(i); day='2026-11-30'; slot={'start':day+'T07:30','end':day+'T08:30'}
 rows=[dict(id=f+'|'+str(j),box='B',people=['P'],slots=[slot]*10,**slot) for j in range(10)]
 a.put_entry(db,f,dict(fleet=f,rows=rows,stays=[],**slot))
a.load(db)
t=[]
for _ in range(9):
 start=time.perf_counter(); a.load(db); t.append((time.perf_counter()-start)*1000)
tracemalloc.start(); state=a.load(db); print(round(statistics.median(t),2),tracemalloc.get_traced_memory()[1],len(state['entries']))
