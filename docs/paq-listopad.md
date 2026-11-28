# Kdy v listopadu vysílali Život k nezaplacení?

Všechny čtyři listopadové rozhovory s Danielem Prokopem jsme našli v jedenácté hodině ve vysílání Radiožurnálu. Ve stejných hodinových nahrávkách ČRo Plus se jejich obsah nepotvrdil. Stránka pořadu přitom uvádí obě stanice. Pro jiné vysílací časy tato kontrola nic nerozhoduje. [Katalog pořadu ČRo](https://plus.rozhlas.cz/zivot-k-nezaplaceni-8742595/o-poradu) · [Archiv pořadu](https://www.mujrozhlas.cz/zivot-k-nezaplaceni)

| Středa | Téma | Stejný posun šesti úryvků v hodině Radiožurnálu | Nejvyšší podobnost na Plusu |
| --- | --- | ---: | ---: |
| 4. 11. | [Financování obcí](https://www.mujrozhlas.cz/rapi/view/episode/a4c9abb8-1119-3252-883a-082dd2ebc0dc) | +325,6 s | 0,235 |
| 11. 11. | [České vysoké školy](https://www.mujrozhlas.cz/rapi/view/episode/92a77e1c-f418-32df-acb2-dad19a7d5271) | +369,8 s | 0,217 |
| 18. 11. | [Přijímací řízení na střední školy](https://www.mujrozhlas.cz/rapi/view/episode/74673f18-f4e8-3e11-87e0-829349e79dcb) | +315,7 s | 0,272 |
| 25. 11. | [Zdanění práce a majetku](https://www.mujrozhlas.cz/rapi/view/episode/84b3d306-b431-3673-bc9e-998ff209a311) | +347,1 s | 0,243 |

Pro každý podcast jsme vzali šest osmivteřinových úryvků od sekund 45, 150, 360, 540, 720 a 900. Každý jsme srovnali s celou hodinou obou stanic ze stejného dne. Hodnotili jsme podobnost časového průběhu spektra ve 24 pásmech, s krokem 0,1 sekundy. Všech šest nezávisle nalezených pozic na Radiožurnálu mělo v každém dílu na desetinu sekundy totožný posun vůči podcastu. Na Plusu byly nejlepší shody slabé a na vzájemně nesouvisejících pozicích. Posun udává rozdíl času v souborech. Podcast může mít vlastní náběh či upoutávku, takže z této hodnoty neodvozujeme přesný počátek rozhovoru. [Všech 48 jednotlivých porovnání a odkazy na původní hodinové nahrávky](../data/research/airtime/paq-audio-2026-11.csv)

V denním programu Plusu byla po jedenácté uvedena zpravodajská relace. Na ni navazovaly 4. a 18. listopadu pořady Na Východ! a 11. a 25. listopadu Přes Atlantik. [4. listopad](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/04/plus.json) · [11. listopad](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/11/plus.json) · [18. listopad](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/18/plus.json) · [25. listopad](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/25/plus.json)

**Stanovisko instituce.** Návrh PAQ Research na ekonomické ose je +1. PAQ je spoluautorem reformy, která má podle modelu snížit zdanění práce a v součtu vybrat o 73 miliard Kč více než systém roku 2024. Tento výsledek odpovídá zhruba jednomu procentu HDP. Návrh je v redakčním posouzení. [Studie, oddíl 1.5.4](https://chytrejsidane.cz/Studie_Chytrejsi_dane.pdf#page=51) · [Vydání studie](https://idea.cerge-ei.cz/zpravy/chytrejsi-dane-navrh-reformy-pro-odolne-a-prosperujici-cesko)

**Zmínka ve vysílání.** V epizodě Peníze a vliv z 24. listopadu ČRo odkazuje na propočty PAQ. Jako hosta uvádí právníka a v reportáži cituje i ekonoma z IDEA a prezidenta Svazu průmyslu a dopravy. Pro PAQ odtud plyne odkaz na výzkum, nikoli doložený čas jejího mluvčího. [ČRo Plus](https://plus.rozhlas.cz/zamestnanec-nebo-osvc-skaceme-do-toho-po-hlave-a-nevime-ani-kam-varuje-pravnik-9658331)


### Zopakování kontroly

Nástroj `scripts/compare_audio.py` bere dva místní zvukové soubory. Pro každý úryvek vypíše nejlepší nalezený čas, rozdíl proti zdrojové nahrávce a podobnost. Pro jednu listopadovou epizodu použijte po stažení epizody a obou archivních hodin tyto příkazy.

```sh
python3 scripts/compare_audio.py epizoda.mp3 plus-11.mp3
python3 scripts/compare_audio.py epizoda.mp3 radiozurnal-11.mp3
```

U řízené kontroly s řečí nebo měnícím se signálem vloženým za sedm sekund úvodu je očekávaný posun +7,0 s. Uložená listopadová měření používají šest časů uvedených výše.
