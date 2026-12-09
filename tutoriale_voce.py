"""Vocea tutorialelor: face fisierele mp3 din folderul voce\\ pentru textele tutorialelor (titlu + introducere,
fiecare pas, sfatul), cu vocea neuronala romaneasca Microsoft (pachetul edge_tts, are nevoie de internet DOAR aici).
Programul DXF Manager doar reda fisierele (fara internet). Se ruleaza din nou dupa ce se schimba textele:
se fac doar fisierele noi, iar cele ale textelor care nu mai exista se sterg.

    python tutoriale_voce.py              toate tutorialele (inclusiv Stanta, daca stanta.py exista)
    python tutoriale_voce.py --voce ro-RO-AlinaNeural     alta voce (implicit ro-RO-EmilNeural)
    python tutoriale_voce.py --verifica   doar spune cate fisiere lipsesc
"""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dxf_manager as dm                    # noqa: E402

VOCE = "ro-RO-EmilNeural"
RATE = "-4%"


def texts():
    dm.load_stanta()                        # adauga tutorialul Stanta in lista, daca modulul exista
    out = []
    for t in dm.TUTORIALS:
        for s in dm.tutorial_texts(t):
            if s not in out:
                out.append(s)
    return out


async def make(items, voice, par=6):
    """Fisierele lipsa, cate `par` deodata (serviciul raspunde in cateva secunde pentru fiecare)."""
    import edge_tts
    sem = asyncio.Semaphore(par)
    done = [0]

    async def one(txt, path):
        async with sem:
            for tr in range(3):
                try:
                    await edge_tts.Communicate(dm.vorbire(txt), voice, rate=RATE).save(path + ".tmp")
                    os.replace(path + ".tmp", path)
                    break
                except Exception as ex:
                    if tr == 2:
                        print(f"  EROARE la „{txt[:50]}”: {ex}")
                    await asyncio.sleep(2)
            done[0] += 1
            print(f"  {done[0]}/{len(items)}  {txt[:70]}", flush=True)
    await asyncio.gather(*(one(t, p) for t, p in items))


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    voice = VOCE
    if "--voce" in sys.argv:
        voice = sys.argv[sys.argv.index("--voce") + 1]
    os.makedirs(dm.VOICE_DIR, exist_ok=True)
    all_ = texts()
    want = {dm.voice_file(t): t for t in all_}
    todo = [(t, p) for p, t in want.items() if not os.path.isfile(p)]
    old = [f for f in os.listdir(dm.VOICE_DIR) if f.endswith(".mp3") and os.path.join(dm.VOICE_DIR, f) not in want]
    print(f"Texte: {len(all_)}, de facut: {len(todo)}, de sters (texte schimbate): {len(old)}")
    if "--verifica" in sys.argv:
        sys.exit(1 if todo else 0)
    for f in old:
        os.remove(os.path.join(dm.VOICE_DIR, f))
    if todo:
        asyncio.run(make(todo, voice))
    lips = [p for p in want if not os.path.isfile(p)]
    print("Gata." if not lips else f"Lipsesc inca {len(lips)} fisiere - rulati din nou.")


if __name__ == "__main__":
    main()
