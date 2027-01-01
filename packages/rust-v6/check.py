import json, hashlib, math
from pathlib import Path
def check(ok):
    if not ok: raise ValueError('V6 regression')
check(hashlib.sha256(Path('features.txt').read_bytes()).hexdigest()=='30094a8240122a7087883871a41864eacc940a897aa2b9dac3ff7088615fc86c')
data=json.loads(Path('predictions.json').read_text())
rows=data['rows']
check(data['sizes']==[3107,1042,988] and len(rows)==988)
check([x[0] for x in rows]==[int(s.split()[1]) for s in Path('features.txt').read_text().splitlines() if int(s.split()[0])>=8])
for j,(matrix,loss) in enumerate([([0,0,119,869],.10595517),([104,10,15,859],.02133802),([100,9,19,860],.02142136),([110,29,9,840],.03478514),([100,18,19,851],.02802377)],1):
    check(all(0<=r[j]<=1 for r in rows))
    cm=[sum(r[0]==y and (r[j]>=.5)==p for r in rows) for y,p in [(1,1),(0,1),(1,0),(0,0)]]
    score=sum((r[j]-r[0])**2 for r in rows)/len(rows)
    check(matrix==cm and abs(loss-score)<1e-7)
    print(j,cm,round(score,8))
