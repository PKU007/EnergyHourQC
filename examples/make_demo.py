"""Create synthetic hourly CSVs; never overwrite existing files."""
import csv
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

out = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
out.mkdir(parents=True, exist_ok=True)
start = datetime(2025, 1, 1)
rows = [( (start + timedelta(hours=i)).isoformat(timespec='minutes'),
          round(50 + 20*math.sin(i*2*math.pi/24), 4), 60.0) for i in range(8760)]
bad = rows.copy()
bad.pop(100)
bad.insert(200, bad[199])
bad[300] = (bad[300][0], -5, 60)
for name, data in [('clean.csv', rows), ('defective.csv', bad)]:
    with (out/name).open('x', newline='', encoding='utf-8') as f:
        w=csv.writer(f)
        w.writerow(['timestamp','wind_mw','load_mw'])
        w.writerows(data)
