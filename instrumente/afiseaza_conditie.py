import sys, xml.etree.ElementTree as ET
f, wd, wm, mat, th, mt, noz, cond = sys.argv[1:9]
t=ET.parse(f).getroot()
for fl in t.find('WorkpieceData'):
  for w in fl:
    if w.get('Value')!=wd: continue
    for m in w:
      if m.get('Value')!=wm: continue
      for p in m:
        if p.get('Value')!=mat: continue
        for T in p:
          if T.get('Value')!=th: continue
          for M in T:
            if M.get('Value')!=mt: continue
            for N in M:
              if N.get('Value')!=noz: continue
              for C in N:
                if C.get('Value')!=cond: continue
                print(ET.tostring(C,encoding='unicode'))
