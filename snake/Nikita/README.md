# Čūska, kas mācās (Q-learning) — Nikita

Q tabulas aģents, kas pats iemācās ķert ābolus. Noteikumi: [RULES.md](../RULES.md).
Visi grafiki ar numuriem un secinājumiem: [report/report.html](report/report.html).

## Palaišana

```powershell
pip install matplotlib pillow           # tikai train.py atskaitei; live.py un agent.py lieto standarta bibliotēku
python snake/Nikita/live.py             # grafiskā vide: mācīšanās tiešraidē
python snake/Nikita/train.py            # visi eksperimenti, q_table.json un atskaite (ap 15 min)
python snake/tournament.py              # turnīrs ar agent.py
```

## Faili

| Fails | Nozīme |
|---|---|
| `nikita_core.py` | Pazīmes, Q aģents, spēle pa soļiem (ar nāves iemeslu), sava karte, novērtēšana |
| `live.py` | Grafiskā vide (tkinter) |
| `train.py` | Eksperimenti, `q_table.json`, atskaite `report/` |
| `agent.py` | Turnīra aģents (`AGENT_NAME`, `act`); tabulu ielādē no `q_table.json`, importējot netrenē |
| `karte.txt` | Sava karte 16 × 16 ar trim sienām, treniņā netiek lietota |
| `q_table.json` | Labākā eksperimenta (E9) Q tabula, 362 stāvokļi |

`snake_env.py` un `maps/` nav mainīti. Savu karti ielādēju no savas mapes.

## Grafiskā vide (`live.py`)

Logs atveras uzreiz, un čūska sāk ar tukšu Q tabulu (ε = 1). Tā mācās acu priekšā.

- **Laukums**: sienas, čūska (galva gaišāka) un ābols.
- **Mācīšanās līkne**: āboli katrā spēlē (punkti), slīdošais vidējais no 50 spēlēm un ε (raustīta līnija). Līkne atjaunojas pati.
- **Statistika**: spēles numurs, ε, pašreizējie āboli, rekords, vidējais pēdējām 50 un stāvokļu skaits Q tabulā.
- **Karte**: karte_1…karte_5, mana karte vai „visas 3 pēc kārtas”. Kartes maiņa Q tabulu nenodzēš.
- **Ātrums**: Lēni (redzams katrs gājiens), Vidēji, Ātri, Turbo (~1000 spēļu minūtē).

Taustiņi: `1`–`4` — ātrums, atstarpe — pauze, `R` — sākt no jauna.

## Pazīmes (stāvoklis)

| Nosaukums | Skaits | Kas tajā ir |
|---|---:|---|
| `basic` | 11 | Kopīgās `basic_features`: 3 briesmas, 4 kustības virzieni, 4 ābola puses |
| `rel` | 7 | 3 briesmas + ābols priekšā / aizmugurē / pa labi / pa kreisi **attiecībā pret čūsku** |
| `trap` | 10 | `rel` + 3 **slazdu** bitus: vai pēc gājiena taisni / pa labi / pa kreisi čūskai paliek mazāk brīvu šūnu nekā tās garums |
| `sight` | 12 | `trap` + 2 **redzamības** bitus: vai starp galvu un ābolu (pa kustības asi un pa sānu asi) ir siena vai ķermenis |

Tās ir tikai pazīmes, nevis ceļa meklēšana. Uz kuru pusi iet, čūska iemācās pati no atalgojuma: kodā nav ne BFS,
ne „drošo darbību” filtra.

## Eksperimenti

3000 treniņa spēles katram (sēklas no 1000), α = 0,1, ε no 1 līdz 0,01. Labāko izvēlos pēc validācijas
(sēklas 500–519, ε = 0) kartēs 1–3. Sava karte tikai pārnesei. Turnīra sēklas 42–61 lietoju tikai gala salīdzinājumam.

1. tabula. Vidēji āboli validācijā.

| Kods | Eksperiments | Stāvokļi | karte_1 | karte_2 | karte_3 | mana karte | Vidēji 1–3 |
|---|---|---:|---:|---:|---:|---:|---:|
| E1 | Bāze: 11 pazīmes, karte_1, γ = 0,9, ε × 0,995 | 255 | 23,9 | 13,8 | 4,6 | 5,2 | 14,1 |
| E2 | Relatīvs ābola virziens (7 pazīmes) | 64 | 24,4 | 15,2 | 2,1 | 5,2 | 13,9 |
| E3 | + slazdu pazīmes (10) | 199 | 50,4 | 50,0 | 13,7 | 22,3 | 38,0 |
| E4 | E3 + treniņš visās 3 kartēs | 200 | 39,3 | 29,9 | 20,5 | 22,0 | 29,9 |
| E5 | E4 + atalgojums ±0,1 par soli tuvāk / tālāk ābolam | 200 | 50,4 | 17,4 | 20,4 | 19,3 | 29,4 |
| E6 | E5 ar γ = 0,95 un lēnāku ε (× 0,998) | 193 | 38,5 | 34,1 | 4,2 | 11,2 | 25,6 |
| E7 | E3 + redzamības pazīmes (12), karte_1 | 363 | 50,5 | 9,0 | 3,6 | 3,6 | 21,0 |
| E8 | E7 + treniņš visās 3 kartēs | 362 | 47,2 | 43,7 | 10,2 | 34,9 | 33,7 |
| **E9** | **E8 + atalgojums ±0,1 par soli tuvāk / tālāk** | 362 | 42,5 | 38,9 | **36,6** | 27,1 | **39,3** |

2. tabula. Gala salīdzinājums turnīra sēklās 42–61 (20 spēles katrā kartē), [3. att.](report/report.html#f3).

| Aģents | karte_1 | karte_2 | karte_3 | mana karte |
|---|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,1 | 0,0 | 0,0 |
| Bāze (E1) | 20,7 | 8,8 | 5,5 | 4,5 |
| **Labākais (E9)** | **38,8** | **35,0** | **34,0** | **25,4** |

Turnīrā (`python snake/tournament.py`, 11 aģenti, kartes karte_1–3 un karte_klavs) mans aģents ir 3. vietā ar
vidēji 34,1 ābolu (karte_klavs: 28,7, arī tajā tas nav trenēts), bez kļūdām un laika pārsniegumiem.

## Secinājumi

1. **Nejaušais aģents** praktiski neapēd neko (0–0,1 ābola): tas ietriecas sienā pirmajos soļos. Jebkura mācīšanās
   to pārspēj daudzkārt.
2. **Bāzes aģents kartēs ar sienām krītas** (karte_1 → karte_3: 23,9 → 4,6). Iemesls redzams [4. att.](report/report.html#f4):
   kartēs ar sienām tas lielākoties **riņķo** (bada nāve). `basic_features` saka tikai „ābols ir pa labi”, bet ne to,
   ka starp galvu un ābolu ir siena. Q tabula iemācās „ej uz ābola pusi”, čūska atduras pret sienu, pagriežas,
   atkal grib uz ābolu un griežas pa apli. Turklāt tā trenēta tikai karte_1, kur iekšējo sienu nav.
3. **Relatīvās pazīmes (E2)** dod tikpat labu rezultātu ar 4 reizes mazāk stāvokļu (64 pret 255): „ābols pa labi
   no manis” der visiem 4 kustības virzieniem, tāpēc katrs stāvoklis iemācās ātrāk.
4. **Slazdu pazīmes (E3)** ir lielākais uzlabojums (14 → 38). Garā čūska vairs neiegriežas pati savā „maisā”.
5. **Treniņš vairākās kartēs** ar `trap` pazīmēm (E4) palīdz karte_3, bet sabojā karte_1 un karte_2: tie paši
   stāvokļi dažādās kartēs prasa dažādas darbības, un tabula „sajaucas”. Ar **redzamības pazīmēm** (E8, E9) čūska
   stāvokļus var atšķirt, un treniņš trijās kartēs palīdz visur.
6. **Atalgojums par tuvošanos ābolam** (E5, E9) palīdz karte_3, bet bez redzamības pazīmēm (E5) karte_2 kļuva
   sliktāka. Mans skaidrojums: šis atalgojums velk čūsku uz ābola pusi arī tad, kad starp tiem ir siena, un
   `trap` pazīmes to neredz. Ar redzamības pazīmēm (E9) čūska to atšķir, un tas ir labākais eksperiments.
7. **γ = 0,95 un lēnāks ε (E6)** šeit bija sliktāk: ar ε × 0,998 minimums 0,01 pienāk tikai ~2300. spēlē
   (ar × 0,995 — jau ~920. spēlē), tāpēc aģents ilgāk spēlē nejauši un mazāk laika paliek mācībām ar mazu ε
   ([1. att.](report/report.html#f1): E6 līkne sāk augt vēlāk par visām).
8. **E7 pārmācās uz karte_1**: 12 pazīmes, 363 stāvokļi, un tie, kas saistīti ar iekšējām sienām, karte_1 nekad
   neparādās. Karte_2 un karte_3 tas spēlē sliktāk nekā E3.
9. **Pārnese** uz manu karti (nav treniņā): E9 apēd 25,4 ābolus, bāze 4,5. Pazīmes ir „lokālas” (briesmas, slazds,
   redzamība), tāpēc tās der arī jaunai kartei. Rezultāts tomēr zemāks nekā trenētajās kartēs: manā kartē ir šauri
   „U” veida stūri, un [5. att.](report/report.html#f5) rāda, ka čūska iet bojā tieši tur.
10. Labākais aģents tagad visbiežāk iet bojā, ietriecoties **savā ķermenī**, kad tas jau ir garš: 10 pazīmes nevar
    redzēt, kur atrodas aste pēc 20 gājieniem. Nākamais solis būtu DQN ar visu laukumu kā ieeju.

## Aizstāvēšanai

- **Q atjaunošana**: `Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`. α — cik stipri pārvietojam veco
  vērtību uz jauno; r — atalgojums par šo soli; γ — cik svarīgi nākotnes atalgojumi; max Q(s',a') — labākais, ko var
  sagaidīt no nākamā stāvokļa; iekavās — kļūda starp mērķi un pašreizējo vērtību.
- **ε = 0 visu laiku**: čūska nekad nemēģina jaunu darbību, iestrēgst pirmajā, kas „likās laba”. **ε = 1**: tikai
  nejauši gājieni, tabula pildās, bet iemācīto nekad neizmanto.
- **Viss laukums kā stāvoklis**: 16 × 16 šūnas ar 3 iespējām katrā dod astronomisku stāvokļu skaitu; katrs stāvoklis
  gandrīz nekad neatkārtojas, un tabula neko nevispārina. Tāpēc stāvoklis ir dažas jā/nē pazīmes.
- **Atšķirība no BFS**: BFS katrā gājienā zina visu karti un atrod ceļu. Q aģents ceļu nemeklē: tas atceras, kura
  darbība kādā situācijā agrāk deva labāku atalgojumu.
