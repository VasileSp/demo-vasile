import sys, glob, xml.etree.ElementTree as ET, collections, os
for f in sorted(glob.glob('**/*Metric*.xml', recursive=True)):
    t = ET.parse(f).getroot()
    m = t.find('DataInfo/Machine')
    vals = collections.defaultdict(set)
    cuts=set(); hdr=set()
    for e in t.iter():
        v=e.get('Value')
        if v is not None and e.tag in ('Fluid','WireDiameter','WireMaterial','WorkpieceMaterial','Thickness','MachiningType','NozzlePosition','Condition'):
            vals[e.tag].add(v)
        if e.tag=='CutDataTable':
            for c in e: cuts.add(c.tag)
    print('==',f,'|',m.get('Name'),'| ctrl',m.get('Control'))
    for k in ('Fluid','WireDiameter','WireMaterial','WorkpieceMaterial','MachiningType','NozzlePosition','Condition'):
        print('  ',k,sorted(vals[k])[:20])
    th=sorted(vals['Thickness'],key=float); print('   Thickness',th[:3],'..',th[-3:],len(th))
    print('   passes',sorted(cuts))
