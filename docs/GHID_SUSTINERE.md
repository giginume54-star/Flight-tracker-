# Ghid pentru susținere

## Drumul unei poziții prin program

1. Cronometrul din `ui/main_window.py` apelează `fetch()`.
2. `ui/fetch_thread.py` cere datele într-un fir separat.
3. Sursa (`demo_source.py` sau `opensky_source.py`) întoarce o listă de `FlightState`.
   Tot aici, `services/analysis.py` caută alertele.
4. `on_data()` salvează lista în SQLite și actualizează pagina vizibilă.
5. `ui/map_widget.py` transformă latitudinea și longitudinea în pixeli și desenează avionul.

## În ce ordine să citești codul

| Pas | Fișier | Ce înveți |
|---|---|---|
| 1 | `models/flight_state.py` | clase și proprietăți |
| 2 | `services/geo.py` | formulele hărții |
| 3 | `services/demo_source.py` | cum se simulează un zbor |
| 4 | `database/schema.sql` | cele patru tabele |
| 5 | `database/database.py` | comenzile SQL |
| 6 | `services/opensky_source.py` | cereri pe internet |
| 7 | `services/analysis.py` | vectori și alerte |
| 8 | `services/replay.py` | căutare binară și interpolare |
| 9 | `ui/main_window.py` | cum se leagă toate |

## SQL-ul de care ai nevoie

| Comandă | Ce face | Unde apare |
|---|---|---|
| `SELECT ... WHERE` | citește rândurile care respectă o condiție | `get_aircraft` |
| `INSERT` | adaugă un rând | `save_states` |
| `UPDATE` | modifică un rând existent | `_find_or_create_flight` |
| `DELETE` | șterge rânduri | `delete_older_than` |
| `JOIN` | unește două tabele printr-o coloană comună | `search_flights` |
| `GROUP BY` | grupează rândurile, de exemplu pe ore | `flights_per_hour` |

Relațiile: o aeronavă are mai multe zboruri, iar un zbor are mai multe poziții.

## Algoritmii

### 1. Apropierea dintre două avioane

Consider avionul A fix și privesc mișcarea lui B față de el. Notez cu **r** poziția
relativă și cu **v** viteza relativă. După t secunde, distanța este |r + v·t|.
Pătratul ei este o funcție de gradul al doilea:

    d²(t) = |v|²·t² + 2(r·v)·t + |r|²

Minimul este în vârful parabolei, t = -b / 2a, adică:

    t = -(r·v) / |v|²

Exemplu: două avioane la 40 km, unul spre celălalt, cu 200 m/s fiecare. Viteza
relativă este 0,4 km/s, deci se întâlnesc după 40 / 0,4 = 100 s. Același exemplu
este verificat în `tests/test_analysis.py`.

Alerta apare dacă în următoarele 180 s distanța scade sub 5 NM și diferența de
altitudine sub 1.000 ft.

### 2. Împărțirea hărții în celule

Pentru n avioane există n(n-1)/2 perechi: la 4.000 de avioane, aproape 8 milioane.
Împart harta în celule suficient de mari încât două avioane aflate la peste o celulă
distanță să nu se poată apropia în 180 s. Compar fiecare avion doar cu vecinii.
Un test verifică faptul că rezultatul este identic cu cel al comparării tuturor perechilor.

### 3. Reluarea zborului

Pozițiile sunt salvate la intervale. Pentru un moment dintre două poziții:

1. Căutarea binară găsește vecinii în aproximativ log₂(n) pași.
2. Interpolarea liniară calculează punctul dintre ei.
3. Direcția se tratează separat: de la 350° la 10° se trece prin 0°, nu prin 180°.

## Întrebări probabile

**De ce mai multe tabele și nu unul?**
Ca să nu repet datele. Modelul aeronavei e scris o dată, nu la fiecare poziție.

**Ce este o cheie externă?**
O coloană care indică un rând din alt tabel. `flight_positions.flight_id` arată
zborul căruia îi aparține poziția.

**Cum știi că a început un zbor nou?**
Dacă s-a schimbat callsign-ul sau aeronava a lipsit peste 15 minute. Este o regulă
aproximativă: un avion care iese din acoperire mai mult timp apare ca două zboruri.

**Ce este un fir de execuție și de ce îl folosești?**
O parte a programului care rulează în paralel. Cererea pe internet poate dura
secunde, iar în firul principal ar bloca fereastra.

**Ce este ICAO24?**
Adresa unică a transponderului, scrisă cu 6 cifre hexazecimale. Callsign-ul se poate
schimba la fiecare zbor; ICAO24 identifică aeronava.

**Cum ajunge un punct GPS pe ecran?**
Prin proiecția Web Mercator. Longitudinea devine x printr-o regulă de trei simplă.
Pentru latitudine se folosește formula din `to_pixels`, care întinde harta spre poli.

**Ce este SQL injection și cum te protejezi?**
Cineva scrie comenzi SQL într-o casetă de căutare. Eu trimit textul separat, prin `?`,
deci baza de date îl tratează mereu ca text. Există și un test pentru asta.

**Alertele sunt ca sistemul din avioanele reale?**
Nu. Calculul presupune viteză și direcție constante, iar datele pot întârzia.
Scopul este educativ.

**De ce două baze de date?**
Ca zborurile simulate să nu intre în statisticile reale.

**Ce limite are aplicația?**
OpenSky nu trimite ruta sau modelul odată cu poziția, acoperirea depinde de
receptoarele voluntarilor, iar în Demo ruta este o linie dreaptă pe coordonate.

## Exerciții

1. Schimbă culoarea avioanelor (`PLANE` în `map_widget.py`).
2. Adaugă un aeroport în `reference_data.py`.
3. Adaugă un avion în lista `FLEET` din `demo_source.py`, cu un ICAO24 nou.
4. Pune pe Dashboard un card cu cea mai mare altitudine.

Dacă reușești exercițiul 4 fără ajutor, înțelegi cum circulă datele prin aplicație.
