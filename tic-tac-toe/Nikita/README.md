# Tic-Tac-Toe bots „Nikita Threats”

Bots 15 × 15 laukumam (uzvar 5 pēc kārtas) ar Swap2 atklātni. Viss kods ir failā `bot.py`, tikai standarta
bibliotēka. Importējot nekas netiek palaists, `input()` nav, laukums `board` netiek mainīts (bots strādā ar savu
kopiju).

```powershell
python tic-tac-toe/Nikita/bot.py 2     # 2 partijas pret katru testa botu, rezultāts un lēnākais gājiens
python tic-tac-toe/main.py             # turnīrs ar visiem botiem
python tic-tac-toe/singleplayer.py     # spēle pret botu
```

## Kā bots novērtē rūtiņu

Katrai brīvajai rūtiņai un katram no 4 virzieniem bots nolasa līniju: 5 rūtiņas uz katru pusi. Katra rūtiņa ir
„sava”, „tukša” vai „bloķēta” (pretinieks vai laukuma mala). Funkcija `classify` nosaka, kāda figūra rodas, ja
rūtiņā liek savu akmeni:

| Figūra | Nozīme |
|---|---|
| pieci | uzvara |
| atvērtais četrinieks | ir divas dažādas rūtiņas, kas dod piecus, un pretinieks nevar bloķēt abas |
| četrinieks | ir viena rūtiņa, kas dod piecus (pretiniekam tā jābloķē) |
| atvērtais trijnieks | ar vienu gājienu var kļūt par atvērto četrinieku |
| slēgtais trijnieks | ar vienu gājienu var kļūt par četrinieku |

Līniju ir maz dažādu, tāpēc klasifikācija tiek kešota vārdnīcā (`_shape_cache`). No 4 virzienu figūrām rodas
rūtiņas draudu līmenis: pieci, atvērtais vai dubultais četrinieks, 4-3, 3-3, četrinieks, atvērtais trijnieks.
Punktiem pieskaita arī visus 5 rūtiņu logus, kuros nav pretinieka akmeņu: jo vairāk savu akmeņu logā, jo vairāk
punktu.

## Gājiena izvēle (`get_move`)

1. Ja var uzvarēt (pieci), uzvar.
2. Ja pretinieks nākamajā gājienā var uzvarēt, bloķē.
3. Ja var izveidot atvērto vai dubulto četrinieku, to dara: tas uzvar pēc diviem gājieniem.
4. **VCF** (*victory by continuous fours*): bots meklē virkni no četriniekiem, kur pretiniekam katru reizi jābloķē
   vienā konkrētā rūtiņā, līdz rodas atvērtais četrinieks vai pieci. Meklēšana līdz 6 četriniekiem, ar laika limitu.
5. Gājiens 4-3 (četrinieks un atvērtais trijnieks vienlaikus) uzvar nākamajā gājienā.
6. Citādi bots ņem 10 labākās rūtiņas pēc `uzbrukums + 0,9 · aizsardzība`. Ja pretiniekam ir atvērtais trijnieks,
   4-3 vai 3-3, pievieno visas aizsardzības rūtiņas un savus četriniekus (pretuzbrukumu).
7. Katru kandidātu pārbauda vienu pretinieka gājienu dziļāk: ja pēc tā pretinieks var izveidot atvērto četrinieku,
   4-3 vai 3-3, kandidāts saņem lielu sodu.
8. Labākajiem 6 kandidātiem pārbauda, vai pēc tiem **pretiniekam ir VCF**. Pirmo kandidātu bez pretinieka VCF
   izvēlas.

Laika budžets ir 0,28 s gājienam (VCF meklēšanai līdz 40 % no tā). Ja laiks beidzas, bots atgriež labāko līdz tam
atrasto gājienu.

## Swap2

- `swap2_propose`: X (7, 7), X (7, 9) un O (8, 8). Divi X ar atstarpi, O starp tiem pa diagonāli, un nākamais gājiens
  ir O, tāpēc pozīcija ir aptuveni līdzsvarota.
- `swap2_respond`: bots izspēlē vienu O gājienu ar savu algoritmu un salīdzina, cik daudz 5 rūtiņu logu ar akmeņiem
  ir O un X. Ja O ir skaidri labāk, `TAKE_O`, ja X — `TAKE_X`. Ja gandrīz vienādi, `PLACE_TWO`: pieliek X tur, kur
  tas X dod vismazāk, un O labākajā vietā O, un krāsu izvēlas pretinieks.
- `swap2_final_choice`: tas pats novērtējums piecu akmeņu pozīcijai, izvēlas krāsu ar lielāku vērtību.

## Rezultāti

`python tic-tac-toe/Nikita/bot.py 4` (4 partijas pret katru testa botu, mainot, kurš sāk):

| Pretinieks | Rezultāts |
|---|---|
| Test1 „IQ 1” | 4 : 0 |
| Test2 „GreedyAI 2” | 4 : 0 |
| Test3 „Iterative Negamax” | 4 : 0 |
| Test4 „Peteris v1” | 0 : 4 |

Pret visiem 11 citiem turnīra botiem (2 partijas ar katru, laika budžets 0,28 s): **14,5 punkti no 22**.
Abas partijas zaudē pret Peteris v1, zanythegreat un Zans, vienu pret Klāvs Top 1 (v2), neizšķirts un uzvara pret
Strategiskais Zirneklis, pārējos uzvar abas reizes. 399 gājienos lēnākais bija **0,201 s**, neviens nav virs 0,5 s.
(Ar iepriekšējo budžetu 0,33 s lēnākais gājiens bija 0,385 s, tāpēc budžetu samazināju.) Tehnisko zaudējumu nav.

Test4 meklē dziļāk (pārlase ar transpozīciju tabulu, 0,7 s gājienam) un redz draudu virknes ar trijniekiem (VCT),
ko mans bots neredz: mans bots pretinieka draudus pārbauda tikai vienu gājienu dziļāk un VCF tikai ar četriniekiem.
