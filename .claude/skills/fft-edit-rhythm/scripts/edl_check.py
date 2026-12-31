#!/usr/bin/env python3
"""edl_check.py edl.csv [--max-shot 6]
EDL CSV columns: src,in,out (seconds) [,note]. Reports reused source ranges, long shots, total length."""
import csv, sys
path = sys.argv[1]; mx = float(sys.argv[sys.argv.index('--max-shot') + 1]) if '--max-shot' in sys.argv else 6.0
rows = [r for r in csv.DictReader(open(path, encoding='utf-8-sig'))]
total, by, issues = 0.0, {}, []
for n, r in enumerate(rows, 1):
    a, b = float(r['in']), float(r['out']); d = b - a; total += d
    if d <= 0: issues.append(f"แถว {n}: out <= in")
    if d > mx and 'long-ok' not in (r.get('note') or ''): issues.append(f"แถว {n}: ช็อตยาว {d:.1f} วิ (> {mx}) {r['src']}")
    for m, (a2, b2) in by.get(r['src'], []):
        ov = min(b, b2) - max(a, a2)
        if ov > 0.2 and 'callback' not in (r.get('note') or ''):
            issues.append(f"แถว {n} ใช้ช่วงเดียวกับแถว {m} ซ้ำ {ov:.1f} วิ ({r['src']})")
    by.setdefault(r['src'], []).append((n, (a, b)))
print(f"ช็อต {len(rows)} · ยาวรวม {total:.1f} วิ · ต้นฉบับ {len(by)} ไฟล์ · เฉลี่ย {total/max(len(rows),1):.1f} วิ/ช็อต")
print('\n'.join(issues) if issues else 'ไม่พบช็อตซ้ำหรือช็อตยาวเกินเกณฑ์')
sys.exit(1 if issues else 0)
