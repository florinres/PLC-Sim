# Editor și simulator LAD (Python)

Aplicație desktop în **Python + PySide6** cu două interfețe grafice sincronizate pe același fișier `.json`:

1. **Editor LAD** — desenare prin *drag-and-drop*, cablare, *undo/redo* și clipboard JSON.
2. **Simulator PLC** — execuție pas cu pas sau în timp real, cu vizualizarea fluxului de curent și a stărilor variabilelor.

Circuitele se salvează în **JSON**, pregătind baza pentru exportul viitor către **TIA Portal** (vezi [Planuri](#planuri)).

## Cuprins

- [Cerințe și instalare](#cerințe-și-instalare)
- [Pornire rapidă](#pornire-rapidă)
- [Editorul](#editorul)
- [Simulatorul](#simulatorul)
- [Componente disponibile](#componente-disponibile)
- [Formatul fișierului](#formatul-fișierului)
- [Structura proiectului](#structura-proiectului)
- [Cum adaugi o componentă nouă](#cum-adaugi-o-componentă-nouă)
- [Limitări](#limitări)
- [Planuri](#planuri)
- [Licență](#licență)

## Cerințe și instalare

- **Python** `3.10` sau mai nou
- **PySide6** (Qt for Python)

```bash
git clone <url-repo>
cd circuit_tool
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux / macOS
source .venv/bin/activate

pip install -r requirements.txt
```

## Pornire rapidă

Rulează comenzile **din rădăcina proiectului**:

```bash
python -m editor.main                                  # editorul
python -m simulator.main circuits/exemplu.json         # simulatorul (calea e opțională)
```

Flux tipic: desenezi în editor → **Salvează** în `circuits/` → deschizi fișierul în simulator.
Când modifici circuitul în editor, apeși **F5** (Reîncarcă) în simulator.

## Editorul

### Lucrul cu componentele

| Acțiune | Cum |
|---|---|
| Adaugi o componentă | Tragi din paletă pe canvas sau **dublu-click** pe ea în paletă (apare în centrul vizibil) |
| Plasezi componentele | Componenta nouă este mutată automat în cea mai apropiată poziție liberă, cu spațiu între elemente |
| Navighezi biblioteca | Folosești căutarea și grupurile expandabile; previzualizările sunt desenate cu același stil ca componentele din circuit |
| Cauți în paletă | Scrii în câmpul de sus (ex. `timer`, `buton`, `motor`); se caută și după numele categoriei |
| Muți | Tragi componenta; se aliniază automat la grilă |
| Legi cu fir | Tragi de la un **port** (cerc portocaliu) la alt port, de la ieșire la intrare |
| Alegi tipul firului | În bara „Fir" alegi normal, punctat, gros sau semnal; stilul se aplică firului nou sau firelor selectate |
| Taie / copiezi / lipești | Folosești butoanele din bara „Editare" sau scurtăturile `Ctrl+X`, `Ctrl+C`, `Ctrl+V` |
| Aliniezi componentele | Selectezi două sau mai multe componente și folosești butoanele din bara „Aliniere" |
| Distribui componentele | Selectezi cel puțin trei componente și folosești „Distribuie orizontal"/„Distribuie vertical" |
| Rutezi un fir | Dublu-click pe fir adaugă un punct; tragi punctul pentru a schimba traseul; `Del` elimină punctul selectat |
| Navighezi circuitul mare | Folosești miniatura din colțul din dreapta-jos sau dai click în ea pentru a centra vizualizarea |
| Validezi circuitul | Apeși „Validează circuitul" pentru porturi neconectate, șine lipsă, adrese de ieșire duplicate și bucle |
| Editezi adresa și parametrii | Selectezi componenta și apeși **Editează componenta** în bara **Editare** sau faci **dublu-click** pe ea (`I0.0`, `Q0.0`, `PT`, `PV`, `A`, `B` etc.) |
| Generezi LAD din schema electrică | Apeși butonul separat **Import**, încarci o imagine și verifici adresele protecției termice, STOP, START și bobinei |
| Ștergi | `Del` sau `Backspace` (firele componentei dispar odată cu ea) |
| Selectezi mai multe | Tragi un dreptunghi pe zona liberă |

### Scurtături

| Scurtătură | Acțiune |
|---|---|
| `Ctrl+N` / `Ctrl+O` / `Ctrl+S` | Nou / Deschide / Salvează |
| `Ctrl+Shift+S` | Salvează ca |
| `Ctrl+Z` / `Ctrl+Y` | Anulează / Refă (până la 100 de pași) |
| `Ctrl+X` / `Ctrl+C` / `Ctrl+V` | Taie / Copiază / Lipește |
| `Ctrl+D` | Duplică selecția |
| `Ctrl+A` | Selectează tot |
| `Ctrl+rotiță` | Zoom |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Mărește / Micșorează / Potrivește în fereastră |

**Clipboard:** copierea păstrează componentele, parametrii și firele dintre ele. Lipirea pune grupul la poziția cursorului. Clipboard-ul e cel de sistem (text JSON), deci poți copia între două ferestre ale editorului.

### Reguli de desenare

- Orice rung începe la **șina stângă** și se termină la **șina dreaptă**.
- Mai multe fire într-o **intrare** se combină ca **SAU** (ramuri paralele).
- Mai multe fire dintr-o **ieșire** înseamnă ramificare.
- Pentru ramuri paralele, pune ramura la cel puțin **80 px** sub rung, ca textele să nu se suprapună.
- Portul șinei e la `y + 60`, iar al contactelor la `y + 20`. Pune șina cu **40 px mai sus** decât contactele ca firul să iasă drept.

Importul de schemă electrică acceptă imagini PNG, JPG și BMP. Generatorul asistat suportă tiparul de pornire motor din exemplu: protecție termică NC, STOP NC, START NO, contact de automenținere și bobină. Imaginea este afișată pentru verificare; adresele trebuie confirmate/editate înainte de generare. Alte topologii nu sunt convertite automat. Diagrama generată înlocuiește canvasul curent după confirmare și poate fi salvată ca fișier JSON. Săgeata în jos de la capătul unei bare afișează comenzile ascunse când nu este suficient spațiu.

## Simulatorul

Simulatorul rulează **scan-uri** ca un PLC: rungurile se evaluează de sus în jos, iar în fiecare rung componentele de la stânga la dreapta.

| Element | Semnificație |
|---|---|
| Verde | trece curent |
| Gri / negru | nu trece curent |
| Cifra de sub componentă | starea variabilei (`1`/`0`), `ET 1500 ms` la timere, `CV 3` la contoare, `= 15` la blocurile matematice |
| Bec galben | sarcina de tip bec este alimentată |

### Comenzi

| Comandă | Scurtătură | Ce face |
|---|---|---|
| Deschide | `Ctrl+O` | Încarcă un circuit |
| Reîncarcă | `F5` | Reîncarcă fișierul curent |
| Vizualizare 3D | — | Comută între schema LAD și panoul izometric cu componente și fire animate |
| Pauză / Rulează | `Space` | Pornește sau oprește scan-ul automat |
| Pas | `F10` | Execută un singur scan (durata e setabilă în „Pas manual") |
| Reset | `F6` | Resetează variabilele, timerele și contoarele |

- **Interval scan (ms)**: cât de des rulează scan-ul în modul automat.
- **Pas manual (ms)**: timpul simulat adăugat la fiecare apăsare de „Pas".
- Vederea 3D reprezintă stările logice ale simulării; firele verzi animate indică semnale active, nu valori fizice de curent.

### Intrări și variabile

- **Click pe un contact** comută variabila lui. Variabilele comandate de o bobină, timer sau contor nu se pot comuta.
- **Butoanele momentane** (Buton NO/NC) rămân active cât ții mouse-ul apăsat. În pauză se comportă ca un comutator, ca să poți face `Pas` cu ele active.
- **Tabelul de variabile** (dreapta) afișează toate variabilele. Intrările și valorile numerice (ex. `MW10`) se pot edita cu dublu-click. Valorile acceptate: `0`/`1`, `true`/`false`, numere.
- **Debugging la hover**: treci cu mouse-ul peste o componentă pentru a vedea starea, valorile variabilelor și semnalele fiecărui port conectat.
- Timerele expun `T1.Q` și `T1.ET` (în ms). Contoarele expun `C1.Q` și `C1.CV`. Le poți folosi ca adrese la contacte sau ca operanzi la comparatoare.

### Formatul timpului (parametrul `PT`)

`T#5s`, `T#500ms`, `T#1m30s`, `T#2s500ms`, `T#1h`. Un număr simplu este interpretat ca **milisecunde**.

### Export SimaticML pentru TIA Portal V18

Din bara **Export**, alege „Exportă SimaticML V18”. Se generează un bloc **FC LAD** cu câte un network pentru fiecare rung conectat.

Exportul inițial acceptă contacte **NO/NC**, bobine normale și bobine **SET/RESET**, inclusiv conexiuni în serie și ramuri paralele. Componentele neacceptate (de exemplu timere, contoare și blocuri matematice) opresc exportul și sunt enumerate în mesajul de eroare.

Pentru o variantă de tipărire, alege „Exportă schema electrică (PDF)”. PDF-ul redă diagrama LAD curentă cu șine, simboluri, tag-uri și conexiuni, încadrată pe o pagină A4 landscape. Este o reprezentare a diagramei, nu o schemă de cablare fizică cu adrese hardware.

Tag-urile devin pini ai interfeței FC, nu adrese hardware mapate automat. De exemplu, `I0.0` devine pinul `I0_0`; la apelarea blocului în TIA Portal, conectează pinii la tag-urile/adresele PLC dorite. Generatorul nu creează tabelul de tag-uri și nu poate verifica importul sau compilarea fără TIA Portal V18.

#### Import în TIA Portal V18 prin Openness

XML-ul SimaticML nu se importă din dialogul „Add new block”. Pentru import este necesar TIA Portal Openness V18 și un proiect deschis:

1. Verifică dacă utilizatorul Windows este în grupul **Siemens TIA Openness** și redeschide sesiunea Windows după adăugare.
2. Instalează dependența opțională în mediul virtual: `.\.venv\Scripts\python.exe -m pip install -r requirements-tia-openness.txt`.
3. Deschide TIA Portal V18 și proiectul țintă. Scriptul nu creează și nu selectează automat un proiect nou.
4. Din rădăcina proiectului rulează comenzile necesare, înlocuind numele proiectului/PLC-ului dacă diferă. Unealta poate crea FC-ul existent, FB LAD gol, OB1 (Program cycle), OB100 (Startup) și DB global gol:

   ```powershell
   # Importă un FC LAD dintr-un fișier SimaticML existent
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py tools\PLC_Sim.xml --project Test_George --plc PLC_1

   # Creează blocuri goale: OB1/OB100 au numere fixe; FB și DB primesc următorul număr disponibil
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py --create-empty-block OB1 --name Main --project Test_George --plc PLC_1
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py --create-empty-block OB100 --name Startup --project Test_George --plc PLC_1
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py --create-empty-block FB --name FB_1 --project Test_George --plc PLC_1
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py --create-empty-block DB --name DB_1 --project Test_George --plc PLC_1

   # Comanda existentă pentru crearea unui FC LAD gol rămâne compatibilă
   .\.venv\Scripts\python.exe tools\import_simaticml_v18.py --create-empty-fc --name FC_LAD_1 --project Test_George --plc PLC_1
   ```

5. La prima conectare, confirmă promptul de securitate Openness afișat de TIA dacă ai inițiat importul.
6. Deschide blocul creat/importat în TIA și compilează-l. Scriptul refuză numele deja existente și nu suprascrie blocuri la creare. OB1 folosește numărul 1, OB100 numărul 100; dacă numărul respectiv există deja pentru un OB, operația este refuzată. FB-ul este gol în LAD, iar DB-ul este global și nu conține variabile. Operația nu descarcă programul pe CPU și nu creează tabelul de tag-uri.

Implicit, scriptul refuză să înlocuiască un bloc cu același nume; folosește `--overwrite` numai dacă dorești explicit înlocuirea. Pentru instalări într-o locație diferită, specifică `--tia-dir "C:\Program Files\Siemens\Automation\Portal V18"`. Importul efectiv trebuie validat în instalarea TIA Portal V18 folosită de utilizator.
Crearea sau importul real poate fi refuzat de TIA dacă lipsește licența STEP 7 necesară; aplicația nu ocolește verificările de licență.

## Componente disponibile

| Categorie | Componente |
|---|---|
| **Structură** | Șină stângă, șină dreaptă, nod (ramificare/SAU), comentariu |
| **Contacte** | NO, NC, front pozitiv (P), front negativ (N), NOT (inversează fluxul) |
| **Butoane / senzori** | Buton NO/NC, oprire de urgență, limitator, proximitate, debit, fotoelectric, ușă/capotă, temperatură, presiune, nivel, encoder |
| **Bobine** | Bobină, bobină negată, SET, RESET |
| **Bobine speciale** | Bobină pe front pozitiv/negativ, bistabil T |
| **Sarcini (ieșiri)** | Bec, motor, motor reversibil, sirenă, electroventil, ventilator, solenoid, contactor, alarmă, frână, lumină industrială, valvă pneumatică |
| **Bistabile** | SR (set dominant), RS (reset dominant), T |
| **Timere / contoare** | TON, TOF, TP, TONR, CTU, CTD, CTUD |
| **Comparatoare** | `==`, `<>`, `>`, `>=`, `<`, `<=` |
| **Comparatoare avansate** | IN_RANGE, OUT_RANGE |
| **Matematică** | ADD, SUB, MUL, DIV, MOD, INC, DEC, ABS, MIN, MAX, LIMIT, MOVE, SEL, SCALE, NORM_X, SCALE_X, CONVERT, SHL, SHR, operații pe cuvânt, SQRT, POW, AVG, ROUND, ADD3, MIN3, MAX3, CLAMP |
| **Logică** | AND/OR/XOR, NAND/NOR/XNOR, variante cu 3 și 4 intrări |
| **Alimentare / structură** | Surse +24V, +12V, +5V, +3.3V, GND, șine, nod, comentariu, network, apel FC și RET |

Biblioteca conține în prezent **121 de componente**. Definițiile sunt generate din
[`core/library/component_types.csv`](core/library/component_types.csv), iar paleta le afișează automat.

### Note despre comportament

- **NOT** inversează fluxul: dacă nu vine curent la intrare, curentul trece mai departe.
- **Contactele P/N** detectează frontul variabilei și produc un impuls de **un singur scan**.
- **TON** întârzie anclanșarea, **TOF** întârzie declanșarea, **TP** dă un impuls de durată fixă pornit de frontul pozitiv.
- **CTU** numără frontul pozitiv de pe `CU` (`R` resetează). **CTD** scade la fiecare front pe `CD` (`LD` încarcă `PV`), iar `Q` e activ când valoarea ajunge la 0 sau sub.
- **CTUD** numără atât în sus, cât și în jos; `QU` indică atingerea limitei superioare, iar `QD` indică valoarea 0 sau mai mică.
- **TONR** păstrează timpul acumulat până la reset; `R` îl anulează.
- **IN_RANGE** și **OUT_RANGE** verifică o valoare față de limitele `MIN` și `MAX`.
- **Blocurile matematice** se execută doar cât `EN` e activ. `DIV` cu numere întregi trunchiază spre zero, iar împărțirea la zero lasă `ENO` pe 0 și nu scrie rezultatul.
- **SQRT** cu argument negativ lasă `ENO` pe 0 și nu scrie rezultatul; `SCALE` transformă 0..27648 în intervalul `MIN..MAX`.
- Porțile cu 3/4 intrări folosesc toate porturile `IN1`…`INn`; XNOR este activ când numărul intrărilor active este par.
- Bobinele își scriu variabila în ordinea programului. Un contact situat înaintea bobinei, în același rung, vede valoarea din scan-ul anterior, ca pe un PLC real (de aici funcționează automenținerea).

## Formatul fișierului

Circuitele sunt JSON simplu, citit atât de editor, cât și de simulator:

```json
{
  "components": [
    {"id": "rail_l1", "type": "RAIL_L", "x": 40,  "y": 60,  "tag": "",     "params": {}},
    {"id": "btn_no2", "type": "BTN_NO", "x": 100, "y": 100, "tag": "I1.0", "params": {}},
    {"id": "ton3",    "type": "TON",    "x": 220, "y": 100, "tag": "T1",   "params": {"PT": "T#2s"}},
    {"id": "motor4",  "type": "MOTOR",  "x": 360, "y": 100, "tag": "Q1.1", "params": {}},
    {"id": "rail_r5", "type": "RAIL_R", "x": 480, "y": 60,  "tag": "",     "params": {}}
  ],
  "wires": [
    {"from": ["rail_l1", "out"], "to": ["btn_no2", "in"]},
    {"from": ["btn_no2", "out"], "to": ["ton3", "IN"]},
    {"from": ["ton3", "Q"],      "to": ["motor4", "in"]},
    {"from": ["motor4", "out"],  "to": ["rail_r5", "in"]}
  ]
}
```

- `type` trebuie să existe în biblioteca generată din `core/library/component_types.csv`.
- `tag` este adresa variabilei (`I`, `Q`, `M`, `T`, `C` etc.).
- `params` conține parametrii specifici (`PT`, `PV`, `A`, `B`, `IN1`, `IN2`, `OUT`, `TEXT`).
- Un fir merge de la o **ieșire** la o **intrare**: `from: [id, port_ieșire]`, `to: [id, port_intrare]`.

## Structura proiectului

```text
circuit_tool/
├── requirements.txt
├── README.md
├── core/                  # partea comună, fără UI
│   ├── library.py         # încărcarea definițiilor componentelor
│   ├── library/           # CSV-ul sursă și JSON-ul generat
│   ├── model.py           # Component, Wire, Circuit (dataclass-uri)
│   └── io.py              # salvare / încărcare JSON
├── editor/                # aplicația 1
│   ├── main.py            # fereastra principală, meniuri, bară de unelte
│   ├── canvas.py          # scena: drag-and-drop, fire, clipboard, undo/redo
│   ├── items.py           # desenul componentelor și al firelor
│   └── palette.py         # paleta cu categorii, căutare și previzualizări
├── simulator/             # aplicația 2
│   ├── engine.py          # motorul de scan (fără UI)
│   ├── view.py            # vizualizarea circuitului cu stări live
│   └── main.py            # fereastra principală, comenzi, tabel de variabile
└── circuits/              # circuitele salvate (.json)
```

Fiecare folder cu cod (`core/`, `editor/`, `simulator/`) trebuie să conțină un fișier `__init__.py` gol.

## Cum adaugi o componentă nouă

1. **`core/library/component_types.csv`**: adaugi un rând cu tipul, grupa, desenul, logica, dimensiunea,
   adresa implicită, porturile și parametrii. `core/library.py` generează automat `components.json`.
   - `kind` stabilește cum se desenează (`contact`, `coil`, `load`, `box`, `rail`, `junction`, `note`).
   - `logic` stabilește ce face în simulator.
   - Porturile sunt `nume:y`, cu `y` multiplu de 20.
2. **`editor/items.py`**: dacă ai nevoie de un simbol nou, adaugi o ramură în `paint`.
3. **`simulator/engine.py`**: dacă folosești o valoare nouă pentru `logic`, adaugi o ramură în `_eval` (și, dacă e cazul, în `_discover` și `status_text`).

Paleta, salvarea și clipboard-ul preiau componenta automat.

## Limitări

- Firele se desenează ortogonal, cu un singur cot, fără rutare automată.
- Rungurile sunt grupuri de componente conectate; ordinea de execuție între rungurile independente este de sus în jos după poziție.
- Bucle de fire (un fir înapoi) sunt tolerate cu valoarea din scan-ul anterior, dar nu sunt recomandate.
- Importul SimaticML în TIA Portal necesită Openness V18 și acceptă doar subsetul de contacte și bobine documentat mai sus.

## Planuri

- [ ] Generator de cod **LAD pentru TIA Portal** (export XML SimaticML sau automatizare prin TIA Openness)
- [x] Export SimaticML V18 pentru contacte NO/NC, bobine și rețele serie/paralel
- [x] Bibliotecă extinsă pentru automate, senzori, logică, timere, contoare și operații matematice
- [x] Validare circuit (intrări nelegate, șine lipsă, adrese de ieșire duplicate și bucle)
- [x] Teste automate pentru motorul de simulare și validarea adreselor de ieșire

## Licență

Alege o licență (de ex. MIT) și adaug-o aici.