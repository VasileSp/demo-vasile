# -*- coding: utf-8 -*-
"""Regulile de mutare a operatiilor intre pasi, comune ferestrei Stanta Studio si workbench-ului FreeCAD.
Fara biblioteci (FreeCAD are Python-ul lui). ops = lista de dict cu id, name, kind, step, after, grp, L."""


def group_ids(ops, oid, grouped=True):
    """Operatiile care se muta impreuna: crestaturile aceluiasi cerc / gaurile identice din acelasi pas."""
    if not grouped:
        return {oid}
    o = next(q for q in ops if q["id"] == oid)
    g = o.get("grp", "")
    if o["kind"] == "crest" and g:
        return {q["id"] for q in ops if q.get("grp") == g and q["kind"] == "crest"}
    if o["kind"] == "perf":
        return {q["id"] for q in ops if q["kind"] == "perf" and q.get("grp", "") == g
                and q["step"] == o["step"] and abs(q["L"] - o["L"]) < 0.01}
    return {oid}


def moved_steps(ops, ids, oid, k, kmax):
    """Pasii dupa mutarea operatiei oid (cu grupul ids) in pasul k; decuparea ramane dupa toate celelalte."""
    st = {o["id"]: o["step"] for o in ops}
    dec = next(o["id"] for o in ops if o["kind"] == "dec")
    tight = st[dec] == max([v for i, v in st.items() if i != dec] or [0]) + 1
    delta = k - st[oid]
    for i in ids:
        st[i] = min(kmax, max(1, st[i] + delta))
    mx = max([v for i, v in st.items() if i != dec] or [0])
    if oid != dec and (tight or st[dec] <= mx):
        st[dec] = min(kmax, mx + 1)
    return st


def order_error(ops, st, oid):
    """Motivul pentru care pasii st nu sunt permisi (dupa mutarea lui oid) sau None."""
    o = next(q for q in ops if q["id"] == oid)
    if o["kind"] == "cutit" and st[oid] != 1:
        return "cutitul de pas ramane in pasul 1"
    name = {q["id"]: q["name"] for q in ops}
    for q in ops:
        for a in q.get("after", []):
            if a in st and st[q["id"]] <= st[a]:
                return f"{q['name']} se face dupa {name[a]}"
    return None
