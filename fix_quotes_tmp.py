p = 'out/corrected_qnns/paper.tex'
t = open(p, encoding='utf-8').read()
t = t.replace(chr(92) + chr(34), chr(34))
out = []
open_q = True
count = 0
for ch in t:
    if ch == chr(34):
        count += 1
        out.append('``' if open_q else "''")
        open_q = not open_q
    else:
        out.append(ch)
open(p, 'w', encoding='utf-8').write(''.join(out))
print('replaced', count, 'double-quote characters')
