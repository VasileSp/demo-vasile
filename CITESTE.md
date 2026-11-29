# DXF Manager - instalare pe alt calculator (dezvoltare)

1. Instalati Python 3.14 (python.org, bifati "Add python.exe to PATH") si Git (git-scm.com).
2. Clonati proiectul (depozitul GitHub VasileSp/demo-vasile, ramura dxf-manager):
   git clone -b dxf-manager https://github.com/VasileSp/demo-vasile.git DXF_Manager
3. In folder: pip install -r requirements.txt
4. Pornire: DXF_Manager.bat (sau python dxf_manager.py)
5. Manual: cd manual  si  python make_manual.py --imagini

Lucru pe doua calculatoare (program SI desene):
- dublu-click pe Sincronizeaza.bat (sau: python sincronizare.py) la inceput si dupa ce ati lucrat;
  aduce noutatile de pe GitHub, impaca desenele (desene.db + desene/) si trimite ce s-a schimbat.
- Claude face asta singur la inceputul sesiunii si dupa fiecare modificare.
- Daca acelasi desen / baza s-a schimbat pe ambele calculatoare intre doua sincronizari, ramane varianta
  calculatorului curent, iar cealalta se pastreaza alaturi ca <fisier>.conflict_<data>.
- Exporturile (export/) raman locale.
