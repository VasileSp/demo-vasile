# DXF Manager - instalare pe alt calculator (dezvoltare)

1. Instalati Python 3.14 (python.org, bifati "Add python.exe to PATH") si Git (git-scm.com).
2. Clonati proiectul (depozitul GitHub VasileSp/demo-vasile, ramura dxf-manager):
   git clone -b dxf-manager https://github.com/VasileSp/demo-vasile.git DXF_Manager
3. In folder: pip install -r requirements.txt
4. Pornire: DXF_Manager.bat (sau python dxf_manager.py)
5. Manual: cd manual  si  python make_manual.py --imagini

Lucru pe doua calculatoare:
- la inceput:  git pull
- la sfarsit:  git add -A, git commit -m "ce s-a schimbat", git push
(Claude face singur pull la inceput si commit + push dupa fiecare modificare.)
Baza de desene (desene.db, desene/) si exporturile raman locale pe fiecare calculator.
