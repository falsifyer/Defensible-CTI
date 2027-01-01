"""Reproduce the numeric projection without exporting message text."""
import hashlib, re, sys, zipfile, math
from pathlib import Path
src = Path(sys.argv[1])
digest = lambda x: hashlib.sha256(x).hexdigest()
if digest(src.read_bytes()) != '1587ea43e58e82b14ff1f5425c88e17f8496bfcdb67a583dbff9eefaf9963ce3':
    raise ValueError("archive revision mismatch")
rows = zipfile.ZipFile(src).read('SMSSpamCollection').decode().splitlines()
groups = {}
for row in rows:
    label, text = row.split('\t',1)
    key = re.sub(r'\d+', '#', ' '.join(text.casefold().split()))
    groups.setdefault(key, []).append((label,text))
out = []
for key, group in sorted(groups.items()):
    if len(set(y for y,_ in group)) != 1:
        continue
    label, text = group[0]
    split = int(digest(('DCTI-v6|'+key).encode()),16)%10
    x = [len(text), len(text.split()), sum(c.isdigit() for c in text),
         sum(c.isupper() for c in text), text.count('!'), text.count('?'),
         len(re.findall(r'[£$€]',text)), len(re.findall(r'https?://|www\.',text,re.I))]
    out.append(' '.join([str(split),str(int(label=='spam'))]+[str(n) for n in x]))
Path('features.txt').write_text('\n'.join(sorted(out))+'\n')
print(len(rows), len(groups), len(out))
