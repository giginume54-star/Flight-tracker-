# Flight Tracker

Aplicație informatică pentru monitorizarea și analiza traficului aerian.
Python, PySide6, SQLite, matplotlib.

## Instalare (Windows)

Ai nevoie de Python între 3.10 și 3.15. Deschide un terminal în acest folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python descarca_harta.py
python main.py
```

Pe Linux sau macOS, a doua comandă este `source .venv/bin/activate`.

`descarca_harta.py` se rulează o singură dată, cu internet. Fără el, harta
offline arată doar conturul aproximativ al României.

## Moduri

- **Demo**: 14 avioane simulate, cu companii inventate. Merge fără internet.
  Timpul trece de 10 ori mai repede. La prima pornire se generează 24 de ore
  de istoric simulat pentru statistici.
- **Live**: poziții reale de la OpenSky Network. Merge și fără cont, cu 400 de
  credite pe zi. Cu cont gratuit ai 4000: creezi un API client pe pagina
  contului OpenSky și pui cele două valori în Settings.

## Funcții

- **Dashboard**: aeronave în aer, medii, alerte active
- **Live Map**: hartă, căutare, filtru după faza zborului, traiectorie estimată
- **Aircraft Database**: catalog de aeronave, import CSV
- **Flight History**: reluarea zborurilor, profil de altitudine și viteză, export CSV
- **Alerts**: apropieri între aeronave și coduri 7500, 7600, 7700
- **Statistics**: cinci grafice, export raport PDF
- **Settings**: regiune, frecvență, prag de alertă, cont OpenSky

În Demo, butonul „Simulează un incident” din Alerts pornește o situație
de apropiere care durează circa 70 de secunde.

## Teste

```
python -m pytest
```

## Limite cunoscute

- OpenSky nu trimite plecarea, destinația sau modelul odată cu poziția. În Live
  nu se poate căuta după aeroport, iar modelul apare doar dacă aeronava este în
  Aircraft Database (butonul „Importă CSV”).
- Alertele au scop educativ. Presupun că aeronavele păstrează direcția și viteza
  și verifică altitudinea doar în momentul distanței orizontale minime.
- Datele contului OpenSky se păstrează necriptat, în `data/settings.json`.
- Zborurile mai vechi de 7 zile se șterg automat.

Surse: OpenSky Network (poziții), © OpenStreetMap contributors (fundal),
Natural Earth (granițe, domeniu public).
