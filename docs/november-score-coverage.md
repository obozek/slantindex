# Podklady za 29. října až 27. listopadu 2026

Denní program ČRo Plus obsahuje 2 594 položek ve 30 pražských dnech. [Katalog nahrávek](../data/research/broadcasts/) spojuje 385 různých dílů s 960 termíny. U 192 dílů a 498 termínů evidujeme externího hosta či komentátora. Ve 19 pořadech jde celkem o 211 různých lidí a 12 667 odhadovaných minut. Čas v pořadu s nedoloženým složením panelu či délkou příspěvku zůstává nepřidělený.

| Ukazatel | Ekonomická osa | Kulturní osa |
| --- | ---: | ---: |
| Schválené minuty | 0 | 0 |
| Minuty s použitelným návrhem | 1 336,5 | 1 281,17 |
| Různí hosté s návrhem | 30 | 27 |
| Vystoupení s návrhem v ověřených premiérách | 34 | 31 |
| Podíl minut s návrhem | 10,55 % | 10,11 % |
| Do hranice 60 % při schválení návrhů zbývá minut | 6 263,7 | 6 319,03 |

Publikační hranice je 7 600,2 minut na osu. Doložená příslušnost k organizaci připadá na 6 270,67 externích minut. I kdyby všechny uvedené instituce získaly skóre, chybělo by 1 329,53 minut. Výsledek nelze dopočítat přiřazením nuly dosud nezařazeným lidem. Nula vyžaduje doložený středový postoj.

Kulatý stůl 9. listopadu měl tři účastníky. V padesátiminutovém termínu dostává každý 16 minut a 40 sekund. SPD a Motoristé pozvání odmítli a za tento díl mají nulu výskytů. [Seznam hostů přímo u vysílatele](https://radiozurnal.rozhlas.cz/jak-vypada-nova-koncepce-armady-a-kolik-penez-melo-jit-na-obranu-poslechnete-si-9655409)

[Termíny, minuty a oba zdrojové odkazy](../data/research/airtime/2026-11-27.csv) · [Součty podle pořadu a organizace](../data/research/windows/2026-11-27.json) · [Zastoupení organizací](november-organization-research.md) · [Ověření pořadu PAQ v hodinových nahrávkách](paq-listopad.md) · [Metodika](../METHODOLOGY.md)

## Ověření z veřejné SQLite databáze

Po sestavení webu otevřete `site/dist/slantindex.sqlite`. Pro součet minut, 60% publikační práh a podíl s použitelnými návrhy stačí tyto dotazy.

```sql
SELECT COUNT(*) AS terminy, SUM(minutes) AS minuty, 0.6 * SUM(minutes) AS prah FROM airtime;
SELECT axis, scenario, scored_minutes, scored_guests, first_appearances, coverage, missing_minutes
FROM research_coverage ORDER BY axis, scenario;
SELECT name, score FROM axis;
```

Řádek `includingProposals` ukazuje dopad případného schválení návrhů platných ke vzniku dílů. Veřejný index čte pouze schválené posudky. Sestavení ze zdrojů popisuje [veřejný datový formát](../docs/public-data.md).

## Hlavní zprávy

Ke všem 45 publicistickým blokům Hlavních zpráv v programu Plusu je přiřazena nahrávka. U každé najdete také stránku Radiožurnálu, kde redakce uvádí hosty a jejich role. Rozhoduje datum a polední či podvečerní vydání. Vydání z 29. října má v podcastovém katalogu další obecnou položku pro tutéž hodinu; v programu ji počítáme jednou. Počet organizací se opírá o představení hostů. V položce s několika po sobě jdoucími rozhovory zůstává délka každého bez ověření hranic nepřidělená. [Všech 45 vazeb mezi termínem, nahrávkou a zdrojem obsazení](../data/research/broadcasts/2026-10-29_2026-11-27_zpravodajstvi.json)

### Koho vysílatel uvedl mezi hosty

V kartách všech 45 vydání uvádí ČRo celkem **140 účastí pod 123 různými jmény**. Ve 40 vydáních redakce vyjmenovala po třech hostech a v pěti po čtyřech. Jde o obsazení podle vysílatele, které zahrnuje také jeho vlastní redaktory. Každá položka `guestCredits` má jméno a kapacitu uvedenou u konkrétního vydání. [Katalog se zdroji obsazení](../data/research/broadcasts/2026-10-29_2026-11-27_zpravodajstvi.json)

Pro sestavení s implementací z PR #2 se z těchto seznamů do `/data.json` přenáší počet `listedGuestCount`. V databázi `/slantindex.sqlite` jej lze ověřit následujícím dotazem. Prázdná hodnota znamená, že seznam pro danou nahrávku chybí.

```sql
SELECT listed_guest_count, count(*) AS vydani
FROM recording
WHERE show = 'Hlavní zprávy – rozhovory a komentáře'
GROUP BY listed_guest_count;
```

V poledním vydání z 27. listopadu jsme dohledali představení i rozloučení u všech tří rozhovorů. Časy v tabulce jsou poslechová okna v samostatném souboru ČRo. Přesun do hodinové nahrávky Plusu má ve všech 149 osmivteřinových sondách stejný posun +607,9 sekundy. Nejnižší podobnost byla 0,915.

| Host | Kde začít hledat představení | Kde začít hledat rozloučení |
| --- | --- | --- |
| Leo Steiner, dotační expert | 1:20–1:32 | 6:54–7:11 |
| Filip Křenek, analytik EUROPEUM | 8:22–8:33 | 15:04–15:18 |
| Jan Šůra, vedoucí právního oddělení dTestu | 15:36–15:47 | 19:23–19:35 |

### Hlasy v Odpoledním Plusu 27. listopadu

Ve třech odpoledních hodinách jsme dohledali deset hlasů. Mezi hosty byli redaktor Hospodářských novin Ondřej Houska, bezpečnostní expert Jiří Šedivý a Kryscina Šyjanok z Kanceláře demokratických sil Běloruska v Česku. Pět dalších vystoupení patřilo komentátorům a zpravodajům ČRo. U každého je k dispozici čas představení v původním zvuku.

Radek Vondráček (ANO) a Petr Sokol (ODS) byli hosty Ranního Plusu. Ve 14. hodině odvysílala moderátorka vybrané části jejich ranních odpovědí před rozhovorem s Ondřejem Houskou. U každého politika bylo ověřeno pět vzájemně se nepřekrývajících osmivteřinových vzorků shodných s ranní hodinou. Prokazují tedy nejméně 40 sekund převzatého zvuku na osobu. Oba sestřihy mají více časových posunů. Jejich celé délky a zbývající hosté bloku vyžadují další kontrolu.

[Zdroje nahrávek, kontrolní součty, poslechová okna a shodné vzorky](../data/research/airtime/plus-hoste-2026-11-27.json). Představení a rozloučení byla vyhledána strojovým přepisem českého zvuku. Jména a role lze ověřit v uvedených úsecích. Pro zopakování porovnání Radka Vondráčka spusťte po stažení obou hodin `python3 scripts/compare_audio.py 14.mp3 08.mp3 --anchors 555 563 571 589 597`. Žádná z těchto časových kontrol sama nemění skóre ani dosud započtené externí minuty.

## Komentáře a další dokumentované pořady

U Názorů a argumentů se podařilo přiřadit nahrávku ke všem 133 termínům. Jde o 30 různých vydání. Do začátku okna spadají i dvě noční reprízy z 28. října. K vydání jsme připojili opakování se shodnou programovou anotací až do dalšího nového dílu. Kde se během víkendu opakuje stejné obecné znění, rozlišuje vydání datum nové relace, moderátor a pořadí repríz. U deseti vydání z 18.–27. listopadu je navíc 40 odkazů na 39 samostatných nahrávek komentářů. Jeden komentář zazněl v popisu dvou vydání. Zdrojem párování je výslovně uvedené téma ve skladbě vydání a odpovídající nahrávka v archivu. Archivní délky souborů jsou v sekundách v tabulce `clip`. Za samostatný díl nepočítáme každý úryvek, který má ČRo ve svém podcastovém kanálu. Bez ověřených délek jednotlivých komentářů ani redakčních rolí se celé vydání nepřipisuje jedné osobě.

Stejný katalog zahrnuje také všechna čtyři týdenní vydání Týdne Plus a Světa ve 20 minutách a šest očíslovaných dílů rozhlasové dokumentární série. [Vydání, termíny a nahrávky](../data/research/broadcasts/2026-10-29_2026-11-27_publicistika.json)

Profily PAQ Research, Centra veřejných financí a IDEA odkazují na společně vydanou daňovou reformu. Doložené účasti každé ze tří institucí se počítají zvlášť. Díl Hlavních zpráv z 27. listopadu představuje hosta konkrétně za Centrum veřejných financí při IES FSV UK. Případný postoj centra proto nepřevádíme na celou univerzitu. [Společná publikace](https://idea.cerge-ei.cz/zpravy/chytrejsi-dane-navrh-reformy-pro-odolne-a-prosperujici-cesko) · [Obsazení vysílání](https://radiozurnal.rozhlas.cz/mimoradna-dan-na-rafinerie-ukrajinsky-protidronovy-laser-ai-mapujici-prilepky-9659620)

## Zvukové hranice komentářů v Názorech a argumentech

U všech 40 vazeb z 18.–27. listopadu jsme našli souvislý úsek samostatného komentáře zároveň v archivním vydání pořadu a v poledním hodinovém záznamu Plusu. Sjednocení ověřených intervalů uvnitř každé hodiny dává **2 h 28 min 21,5 s** za deset vysílání. Výsledek měří zvukovou shodu včetně případných znělek a úvodů. U komentáře Terezy Zavadilové o hodnotě technologické společnosti jsme 18. listopadu doložili 210 sekund a 21. listopadu 162 sekund. Rozdíl vyjadřuje rozsah potvrzené shody. Příčinu zbývající mezery měření samo neurčuje.

| Doložená role autora | Příspěvky v deseti vysíláních | Ověřený úsek v hodinových nahrávkách |
| --- | ---: | ---: |
| Externí komentátor či komentátorka | 4 | 14 min 19 s |
| Komentátor či analytik stanice | 9 | 31 min 10,7 s |
| Vztah k redakci zůstává otevřený | 27 | 1 h 42 min 51,8 s |

Nahrávky uvádějí celkem 26 různých autorů. U osmi je doložený vztah k redakci. U všech deseti vydání uvádí denní program také moderátora. Například Petr Hartman moderoval 24. listopadu a následující den přispěl vlastním komentářem do vydání Ondřeje Konráda. Uvedené časy se zatím nepřičítají do měsíčního součtu externích hostů. Autor textu a hlas, který jej předčítá, mohou být různí lidé.

Dne 27. listopadu se všechny čtyři komentáře potvrdily i v obou dalších termínech, v hodinách od 18 a od 23 hodin. Tabulka výše zahrnuje pouze polední vydání. Jako kontrolu jsme stejné čtyři klipy hledali v polední hodině předchozího dne. Z celkem 124 sond nepřekročila žádná práh 0,45. Nejvyšší podobnost byla 0,247.

[Intervaly, kredity, zdroje rolí a kontrolní součty 61 zvukových souborů](../data/research/airtime/nazory-a-argumenty-audio-2026-11.json). Pro propojení s veřejnou SQLite odpovídá dvojice `editions[].source` a `clips[].source` sloupcům `clip.recording` a `clip.source`. Časy v polích `clip`, `edition` a `hour` jsou sekundy od začátku příslušného souboru. Mezery mezi intervaly zůstávají otevřené.

Pro zopakování konkrétního měření stáhněte soubor komentáře, archivní vydání a hodinový záznam z polí `audio.url` a `aircheck.url` a ověřte jejich SHA-256. S [verzí porovnávacího nástroje z PR #2](https://github.com/obozek/slantindex/blob/0a236282e77a17d32230aa55b8ccb76863a1423a/scripts/compare_audio.py) spusťte oba příkazy. Například prvních 211 sekund klipu Lídy Rakušanové z 27. listopadu odpovídá intervalu 293,7–504,7 sekundy v archivním vydání a 2331,6–2542,6 sekundy v poledním souboru.

```sh
python3 scripts/compare_audio.py komentar.mp3 vydani.mp3 --scan
python3 scripts/compare_audio.py komentar.mp3 hodina.mp3 --scan
```

## Rozhovory Ranního Plusu

U devíti klipů z 16.–27. listopadu jsme ověřili účast 14 jmenovaných lidí podle doprovodných článků a popisků přehrávače ČRo. Zvuk každého klipu jsme porovnali s hodinovým záznamem Plusu. U pěti rozhovorů s jediným uvedeným hostem má každá osmivteřinová sonda od začátku až po poslední měřitelnou sekundu stejný posun. Dohromady jde o 43 minut a 40 sekund ověřeného rozhovoru včetně otázek.

| Datum | Host | Souvislá shoda |
| --- | --- | ---: |
| 16. 11. | Jitka Uhrová | 8:38 |
| 18. 11. | Radek Špicar | 11:24 |
| 19. 11. | Petr Smejkal | 8:49 |
| 26. 11. | Petr Zahradník | 7:29 |
| 27. 11. | Aleš Kuda | 7:20 |

Klip o ODS z 23. listopadu obsahuje střih. V čase 12:48 klipu přeskočí shoda v hodinovém záznamu z 21:04,6 na 33:48,3. U diskusí s více hlasy je třeba ještě doložit rozdělení mezi účastníky. Čas ve zvukovém souboru je relativní k jeho začátku. Před připsáním k programovému termínu je třeba ověřit jeho časovou polohu. Měsíční součty zatím tyto podklady nezahrnují.

[Podklady pro všech devět klipů, zdroje, SHA-256 souborů a ověřené intervaly](../data/research/airtime/ranni-plus-audio-2026-11.json). Pro zopakování kontroly posledního rozhovoru stáhněte soubory z polí `clip` a `aircheck` a porovnejte je tímto příkazem. Výsledných 55 sond má posun +740,7 sekundy.

```sh
python3 scripts/compare_audio.py clip.mp3 aircheck.mp3 --anchors $(seq 0 8 432)
```
