# Labirints (Nikita)

Programma `Nikita_maze.py` pati atrod visas kartes mapē `maze/` (arī apakšmapēs), atrisina tās ar četriem
algoritmiem un salīdzina soļu skaitu, apskatīto šūnu skaitu un laiku. Logā redzams, kā izvēlētais algoritms meklē,
un pēc tam Pac-Man iziet atrasto ceļu. Sava karte: [`maze/nikita_labirints.txt`](../nikita_labirints.txt)
(31 × 61, ar cilpām).

```powershell
pip install -r maze/requirements.txt              # pygame-ce
python maze/Nikita/Nikita_maze.py                 # grafiskais logs
python maze/Nikita/Nikita_maze.py --teksts        # salīdzinājuma tabula konsolē visām kartēm
python maze/Nikita/Nikita_maze.py --karte nikita_labirints.txt
```

## Vadība ar peli

Logs atveras ar **kartes izvēli**: visas atrastās kartes ar mazu attēlu, nosaukumu un izmēru. Noklikšķini uz
kartes, un tā atveras. Labajā panelī ir trīs soļi:

1. **Karte**: „Izvēlēties karti” atkal atver logu ar visām kartēm; „Atvērt failu…” atver Windows faila izvēli, lai
   ielādētu jebkuru `.txt` karti (arī ārpus `maze/`). Ja failā ir kļūda, panelī redzams iemesls.
2. **Algoritms**: pogas BFS, DFS, A*, Greedy. Vienlaikus darbojas viens algoritms. Zem pogām ir skaidrojums
   vienkāršiem vārdiem un vai tas vienmēr atrod īsāko ceļu.
3. **Animācija**: „Pauze” / „Turpināt”, „No sākuma”, „Mērīt vēlreiz” (laiku mērījumi) un ātrums: Lēni, Normāli,
   Ātri, Uzreiz. Zem pogām redzams, kas notiek: meklē (cik šūnu apskatīts), zīmē ceļu vai Pac-Man iet.

Zemāk ir **visu 4 algoritmu salīdzinājums** šai kartei (soļi, apskatītās šūnas, laiks); izvēlētā algoritma rinda
iezīmēta. Apskatītās šūnas iekrāsojas algoritma krāsā (jo vēlāk apskatīta, jo tumšāka), ceļš ir dzeltens.

Taustiņi (nav obligāti): `←` / `→` cita karte, `1`–`4` algoritms, atstarpe — pauze, `R` — no sākuma, `Esc` — aizvērt
kartes izvēli vai iziet.

## Kartes formāts

`#` siena, atstarpe eja, `A` sākums, `B` mērķis. Programma saprot arī `X`/`1` sienai, `.`/`0` ejai, `S` sākumam un
`E`/`G` mērķim. Ja rindas ir dažāda garuma (piemēram, redaktors nodzēsa atstarpes rindu beigās), īsākās rindas
papildina ar sienu un parāda piezīmi. Nederīgus `.txt` failus izlaiž un konsolē parāda iemeslu.

## Algoritmi

| Algoritms | Datu struktūra | Īsākais ceļš? | Ideja |
|---|---|---|---|
| BFS | rinda (`deque`, FIFO) | jā | apskata šūnas pēc attāluma no sākuma: vispirms visas 1 solī, tad 2 soļos utt. |
| DFS | steks (saraksts, LIFO) | nē | iet pa vienu eju līdz galam, tad atgriežas. Šūnu atzīmē un vecāku pieraksta, kad to izņem no steka |
| A* | kaudze (`heapq`) pēc `f = g + h` | jā | `g` — noietie soļi, `h` — Manhetenas attālums līdz mērķim. `h` nekad nepārvērtē īsto attālumu |
| Greedy | kaudze pēc `h` | nē | vienmēr iet uz šūnu, kas izskatās vistuvāk mērķim, noieto ceļu neņem vērā |

Laiks ir **mediāna** no 7 mērījumiem (lielām kartēm no 3): viens mērījums var būt lēnāks, ja dators tobrīd dara ko
citu, un mediāna uz to nereaģē. Svarīgāks salīdzinājums ir **apskatīto šūnu skaits**, jo tas nav atkarīgs no datora.

## Rezultāti

`python maze/Nikita/Nikita_maze.py --teksts` (soļi / apskatītās šūnas / ms):

| Karte | Izmērs | BFS | DFS | A* | Greedy |
|---|---|---|---|---|---|
| zanes_labirints.txt | 7 × 13 | 16 / 33 / 0,09 | 16 / 17 / 0,06 | 16 / 22 / 0,09 | 16 / 24 / 0,08 |
| mana_maze.txt | 9 × 15 | 42 / 43 / 0,12 | 42 / 43 / 0,14 | 42 / 43 / 0,16 | 42 / 43 / 0,14 |
| maze_15x25.txt | 15 × 25 | 42 / 106 / 0,30 | 42 / 43 / 0,15 | 42 / 74 / 0,32 | 42 / 43 / 0,15 |
| Ances labirints.txt | 21 × 31 | 202 / 287 / 0,85 | 202 / 227 / 0,78 | 202 / 279 / 1,15 | 202 / 274 / 0,99 |
| maze_25x41.txt | 25 × 41 | 76 / 286 / 0,77 | 76 / 77 / 0,25 | 76 / 222 / 0,89 | 76 / 77 / 0,26 |
| **nikita_labirints.txt** | 31 × 61 | **142** / 927 / 2,70 | 214 / 250 / 0,85 | **142** / 776 / 3,57 | 154 / 190 / 0,74 |
| maze_Zans_41x61.txt | 41 × 61 | **244** / 1204 / 3,79 | 292 / 329 / 1,25 | **244** / 1182 / 8,10 | 364 / 683 / 2,88 |
| maze_Klavs_101x151.txt | 101 × 151 | **560** / 7133 / 28,4 | 1062 / 1476 / 6,63 | **560** / 5472 / 40,0 | 696 / 1338 / 5,80 |
| maze_201x301.txt | 201 × 301 | 5848 / 27870 / 114 | 5848 / 14791 / 55,7 | 5848 / 26745 / 137 | 5848 / 14661 / 59,6 |

Laiki katrā palaišanā nedaudz mainās.

## Secinājumi

- BFS un A* vienmēr atrod īsāko ceļu. DFS un Greedy kartēs ar cilpām (`nikita_labirints`, `maze_Zans`,
  `maze_Klavs`) atrod garāku ceļu: manā kartē DFS 214 soļus, Greedy 154, bet īsākais ir 142.
- Kartēs bez cilpām (`maze_201x301`, `maze_25x41`) no A uz B ir tikai viens ceļš, tāpēc visi algoritmi atrod to pašu.
  Tad DFS un Greedy bieži apskata daudz mazāk šūnu, jo nejauši trāpa pareizajā virzienā.
- A* apskata mazāk šūnu nekā BFS (manā kartē 776 pret 927), bet laikā ir lēnāks: kaudzes operācijas un attāluma
  rēķināšana katrai šūnai maksā vairāk nekā vienkārša rinda. Labirintā Manhetenas attālums slikti parāda īsto ceļu
  (sienas liek iet apkārt), tāpēc A* ietaupījums ir mazs.
- Greedy var ieiet strupceļā, kas „izskatās” tuvu mērķim, un ceļš sanāk garāks.
