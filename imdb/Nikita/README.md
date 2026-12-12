# IMDB sentimenta klasifikators (Nikita)

Modelis pēc filmas atsauksmes teksta nosaka, vai tā ir pozitīva (1) vai negatīva (0).
Grafiskā atskaite: [report/report.html](report/report.html).

```powershell
pip install datasets scikit-learn matplotlib pandas pyarrow
python imdb/Nikita/nikita_imdb.py                 # eksperimenti, gala modelis, grafiki, atskaite (ap 6 min)
python imdb/Nikita/nikita_imdb.py --interactive   # ieraksti savu atsauksmi
```

Datus lejupielādē kopīgais `imdb/load_data.py` (programma pati pievieno mapi `imdb/` ceļam `sys.path`). Dati un
uztrenētais modelis (`imdb/Nikita/data/model.pkl`) ir mapēs `data/`, ko Git ignorē.

## Gala rezultāts (testa kopa, 25 000 atsauksmju)

| Modelis | Accuracy | F1 |
|---|---:|---:|
| Bāze E1: TF-IDF vārdi + loģistiskā regresija | 88,66 % | 88,68 % |
| **Gala E6c: 1–3 grammas, sublinear_tf, LogReg C = 10** | **90,96 %** | **90,96 %** |

ROC AUC 0,969. Kļūdu matrica: pareizi 11 367 negatīvas un 11 372 pozitīvas, 1133 negatīvas nosauktas par
pozitīvām, 1128 pozitīvas par negatīvām.

## Darba gaita

1. **Izpēte un attīrīšana.** Programma parāda 4 nejaušus treniņa ierakstus pirms un pēc attīrīšanas. `clean_text`
   atšifrē HTML simbolus (`&amp;`), izmet tagus (`<br /><br />`), pārvērš mazajos burtos un saspiež atstarpes.
   Vārdi ar apostrofu paliek kopā (`don't`, `isn't`), lai noliegums nepazustu.
2. **Teksts → skaitļi.** `TfidfVectorizer` katrai atsauksmei izveido vektoru, kurā katrs vārds (vai frāze) ir viena
   koordināta. Vērtība = cik bieži vārds ir šajā atsauksmē (TF) × cik rets tas ir visās atsauksmēs (IDF). Vārds
   „the” ir visur, tāpēc tā IDF ir mazs; „masterpiece” ir rets un spēcīgs. Vektors ir retināts: no ~750 000
   koordinātām atsauksmē ir tikai daži simti ne-nulles.
3. **Modelis.** Loģistiskā regresija katram vārdam iemācās svaru (1. att. atskaitē). Atsauksmes vērtība ir visu tās
   vārdu TF-IDF × svars summa, un `predict_proba` to ar sigmoīdu pārvērš varbūtībā 0–1.
4. **Eksperimenti.** Treniņa datus sadalu 20 000 treniņam un 5 000 validācijai (sēkla 42). Visi eksperimenti
   salīdzināti **validācijas** kopā; testa kopu izmantoju tikai vienreiz gala modelim.
5. **Gala modelis.** Labākais loģistiskās regresijas variants pēc validācijas F1 pārtrenēts ar visiem 25 000.
   LinearSVC izvēlē nepiedalās, jo tam nav `predict_proba`, bet interaktīvajai pārbaudei vajag varbūtību.

## Eksperimenti (validācijas kopa)

| Kods | Eksperiments | Accuracy | F1 | Vārdnīca |
|---|---|---:|---:|---:|
| E1 | Bāze: vārdi (1-grammas) + LogReg | 88,36 % | 88,53 % | 74 011 |
| E2 | + bigrammas (1, 2), `min_df=2` | 88,74 % | 88,85 % | 368 558 |
| E3a | bigrammas, `max_features=5000` | 88,10 % | 88,23 % | 5 000 |
| E3b | bigrammas, `max_features=20000` | 88,80 % | 88,91 % | 20 000 |
| E3c | bigrammas, `max_features=50000` | 89,06 % | 89,19 % | 50 000 |
| E4a | bigrammas + `stop_words="english"` | 88,24 % | 88,53 % | 254 743 |
| E4b | bigrammas + stop-vārdi, bet paturot not/no/never u. c. | 88,58 % | 88,81 % | 259 184 |
| E5a | bigrammas + Naive Bayes | 88,34 % | 88,25 % | 368 558 |
| E5b | bigrammas + LinearSVC | 90,00 % | 90,11 % | 368 558 |
| E6a | bigrammas + `sublinear_tf` + LogReg C = 4 | 89,90 % | 90,00 % | 368 558 |
| E6b | bigrammas + `sublinear_tf` + LogReg C = 10 | 90,18 % | 90,27 % | 368 558 |
| **E6c** | **1–3 grammas + `sublinear_tf` + LogReg C = 10** | **90,52 %** | **90,61 %** | 756 302 |

## Secinājumi

- **Bigrammas** (+0,4 pp): modelis redz frāzes „not good”, „the worst”, „waste of”, nevis tikai atsevišķus vārdus.
- **Vārdnīcas izmērs:** 5 000 pazīmju ir par maz (88,1 %), 50 000 ir labāk par visām 368 558 (89,1 pret 88,7) pie
  C = 1, jo retās bigrammas ar C = 1 rada troksni. Kad regularizācija ir vājāka (C = 10), pilnā vārdnīca kļūst noderīga.
- **Stop-vārdi pasliktina** (88,2 pret 88,7): angļu sarakstā ir „not”, „no”, „never”, „nothing”, un bez tiem
  „not good” kļūst par „good”. Ja noliegumus patur (E4b), zaudējums ir mazāks, bet uzlabojuma vienalga nav.
- **Naive Bayes** ir vājāks par loģistisko regresiju: tas pieņem, ka vārdi ir neatkarīgi, un viena bieža vārda
  ietekmi saskaita daudzas reizes.
- **`sublinear_tf` un C = 10** dod lielāko pieaugumu (+1,4 pp pret E2): `sublinear_tf` vārda biežumu ņem kā
  1 + log(tf), lai garā atsauksmē 10 reizes atkārtots vārds nesver 10 reizes vairāk. C ir apgriezts regularizācijas
  stiprums: lielāks C ļauj modelim izmantot vairāk reto frāžu.
- Trigrammas (E6c) dod vēl +0,3 pp.

## Interaktīvā pārbaude

`--interactive` prasa ierakstīt atsauksmi un parāda varbūtību (`predict_proba`) un vārdus, kas visvairāk ietekmēja
lēmumu. Piemēri:

| Atsauksme | P(pozitīva) |
|---|---:|
| This movie was not good at all. | 5,2 % |
| I expected a masterpiece, but it was a waste of two hours. | 10,1 % |
| Not bad, actually pretty fun! | 23,2 % (kļūda) |

Pēdējā kļūda rāda modeļa vājumu: „bad” ir viens no spēcīgākajiem negatīvajiem vārdiem, bet „not bad” īsā tekstā
modelis nesaprot kā uzslavu.

## 3 pārliecinātākās kļūdas testa kopā

Atskaitē tās parādītas ar iekrāsotiem vārdiem (teksta „rentgens”).

**1. Testa #4118, patiesībā negatīva, modelis 99,4 % pozitīva.** „This is definitely one of the best Kung fu movies
in the history of Cinema… Chuck… is a great actor… a masterpiece!” Visā tekstā ir tikai uzslavas: „best”, „great”,
„masterpiece”, „well done”. Autors tomēr filmai deva ≤ 4/10, tātad tā ir **ironija**: Čaka Norisa agrīna B kategorijas
filma, un „lielisks aktieris” un „scenārijs ir labi uzrakstīts” ir joks. Ironiju var saprast tikai, zinot kontekstu
(kas ir Čaks Noriss un kāda ir filma), bet modelis redz tikai vārdus un to svarus.

**2. Testa #15208, patiesībā pozitīva, modelis 0,8 % pozitīva.** Atsauksme gandrīz visa ir kritika:
„disappointment”, „silly clichés”, „insulting”, „ridiculous”, „the acting was pretty horrible”, „pretty bad”. Tikai
beigās autors uzslavē tehnisko pusi un mūziku („technically… really good”, „soundtrack was great”), un tomēr filmai
deva ≥ 7/10. Šeit **teksts neatbilst vērtējumam**: pēc teksta arī cilvēks teiktu, ka atsauksme ir negatīva. Modelis
skaita vārdus, un negatīvo ir daudz vairāk.

**3. Testa #6245, patiesībā negatīva, modelis 99,1 % pozitīva.** Garā atsauksme par filmu „Killshot” lielākoties
uzskaita **citas** filmas un aktieru agrākās lomas: „powerful dramatic performance in The Wrestler”, „equally
wonderful Eastern Promises”, „incredible performances in Unfaithful”, „his last few were enjoyable”. Modelis nezina,
uz kuru filmu attiecas uzslava, un visus šos pozitīvos vārdus pieskaita „Killshot”. Par pašu filmu teikts tikai
„almost as good” un „worth a 3-4 dollar rental”, kas ir remdena uzslava, bet autors deva ≤ 4/10.

Kopīgais: vārdu maiss (bag of words) neredz, **par ko** ir vārds (cita filma), **kā** tas domāts (ironija) un vai
autora vērtējums vispār atbilst tekstam.
