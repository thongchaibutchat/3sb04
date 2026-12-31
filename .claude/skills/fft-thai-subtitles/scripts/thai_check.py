#!/usr/bin/env python3
"""thai_check.py subs.tsv [--names names.txt] [--max-line 22] [--cps 15]
TSV: start<TAB>end<TAB>text  (use \\N or | for a manual line break). Exit 1 if problems found."""
import re, sys, unicodedata
args = sys.argv[1:]; path = args[0]
opt = lambda k, d: type(d)(args[args.index(k) + 1]) if k in args else d
MAXL, CPS = opt('--max-line', 22), opt('--cps', 15.0)
names = [l.strip() for l in open(opt('--names', ''), encoding='utf-8')] if '--names' in args else []
CONS = set(chr(c) for c in range(0x0E01, 0x0E2F))              # ก-ฮ
ABOVE_BELOW = set('\u0E31\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A\u0E47')  # สระบน/ล่าง + ไม้ไต่คู้
TONES = set('\u0E48\u0E49\u0E4A\u0E4B\u0E4C\u0E4D\u0E4E')       # วรรณยุกต์ การันต์ นิคหิต
def base_len(s):  # visible width: skip combining marks
    return sum(1 for ch in s if ch not in ABOVE_BELOW and ch not in TONES)
probs, prev_end = [], -1
for n, line in enumerate(open(path, encoding='utf-8-sig'), 1):
    if not line.strip() or line.startswith('#'): continue
    try: st, en, txt = line.rstrip('\n').split('\t', 2); st, en = float(st), float(en)
    except ValueError: probs.append(f"บรรทัด {n}: รูปแบบผิด ต้องเป็น start<TAB>end<TAB>text"); continue
    txt = unicodedata.normalize('NFC', txt); P = lambda m: probs.append(f"บรรทัด {n} [{st:.2f}]: {m} — {txt}")
    if en <= st: P("เวลาจบ <= เวลาเริ่ม")
    if st < prev_end - 0.01: P("เวลาซ้อนกับซับก่อนหน้า")
    prev_end = en
    if en - st < 0.8: P(f"แสดงสั้นเกิน ({en-st:.2f} วิ)")
    lines = re.split(r'\\N|\|', txt)
    if len(lines) > 2: P("เกิน 2 บรรทัด")
    for l in lines:
        if base_len(l) > MAXL: P(f"บรรทัดยาว {base_len(l)} ตัว (> {MAXL})")
    cps = base_len(txt.replace('\\N', '').replace('|', '')) / max(en - st, 0.01)
    if cps > CPS: P(f"อ่านไม่ทัน {cps:.1f} ตัว/วิ (> {CPS})")
    if '  ' in txt or txt != txt.strip(): P("เว้นวรรคเกิน/ช่องว่างหัวท้าย")
    for i, ch in enumerate(txt):
        p = txt[i - 1] if i else ''
        if ch in ABOVE_BELOW and p not in CONS: P(f"สระบน/ล่าง '{ch}' ไม่มีพยัญชนะนำ (ตำแหน่ง {i})")
        if ch in TONES and not (p in CONS or p in ABOVE_BELOW): P(f"วรรณยุกต์/เครื่องหมาย '{ch}' ลอย (ตำแหน่ง {i})")
        if ch in TONES and p in TONES: P(f"วรรณยุกต์ซ้อน (ตำแหน่ง {i})")
        if ch == p and ch in 'ะาำเแโใไ': P(f"สระ '{ch}' ซ้ำ (ตำแหน่ง {i})")
    if re.search(r'[A-Za-z]{4,}|[\u0400-\u04FF\u4E00-\u9FFF\u0600-\u06FF]', txt): P("มีภาษาอื่นปน — อาจเป็นคำหลอนจาก Whisper ตรวจด้วยหู")
    for nm in names:
        if nm and nm not in txt and nm[:-1] in txt: P(f"อาจสะกดชื่อ '{nm}' ผิด")
print('\n'.join(probs) if probs else 'ผ่าน: ไม่พบปัญหาอักขระ/จังหวะ (ยังต้องฟังเทียบความหมายเอง)')
sys.exit(1 if probs else 0)
