# Game of Life (Nikita)

Konveja šūnu automāts ar `pygame`: krāsaina smilšu kaste un paša izdomāts režīms **Colony Battle** (koloniju cīņa).
Spēles saskarne ir angļu valodā. Galvenajā izvēlnē ir ekrāns **How to Play** ar noteikumiem.

## Palaišana

```powershell
pip install -r game-of-life/Nikita/requirements.txt
python game-of-life/Nikita/game_of_life.py
```

## Noteikumi

Katrai šūnai ir 8 kaimiņi, un visas šūnas pāriet uz nākamo paaudzi vienlaikus:

- tukša šūna ar tieši 3 dzīviem kaimiņiem atdzimst;
- dzīva šūna ar 2 vai 3 dzīviem kaimiņiem paliek dzīva, citas mirst.

## 1. režīms: Sandbox (smilšu kaste)

- **Kreisā peles poga** zīmē šūnas, **labā** dzēš. Otas izmēru maina ar peles ritenīti.
- 11 krāsas un „varavīksne”: taustiņi 1–0 vai klikšķis uz paletes.
- Gatavas figūras: Glider, Spaceship, Blinker, Block, R-pentomino, Acorn, Diehard, Pulsar, Glider Gun.
  Figūru izvēlas ar `Tab` (`Shift+Tab` — atpakaļ) vai klikšķi, `Q` / `E` to pagriež, `F` apgriež spoguļattēlā.
- Atstarpe — sākt / apturēt, `N` vai `→` — viens solis, `=` / `-` — ātrums (1–60 paaudzes sekundē),
  `R` — nejauši aizpildīt, `C` — notīrīt, `Esc` — atpakaļ uz izvēlni.
- **Jaundzimušo krāsa** (paša ideja): jauna šūna manto trīs vecāku krāsu. Režīmā *Mix* krāsas sajaucas,
  režīmā *Majority* ņem vairākuma krāsu (pārslēdz ar `M`).
- Laukuma malas (`W`): *Wrap* — pretējās malas savienotas (tors), *Wall* — mala ir siena. Režģis — `G`.
- Saglabāšana un ielāde (`S` / `L`) failā `saves/sandbox.json`.

## 2. režīms: Colony Battle (paša izdomāts)

Sacensības diviem spēlētājiem pie viena datora vai spēlētājam pret datoru.

1. Katrs spēlētājs **slepeni** izvieto līdz 70 šūnām savā laukuma pusē. Var likt pa vienai šūnai vai gatavas
   figūras; figūra maksā tik šūnu, no cik tā sastāv.
2. Tad 500 paaudzes darbojas parastā „Dzīve”.
3. Jaundzimusī šūna saņem **vairākuma krāsu** no saviem trim vecākiem. Tāpēc kolonijas saduras un pārkrāso
   viena otras šūnas.
4. Uzvar tas, kuram pēc 500 paaudzēm ir vairāk šūnu (vai kurš pretinieku iznīcina agrāk).

Labajā pusē redzams rezultāts, spēku attiecības josla un koloniju lieluma grafiks; tiek skaitīts sērijas rezultāts.
Dators savas figūras izvieto pats: glaiderus, kosmosa kuģus un dažreiz Gospera lielgabalu, kas vērsti pret spēlētāju.
