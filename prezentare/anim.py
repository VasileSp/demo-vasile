"""Animatii si tranzitii PowerPoint scrise direct in XML (python-pptx nu le suporta).

Utilizare:
    A = Animator()
    A.add(slide, shape, "fade", trig="click"|"with"|"after", delay=0, dur=500, **param)
    A.transition(slide, "vortex", dur=1500)
    A.apply()   # inainte de prs.save
"""
from lxml import etree

NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
NS_P159 = "http://schemas.microsoft.com/office/powerpoint/2015/09/main"

DIR_SUB = {"l": 8, "r": 2, "b": 4, "t": 1}


class _Ids:
    def __init__(self):
        self.n = 2

    def __call__(self):
        self.n += 1
        return self.n


def _tgt(spid):
    return f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'


def _set_vis(ids, spid, val="visible", delay=0):
    return (f'<p:set><p:cBhvr><p:cTn id="{ids()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="{delay}"/></p:stCondLst></p:cTn>'
            f'{_tgt(spid)}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:to><p:strVal val="{val}"/></p:to></p:set>')


def _fx(ids, spid, filt, dur, trans="in", delay=None):
    st = f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst>' if delay is not None else ""
    return (f'<p:animEffect transition="{trans}" filter="{filt}"><p:cBhvr><p:cTn id="{ids()}" dur="{dur}">{st}</p:cTn>'
            f'{_tgt(spid)}</p:cBhvr></p:animEffect>')


def _val(v):
    if isinstance(v, (int, float)):
        return f'<p:fltVal val="{v}"/>'
    return f'<p:strVal val="{v}"/>'


def _anim(ids, spid, attr, v0, v1, dur, extra=""):
    return (f'<p:anim calcmode="lin" valueType="num"><p:cBhvr additive="base"><p:cTn id="{ids()}" dur="{dur}" fill="hold"{extra}/>'
            f'{_tgt(spid)}<p:attrNameLst><p:attrName>{attr}</p:attrName></p:attrNameLst></p:cBhvr>'
            f'<p:tavLst><p:tav tm="0"><p:val>{_val(v0)}</p:val></p:tav><p:tav tm="100000"><p:val>{_val(v1)}</p:val></p:tav></p:tavLst></p:anim>')


def effect_body(ids, a):
    """Returneaza (presetID, presetClass, presetSubtype, xml_comportamente)."""
    s, d, e, p = a["spid"], a["dur"], a["eff"], a["p"]
    if e == "fade":
        return 10, "entr", 0, _set_vis(ids, s) + _fx(ids, s, "fade", d)
    if e == "dissolve":
        return 9, "entr", 0, _set_vis(ids, s) + _fx(ids, s, "dissolve", d)
    if e == "wheel":
        return 21, "entr", 1, _set_vis(ids, s) + _fx(ids, s, "wheel(1)", d)
    if e == "circle":
        return 6, "entr", 32, _set_vis(ids, s) + _fx(ids, s, "circle(out)", d)
    if e == "wipe":
        dr = p.get("dir", "l")
        filt = {"l": "wipe(left)", "r": "wipe(right)", "b": "wipe(down)", "t": "wipe(up)"}[dr]
        return 22, "entr", DIR_SUB[dr], _set_vis(ids, s) + _fx(ids, s, filt, d)
    if e == "zoom":
        return 53, "entr", 16, (_set_vis(ids, s) + _anim(ids, s, "ppt_w", 0, "#ppt_w", d) + _anim(ids, s, "ppt_h", 0, "#ppt_h", d)
                                + _fx(ids, s, "fade", d))
    if e in ("growturn", "swivel"):
        r0 = -90 if e == "growturn" else -360
        return 31, "entr", 0, (_set_vis(ids, s) + _anim(ids, s, "ppt_w", 0, "#ppt_w", d) + _anim(ids, s, "ppt_h", 0, "#ppt_h", d)
                               + _anim(ids, s, "style.rotation", r0, 0, d) + _fx(ids, s, "fade", d))
    if e == "fly":
        dr = p.get("dir", "b")
        x0, y0 = "#ppt_x", "#ppt_y"
        if dr == "l": x0 = "0-#ppt_w/2"
        if dr == "r": x0 = "1+#ppt_w/2"
        if dr == "b": y0 = "1+#ppt_h/2"
        if dr == "t": y0 = "0-#ppt_h/2"
        ex = ' decel="100000"'
        return 2, "entr", DIR_SUB[dr], (_set_vis(ids, s) + _anim(ids, s, "ppt_x", x0, "#ppt_x", d, ex) + _anim(ids, s, "ppt_y", y0, "#ppt_y", d, ex))
    if e == "rise":
        ex = ' decel="100000"'
        return 42, "entr", 0, (_set_vis(ids, s) + _fx(ids, s, "fade", d) + _anim(ids, s, "ppt_x", "#ppt_x", "#ppt_x", d, ex)
                               + _anim(ids, s, "ppt_y", "#ppt_y+.1", "#ppt_y", d, ex))
    if e == "spin":  # emfaza: rotire cu 'deg' grade
        deg = p.get("deg", 360)
        return 8, "emph", 0, (f'<p:animRot by="{int(deg * 60000)}"><p:cBhvr><p:cTn id="{ids()}" dur="{d}" fill="hold"/>'
                              f'{_tgt(s)}<p:attrNameLst><p:attrName>r</p:attrName></p:attrNameLst></p:cBhvr></p:animRot>')
    if e == "pulse":
        k = int(p.get("scale", 1.12) * 100000)
        return 6, "emph", 0, (f'<p:animScale><p:cBhvr><p:cTn id="{ids()}" dur="{d // 2}" fill="hold" autoRev="1"/>{_tgt(s)}</p:cBhvr>'
                              f'<p:by x="{k}" y="{k}"/></p:animScale>')
    if e == "blink":  # intrare + iesire in bucla (pentru 'aprinderi' succesive)
        on = p.get("on", 400)
        return 10, "entr", 0, (_set_vis(ids, s) + _fx(ids, s, "fade", 150) + _fx(ids, s, "fade", 200, "out", delay=on)
                               + _set_vis(ids, s, "hidden", delay=on + 200))
    if e == "path":  # deplasare relativa (fractii din latimea/inaltimea slide-ului)
        dx, dy = p.get("dx", 0), p.get("dy", 0)
        return 0, "path", 0, (f'<p:animMotion origin="layout" path="M 0 0 L {dx} {dy} E" pathEditMode="relative" ptsTypes="AA">'
                              f'<p:cBhvr><p:cTn id="{ids()}" dur="{d}" fill="hold"/>{_tgt(s)}'
                              f'<p:attrNameLst><p:attrName>ppt_x</p:attrName><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr></p:animMotion>')
    raise ValueError(e)


TRANS_BASIC = {
    "fade": '<p:fade/>', "fadeblack": '<p:fade thruBlk="1"/>', "push": '<p:push dir="l"/>', "pushu": '<p:push dir="u"/>',
    "wipe": '<p:wipe dir="r"/>', "split": '<p:split orient="vert" dir="out"/>', "cover": '<p:cover dir="l"/>',
    "zoom": '<p:zoom/>', "circle": '<p:circle/>', "wheel": '<p:wheel spokes="4"/>', "dissolve": '<p:dissolve/>',
    "randombar": '<p:randomBar dir="vert"/>', "diamond": '<p:diamond/>', "plus": '<p:plus/>',
}
TRANS_P14 = {
    "vortex": '<p14:vortex dir="r"/>', "ripple": '<p14:ripple/>', "honeycomb": '<p14:honeycomb/>', "glitter": '<p14:glitter pattern="hexagon"/>',
    "shred": '<p14:shred/>', "switch": '<p14:switch dir="r"/>', "flip": '<p14:flip dir="r"/>', "gallery": '<p14:gallery dir="l"/>',
    "cube": '<p:cover dir="l"/>', "doors": '<p14:doors/>', "window": '<p14:window/>', "ferris": '<p14:ferris dir="l"/>',
    "conveyor": '<p14:conveyor dir="l"/>', "pan": '<p14:pan dir="u"/>', "flythrough": '<p14:flythrough/>', "prism": '<p14:prism/>',
    "warp": '<p14:warp dir="in"/>', "reveal": '<p14:reveal dir="l"/>', "vortexl": '<p14:vortex dir="l"/>', "flash": '<p14:flash/>',
}
FALLBACK = {"vortex": "fade", "ripple": "circle", "honeycomb": "dissolve", "glitter": "dissolve", "shred": "randombar",
            "switch": "push", "flip": "push", "gallery": "push", "doors": "split", "window": "split", "ferris": "push",
            "conveyor": "push", "pan": "pushu", "flythrough": "zoom", "prism": "push", "warp": "zoom", "reveal": "fadeblack",
            "vortexl": "fade", "flash": "fade", "morph": "fade", "cube": "cover"}


def transition_xml(kind, dur):
    spd = "slow" if dur >= 1000 else "med"
    if kind in TRANS_BASIC:
        return f'<p:transition xmlns:p="{NS_P}" spd="{spd}">{TRANS_BASIC[kind]}</p:transition>'
    fb = TRANS_BASIC[FALLBACK[kind]]
    if kind == "morph":
        choice = (f'<mc:Choice xmlns:p159="{NS_P159}" xmlns:p14="{NS_P14}" Requires="p159">'
                  f'<p:transition spd="slow" p14:dur="{dur}"><p159:morph option="byObject"/></p:transition></mc:Choice>')
    else:
        choice = (f'<mc:Choice xmlns:p14="{NS_P14}" Requires="p14">'
                  f'<p:transition spd="{spd}" p14:dur="{dur}">{TRANS_P14[kind]}</p:transition></mc:Choice>')
    return (f'<mc:AlternateContent xmlns:mc="{NS_MC}" xmlns:p="{NS_P}">{choice}'
            f'<mc:Fallback><p:transition spd="{spd}">{fb}</p:transition></mc:Fallback></mc:AlternateContent>')


class Animator:
    def __init__(self):
        self.anims = {}   # slide_id -> list
        self.trans = {}
        self.slides = {}

    def add(self, slide, shape, eff, trig="click", delay=0, dur=500, repeat=None, **p):
        self.slides[slide.slide_id] = slide
        sp = shape._element
        kind = etree.QName(sp).localname
        self.anims.setdefault(slide.slide_id, []).append(dict(spid=shape.shape_id, kind=kind, eff=eff, trig=trig,
                                                              delay=int(delay), dur=int(dur), repeat=repeat, p=p))

    def transition(self, slide, kind, dur=1200):
        self.slides[slide.slide_id] = slide
        self.trans[slide.slide_id] = (kind, dur)

    # ------------------------------------------------------------------
    def _timing(self, anims):
        ids = _Ids()
        groups = []
        for a in anims:
            if a["trig"] == "click" or not groups:
                groups.append({"auto": a["trig"] != "click", "chains": [{"t": 0, "effs": []}], "end": 0})
            elif a["trig"] == "after":
                g = groups[-1]
                g["chains"].append({"t": g["end"], "effs": []})
            g = groups[-1]
            ch = g["chains"][-1]
            ch["effs"].append(a)
            length = a["dur"] if a["eff"] != "blink" else a["p"].get("on", 400) + 200
            if a["repeat"] != "indefinite":
                length *= (a["repeat"] or 1)
            g["end"] = max(g["end"], ch["t"] + a["delay"] + length)

        out = []
        for gi, g in enumerate(groups):
            gid = ids()
            conds = '<p:cond delay="indefinite"/>'
            if g["auto"] and gi == 0:
                conds += '<p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond>'
            chains_xml = []
            for ci, ch in enumerate(g["chains"]):
                cid = ids()
                effs = []
                for ei, a in enumerate(ch["effs"]):
                    if ei == 0 and ci == 0:
                        nt = "clickEffect" if a["trig"] == "click" else ("withEffect" if a["trig"] == "with" else "afterEffect")
                    elif ei == 0:
                        nt = "afterEffect"
                    else:
                        nt = "withEffect"
                    eid = ids()
                    pid, pcls, psub, body = effect_body(ids, a)
                    rep = ""
                    if a["repeat"]:
                        rep = ' repeatCount="indefinite"' if a["repeat"] == "indefinite" else f' repeatCount="{int(a["repeat"] * 1000)}"'
                    durattr = ""
                    if a["eff"] == "blink":
                        durattr = f' dur="{a["p"].get("period", 2000)}"'
                    grp = ' grpId="0"' if a["kind"] == "sp" else ""
                    effs.append(f'<p:par><p:cTn id="{eid}" presetID="{pid}" presetClass="{pcls}" presetSubtype="{psub}" fill="hold"{grp} '
                                f'nodeType="{nt}"{rep}{durattr}><p:stCondLst><p:cond delay="{a["delay"]}"/></p:stCondLst>'
                                f'<p:childTnLst>{body}</p:childTnLst></p:cTn></p:par>')
                chains_xml.append(f'<p:par><p:cTn id="{cid}" fill="hold"><p:stCondLst><p:cond delay="{ch["t"]}"/></p:stCondLst>'
                                  f'<p:childTnLst>{"".join(effs)}</p:childTnLst></p:cTn></p:par>')
            out.append(f'<p:par><p:cTn id="{gid}" fill="hold"><p:stCondLst>{conds}</p:stCondLst>'
                       f'<p:childTnLst>{"".join(chains_xml)}</p:childTnLst></p:cTn></p:par>')

        sp_ids = []
        for a in anims:
            if a["kind"] == "sp" and a["spid"] not in sp_ids:
                sp_ids.append(a["spid"])
        bld = ""
        if sp_ids:
            bld = "<p:bldLst>" + "".join(f'<p:bldP spid="{s}" grpId="0" animBg="1"/>' for s in sp_ids) + "</p:bldLst>"
        xml = (f'<p:timing xmlns:p="{NS_P}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
               f'<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>{"".join(out)}'
               f'</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
               f'<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
               f'</p:childTnLst></p:cTn></p:par></p:tnLst>{bld}</p:timing>')
        return etree.fromstring(xml)

    def apply(self):
        for sid, slide in self.slides.items():
            sld = slide._element
            for tag in ("transition", "timing"):
                for el in sld.findall(f"{{{NS_P}}}{tag}"):
                    sld.remove(el)
            clr = sld.find(f"{{{NS_P}}}clrMapOvr")
            idx = list(sld).index(clr) + 1 if clr is not None else len(sld)
            if sid in self.trans:
                kind, dur = self.trans[sid]
                sld.insert(idx, etree.fromstring(transition_xml(kind, dur)))
                idx += 1
            if self.anims.get(sid):
                sld.insert(idx, self._timing(self.anims[sid]))
