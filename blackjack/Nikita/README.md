# Blackjack bots NikitaHiLo

Bots spēlē pēc pamatstratēģijas un skaita kārtis ar Hi-Lo metodi. Viss kods ir failā `bot.py`,
tikai Python standarta bibliotēka.

```powershell
python blackjack/Nikita/bot.py           # pārbaude: 200 000 partiju pret dīleri, rezultāts un laiks
python blackjack/tournament_cli.py       # turnīrs ar visiem botiem
```

## Kāršu skaitīšana (Hi-Lo)

- Kārtis 2–6 dod +1, 7–9 dod 0, desmitnieki un dūži dod −1. Visu `history` kāršu summa ir **tekošais skaits**.
- **Patiesais skaits** = tekošais skaits / atlikušo kavu skaits. Dala tāpēc, ka +6 vienā atlikušajā kavā nozīmē daudz
  vairāk lielo kāršu nekā +6 trīs kavās.
- `place_bet` saņem `decks_remaining`. `decide_action` to nesaņem, tāpēc `place_bet` no `len(history)` un
  `decks_remaining` aprēķina kavu skaitu kurpē (4), un `decide_action` atlikušās kavas rēķina kā
  `kavas − len(history) / 52`.

## Likme

| Patiesais skaits | < 1 | 1 | 2 | 3 | ≥ 4 |
|---|---:|---:|---:|---:|---:|
| Likme (žetoni) | 10 | 20 | 40 | 60 | 80 |

Likme nekad nav lielāka par 1/10 no žetoniem un vienmēr ir robežās `[10, min(200, bankroll)]`.

## Pamatstratēģija

Tabulas `HARD`, `SOFT` un `PAIRS` ir parastā pamatstratēģija 4 kavām, kad dīleris stāv uz mīkstā 17 un pēc dalīšanas
drīkst dubultot. Atšķirība: šajā turnīrā dīleris savu Blackjack atklāj tikai beigās, un tas paņem arī dubultoto un
dalīto likmi. Tāpēc bots pret dīlera 10 un dūzi nedubulto 10 un 11 un nedala 8,8, bet pret dūzi nedala A,A.

## Indeksu spēles (novirzes pēc patiesā skaita)

| Roka | Dīleris | Darbība |
|---|---|---|
| 16 | 10 | stāv, ja TC ≥ 0 |
| 15 | 10 | stāv, ja TC ≥ 4 |
| 16 | 9 | stāv, ja TC ≥ 5 |
| 12 | 2 / 3 | stāv, ja TC ≥ 3 / 2 |
| 12 | 4 / 5 / 6 | ņem, ja TC < 0 / −2 / −1 |
| 13 | 2 / 3 | ņem, ja TC < −1 / −2 |
| 9 | 2 / 7 | dubulto, ja TC ≥ 1 / 3 |
| 10,10 | 5 / 6 | dala, ja TC ≥ 5 / 4 |

Kad kurpē palikušas daudz lielo kāršu, dīleris biežāk pārsniedz 21, tāpēc ir izdevīgāk stāvēt ar vāju roku.

## Rezultāti

`python blackjack/Nikita/bot.py` (200 000 partiju, sēkla 42): **+0,33 %** uz katru likto žetonu (+0,07 žetoni
partijā), lēnākais izsaukums ~13 ms, nelegālu atbilžu nav.

`python blackjack/tournament_cli.py --turniri 20 --seed 1` (11 boti): 4 uzvaras (dalīta 1. vieta pēc uzvarām),
vidēji 996 žetoni, neviena izstāšanās un kļūda, lēnākais izsaukums 1,4 ms.

100 partijās kāršu skaitīšanas priekšrocība ir maza salīdzinājumā ar nejaušību, tāpēc viena turnīra uzvarētājs lielā
mērā ir veiksmes jautājums.
