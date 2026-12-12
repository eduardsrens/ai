# Ceļa zīmju atpazīšana (GTSRB) — Nikita

Savs konvolūcijas tīkls (PyTorch), trenēts no nulles. Noteikumi: [RULES.md](../RULES.md).
Visi grafiki ar numuriem un secinājumiem: **[report/report.html](report/report.html)**.

**Rezultāts testa kopā (12 630 attēli): accuracy 99,14 %, macro F1 0,9874** (108 kļūdas).

## Palaišana

```powershell
pip install torch numpy pandas pillow matplotlib scikit-learn
python signs/Nikita/live.py        # grafiskā vide: ātrs treniņš tiešraidē (~1 min ar GPU)
python signs/Nikita/train.py       # visi eksperimenti, labākā modeļa svari (~15 min ar GPU, pirmajā reizē +8 min attēlu ielādei)
python signs/Nikita/evaluate.py    # gala vērtējums testa kopā un report/report.html
```

Datus lejupielādē kopīgais `load_data.py`. Izgrieztos 32×32 attēlus `train.py` saglabā kešā `signs/Nikita/data/*.npz`,
svarus — `signs/Nikita/data/best_model.pt`. Mape `data/` ir `.gitignore`, repozitorijā tās nav.
Bez GPU viss strādā arī uz CPU, tikai lēnāk.

## Faili

| Fails | Nozīme |
|---|---|
| `common.py` | Attēlu ielāde (izgriešana pēc `Roi`, 32×32, kešs), modeļi, augmentācija, treniņa cikls |
| `live.py` | Grafiskā vide: `train_df.iloc[::8]` (3923 attēli), 8 epohas, līknes un 9 validācijas zīmes |
| `train.py` | 6 eksperimenti, izvēle pēc validācijas, svari, `report/experiments.json`, `report/fig1_liknes.png` |
| `evaluate.py` | Testa kopa (vienreiz, labākajam modelim), pārējie grafiki un `report/report.html` |

## Grafiskā vide (`live.py`)

Logs atveras uzreiz. Kamēr ielādējas attēli, virsrakstā redzams progress. Tad tīkls trenējas 8 epohas, un logs
atjaunojas pats:

- **Loss**: treniņa loss pa batch (tieva līnija) un validācijas loss katras epohas beigās.
- **Precizitāte**: treniņa un validācijas precizitāte pa epohām.
- **9 validācijas zīmes** (nejaušas, seed = 42) ar modeļa minējumu un pārliecību; zaļš rāmītis — pareizi,
  sarkans — kļūda. Pēc 1. epohas daudzi rāmīši ir sarkani, pēc 3.–4. epohas gandrīz visi zaļi.
- Virsrakstā: epoha, batch, validācijas precizitāte un laiks.

Ar GTX 1050 Ti darbs beidzas ~45 sekundēs, validācijas precizitāte ~96 %. Testa kopu `live.py` nelieto.

## Sagatavošana un modelis

- **Validācija**: `split_train_val` (dala pa sērijām, seed = 42): treniņam 31 379, validācijai 7 830 attēli.
- **Attēli**: izgriezti pēc `Roi` rāmīša, samazināti līdz 32×32, normalizēti ar treniņa kopas kanālu vidējo un
  standartnovirzi (normalizācija ir modeļa iekšā, tāpēc `live.py` un `evaluate.py` to nevar aizmirst).
- **Bāzes modelis (E1, E2)**: Conv(32) → MaxPool → Conv(64) → MaxPool → Dense(128) → 43.
- **Dziļākais modelis (E3–E6)**: 3 bloki pa 2 Conv 3×3 (32, 64, 128 filtri) ar MaxPool, tad Dense(256) → 43.
  Pēc izvēles BatchNorm pēc katras konvolūcijas un Dropout pirms pilnīgi savienotajiem slāņiem.
- **Augmentācija** (uz GPU): pagrieziens ±12°, mērogs 0,9–1,1, nobīde ±10 %, gaišums un kontrasts 0,7–1,3.
  **Spoguļošanu nelietoju**: „Pa labi” kļūtu par „Pa kreisi”.
- Adam, lr = 0,001, batch 128, seed = 42 (inicializācija, sajaukšana un augmentācija).

## Eksperimenti

Visi salīdzināti **validācijas** kopā. Katrā eksperimentā saglabāju epohu ar augstāko validācijas precizitāti.
„Mazākais val. loss” — epoha, pēc kuras validācijas loss vairs nekrītas: tur sākas pārmācīšanās
([1. att.](report/report.html#f1)).

| Kods | Eksperiments | Epohas | Mazākais val. loss | Labākā epoha | Validācija, % |
|---|---|---:|---:|---:|---:|
| E1 | Bāze: 2 Conv2D, viss attēls 32×32 | 12 | 12. | 10. | 93,19 |
| E2 | + zīme izgriezta pēc `Roi` | 12 | 7. | 7. | 94,96 |
| E3 | Dziļāks: 3 bloki pa 2 Conv2D | 12 | 5. | 11. | 96,31 |
| E4 | + BatchNorm | 12 | 7. | 7. | 98,75 |
| E5 | + Dropout 0,3, augmentācija, kosinusa lr, 20 epohas | 20 | 6. | 6. | 99,23 |
| **E6** | **+ klašu svari** | 20 | 14. | 16. | **99,32** |

Labākais pēc validācijas ir **E6**. Tikai tas tika pārbaudīts testa kopā: **accuracy 99,14 %, macro F1 0,9874**.

## Secinājumi

1. **`Roi` izgriešana** (E1 → E2, +1,8 pp): bez tās lielu daļu 32×32 attēla aizņem fons, un pati zīme ir sīka.
2. **Dziļāks tīkls** (E2 → E3, +1,4 pp): 6 konvolūcijas redz lielākas formas (simbolus zīmes iekšā), ne tikai malas.
3. **BatchNorm** ir lielākais uzlabojums (E3 → E4, +2,4 pp): normalizē katra slāņa izejas, tāpēc treniņš ir
   stabilāks un ātrāks. Taču bez augmentācijas treniņa loss jau 5. epohā ir praktiski 0 un treniņa precizitāte
   100 %: tīkls iegaumē treniņa sērijas ([1. att.](report/report.html#f1)).
4. **Augmentācija + Dropout** (E4 → E5, +0,5 pp): treniņa attēli katru epohu ir mazliet citi, tāpēc iegaumēt ir
   grūtāk; treniņa un validācijas loss paliek tuvu viens otram.
5. **Klašu svari** (E5 → E6, +0,1 pp): retām klasēm (180 attēli) kļūda sver vairāk. Uzlabojums mazs, bet tas palīdz
   tieši macro F1, kur katra klase sver vienādi.
6. **Pārmācīšanās** E1–E4 sākas pēc 5.–7. epohas: validācijas loss vairs nekrītas, lai gan treniņa loss krītas
   10–100 reizes zemāk. Mazināju ar augmentāciju, Dropout un labākās epohas saglabāšanu.
7. **Accuracy vs macro F1**: accuracy 99,14 %, bet macro F1 0,987, jo vājākās klases ir mazas: „Bīstami
   pagriezieni” (F1 0,897, 270 treniņa attēli) un „Apļveida kustība” (0,926). Accuracy tās gandrīz neietekmē,
   macro F1 — ietekmē ([3. tabula atskaitē](report/report.html#f3)).

## Biežāk jauktās zīmes

No [3. att.](report/report.html#f3) (kļūdu matrica 43 × 43):

| Patiesā | Modelis teica | Reizes | Kāpēc (apskatot attēlus) |
|---|---|---:|---|
| Galvenais ceļš | Apļveida kustība | 12 | Gandrīz tikai 2 fiziskas zīmes: viena pārgaismota (dzeltenais kļuvis zilgans) ar koka stumbru priekšā, otra ļoti izplūdusi |
| Bīstami pagriezieni | Citas briesmas | 11 | Viena sērija: pārgaismots trijstūris, sarkanās malas gandrīz nav; līkumotā bulta 32×32 izskatās kā vertikāla svītra, tāpat kā „!” |
| Citas briesmas | Luksofors | 9 | Kustībā izplūduši kadri: „!” izplūst garā vertikālā plankumā, tāds ir arī luksofora simbols |
| 60 km/h | 80 km/h | 6 | Atšķiras tikai pirmais cipars; tumšos attēlos 6 un 8 apaļās formas sakrīt |
| 120 km/h | 80 km/h | 5 | Tāpat: viena ātruma zīme ar citu skaitli |

## Kļūdu analīze: 3 pārliecinātākās kļūdas

Attēli: [5. att.](report/report.html#f5). Skaidrojumus rakstīju pats, apskatot attēlus.

1. **`Test/07330.png`: 100 km/h → modelis 120 km/h (100,0 %)**, 39×40 px.
   Zīme nofotografēta pretgaismā: fons ir gaišas debesis, bet pati zīme gandrīz melna, un cipari saplūst vienā
   tumšā laukumā. 100 un 120 atšķiras tikai ar vidējo ciparu, kas šeit nav salasāms. Modelis redz „apaļa ātruma
   zīme ar trim cipariem” un izvēlas 120. Arī cilvēks šo attēlu bez konteksta salasītu ar grūtībām.
2. **`Test/02494.png`: 50 km/h → modelis 30 km/h (100,0 %)**, 42×48 px.
   Tumšs, izplūdis nakts kadrs ar sarkanīgu tonējumu; virs zīmes redzami citu zīmju atspīdumi. Cipara 5 augšējā
   horizontālā svītra nav redzama, bet apakšējā daļa 5 un 3 ir vienāda, tāpēc 50 izskatās pēc 30.
3. **`Test/05934.png`: Galvenais ceļš → modelis Apļveida kustība (99,7 %)**, 72×72 px.
   Zīmei priekšā pa diagonāli iet koka stumbrs, un attēls ir pārgaismots: dzeltenais rombs kļuvis bāli zilgans.
   Modelis liektu baltu joslu uz gaiša, zilgana fona sajauc ar apļveida kustības zīmes baltajām bultām uz zila fona.
   Tā pati fiziskā zīme testa kopā ir vairākos kadros, tāpēc šis pāris ir biežākais tabulā augstāk.

Visām trim kļūdām pārliecība ir gandrīz 100 %: tīkls ar softmax „neprot” pateikt „nezinu”. Tās nav nejaušas kļūdas,
bet attēli, kuros izšķirošā detaļa (cipars, krāsa) ir pazudusi.

## Filtru redze

[4. att.](report/report.html#f4): STOP zīme un 8 pirmā konvolūcijas slāņa feature maps. Daļa filtru reaģē uz malām
noteiktā virzienā (augšējā mala, kreisā un apakšējā mala), viens — uz visu sarkano laukumu (krāsu), un vēl daži izceļ
burtu kontūras. Pirmais slānis redz tikai vienkāršas malas un krāsas; formas un simbolus no tām saliek nākamie slāņi.

## Aizstāvēšanai

- **Konvolūcijas slānis**: katrs filtrs ir mazs 3×3 svaru logs, ko pabīda pa visu attēlu; izejā ir karte, kur filtrs
  „atrada” savu rakstu (malu, krāsu). Tie paši svari visā attēlā, tāpēc zīmi atpazīst jebkurā vietā.
- **Kāpēc nedrīkst dalīt nejauši pa attēliem**: katra zīme ir nofotografēta ~30 reizes pēc kārtas. Ja kadri no vienas
  sērijas ir gan treniņā, gan validācijā, modelis validācijā redz gandrīz to pašu attēlu, un precizitāte ir maldīgi
  augsta. `split_train_val` dala pa sērijām.
- **Kāpēc ar accuracy nepietiek**: klases ir no 180 līdz 1800 attēliem. Modelis, kas slikti atpazīst mazu klasi,
  accuracy gandrīz nesamazina, bet macro F1 (visu klašu F1 vidējais) to parāda.
