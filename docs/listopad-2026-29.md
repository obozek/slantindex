# ČRo Plus 29. listopadu 2026

V nedělním programu začíná 87 vysílacích termínů. U 33 uvádí ČRo reprízu. Sjednocení časových intervalů pokrývá 23 hodin a 52 minut. Večer od 20:30 se tříminutové zprávy překrývají s termínem Příběhů 20. století. [Program ČRo](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/29/plus.json) · [Denní CSV](../data/research/schedules/daily/2026-11-29.csv) · [Přiřazení nahrávek](../data/research/broadcasts/2026-11-29.json)

## Dvě části Vertikály

Archiv u obou souborů uvádí 08:00. V programu odpovídá první soubor termínu 08:05 s Naděždou Hávovou a tématem návštěvy metropolity Rastislava v Moskvě. Ve druhém termínu v 08:34 vede Eva Hůlková debatu o adventu s teologem Petrem Kratochvílem a dominikánem Benediktem Mohelníkem. U tohoto dílu katalog uvádí dva hosty. [Zprávy](https://www.mujrozhlas.cz/vertikala/novinky-s-nadezdou-havovou-3705485) · [Debata](https://www.mujrozhlas.cz/vertikala/teolog-kratochvil-dominikan-mohelnik-o-adventu)

## Vysílací a archivní verze Leonarda Plus

Geograf Radim Perlín mluvil o rusínské identitě na Zakarpatské Ukrajině. Archivní vydání trvá 34:42. V obou nedělních záznamech Plusu se s archivem souvisle shoduje prvních **23:36**. Poté jsou shodné ještě jednotlivé krátké úseky. Katalog uvádí dvě vysílání jednoho dílu. [Karta vydání](https://plus.rozhlas.cz/zakarpatsti-rusini-existuji-ale-ukrajinska-identita-uz-je-pro-ne-mnohem-silnejsi-9659493)

| Zdroj | Shodné osmivteřinové sondy | Začátek prvního souvislého úseku v hodinovém souboru | SHA-256 souboru |
| --- | ---: | ---: | --- |
| [Archivní MP3](https://plus.rozhlas.cz/sites/default/files/audios/88c0ffb1521cf7e82dd8698f71193c62.mp3) | referenční soubor | | `255641595d5ca638c015de619802ad0dec0a134af3355191e4a3ec22aba4e8fa` |
| [Plus 29. 11., hodina od 10:00](https://croaod.cz/download/audiolog/plus/2026/11/29/10.mp3) | 179 z 261 | 351,7 s | `8354c7836a6da2f0f418a291d4482baf3a74b3f098be4b686d45d5d475979349` |
| [Plus 29. 11., hodina od 21:00](https://croaod.cz/download/audiolog/plus/2026/11/29/21.mp3) | 180 z 261 | 363,5 s | `28ce6c6e3e751b6ad8dcb6f3568dc60b444b420c42a6932d6de37425640d3b4b` |
| [Kontrola, Plus 27. 11. od 12:00](https://croaod.cz/download/audiolog/plus/2026/11/27/12.mp3) | 0 z 261 | | `21c16af4ffaf0f9833dfba08eaa27fb3687d420e0b481d8ff050ca30478aaad0` |

V obou hodinách Libor Dvořák nejdříve samostatně představuje téma a teprve potom uvádí Radima Perlína. Uprostřed rozhovoru vstupuje upoutávka Leonarda Plus. Po rozloučení moderátor odkazuje na rozšířené vydání. Následující časy jsou od začátku odkazované vysílací hodiny. Hranice v celých sekundách vycházejí ze strojových přepisů. U upoutávky jsme zahrnuli i přechod k další otázce.

| Vysílací hodina | Představení hosta | Vynechaná upoutávka | Rozloučení | Rozhovor včetně otázek |
| --- | ---: | ---: | ---: | ---: |
| [10:00](https://croaod.cz/download/audiolog/plus/2026/11/29/10.mp3) | 09:09–09:36 | 17:11–17:27 | 29:28–29:38 | 19:36 |
| [21:00](https://croaod.cz/download/audiolog/plus/2026/11/29/21.mp3) | 09:21–09:48 | 17:23–17:39 | 29:40–29:49 | 19:36 |

Mezi koncem představení a začátkem rozloučení je v každém vysílání 1 192 sekund. Po odečtení 16 sekund na upoutávku zbývá 1 176 sekund, za jedno vydání a jeho reprízu celkem **39:12**. Při vzájemném porovnání se v každém směru shodovalo 153 ze 153 sond s absolutním posunem 11,8 sekundy. Proti polední hodině z 28. listopadu nevyšla ani jedna sonda. V datovém souboru je pro každý termín jako reference použita druhá vysílací hodina. K ní se vztahují okna představení, vložky a rozloučení. [Úseky, porovnání a kontrolní součty](../data/research/airtime/leonardo-plus-2026-11-29.json)

Pro každou ze tří hodin lze výsledek včetně jednotlivých shod reprodukovat příkazem `python3 scripts/compare_audio.py archiv.mp3 hodina.mp3 --scan --summary-json 0.55`.

## Reprízy

U Žárovek uvádí rozpis v 10:33 i 21:33 částicového fyzika Pavla Váňu a výzkum v CERNu. Těmto termínům odpovídá díl publikovaný už 31. října. U pořadu Mezi námi spojují nedělní anotaci se sobotním dílem mimo jiné jména herečky Anny Datiashvili a dokumentaristky Maji Penčić. [Žárovky s Pavlem Váňou](https://www.mujrozhlas.cz/rapi/view/episode/939ac911-d16a-3f5d-96f6-5a14d08c42b3) · [Mezi námi](https://www.mujrozhlas.cz/mezi-nami/magazin-o-narodnostnich-mensinach-v-cesku-3705032)

## Svět ve 20 minutách

V termínech 02:05 (ID `21384117`) a 19:07 (ID `21384182`) se s hodinovými záznamy shoduje 22:24 ze [sobotního vydání o manosféře](https://plus.rozhlas.cz/jak-manosfera-vydelava-na-nejistote-muzu-influenceri-propaguji-kosmetiku-modu-i-9659429). Večerní záznam obsahuje začátek vydání už v 19:06:25,7, přibližně 34 sekund před časem v programu. Katalog uchovává plánovaný začátek z rozpisu.

| Termín a záznam | Souvislá shoda od začátku hodiny | Sobotní vydání | Předchozí vydání | SHA-256 hodinového souboru |
| --- | ---: | ---: | ---: | --- |
| [02:05](https://croaod.cz/download/audiolog/plus/2026/11/29/02.mp3) | 352,0–1696,0 s | 168 / 168 | 3 / 179 | `f52df850742309b0bb3b561b03ea37d621399d5dda1dd5f426ff19d08ae6bebc` |
| [19:07](https://croaod.cz/download/audiolog/plus/2026/11/29/19.mp3) | 385,7–1729,7 s | 168 / 168 | 3 / 179 | `8562ad3bfeb273d4c024b2ba00a4422736be4e2ad154059212d9a1ee07a58bf4` |

Porovnání lze zopakovat příkazem `python3 scripts/compare_audio.py vydani.mp3 hodina.mp3 --scan --summary-json 0.55`. [Sobotní nahrávka](https://croaod.cz/download/dba66cef-e30c-4e01-949e-12ee2319c5d1.mp3) má SHA-256 `a5099a0532b3064ca4a3f6471e48d5894cbca0cec86a4616ac68996e6a0c8b70`. U [kontrolního vydání o maďarské policii](https://croaod.cz/download/f809749a-b46c-4c2c-831f-b39375ae41e3.mp3), SHA-256 `896bab7a80516519d4c71b210772969582b19d265d46e010dff6c00e4b8f584a`, trvá nejdelší souvislá shoda v každé hodině jen 16 sekund.

## Radiokniha

U termínu 23:33 (ID `21384197`) uvádí [denní program ČRo](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/29/plus.json) knihu Hedy Margoliové-Kovályové *Na vlastní kůži* a šestou část z osmi. [Archivní karta](https://www.mujrozhlas.cz/radiokniha/na-vlastni-kuzi-3705317) uvádí stejný titul a číslo části. Nahrávka o délce 27:01 je v archivu vedena k 30. listopadu v 00:01. Vysílání počítáme do neděle 29. listopadu podle jeho začátku.

## Názory a argumenty

V pěti termínech se opakuje stejná anotace se jménem Kamily Pešekové. Každý hodinový záznam jsme porovnali s oběma archivními vydáními. Tabulka uvádí počet shodných osmivteřinových sond z celého vydání a délku nejdelší souvislé shody při stejném posunu. [Sobotní vydání](https://plus.rozhlas.cz/poslechnete-si-vsechny-sobotni-komentare-s-kamilou-pesekovou-9659651) · [Nedělní vydání](https://plus.rozhlas.cz/poslechnete-si-vsechny-nedelni-komentare-s-kamilou-pesekovou-9659764)

| Termín a hodinový záznam | Doložené vydání | Sobotní sondy | Nedělní sondy | Nejdelší souvislá shoda |
| --- | --- | ---: | ---: | ---: |
| [02:33](https://croaod.cz/download/audiolog/plus/2026/11/29/02.mp3) | sobotní | 195 / 195 | 1 / 196 | 1560 s |
| [06:34](https://croaod.cz/download/audiolog/plus/2026/11/29/06.mp3) | sobotní | 195 / 195 | 3 / 196 | 1560 s |
| [12:34](https://croaod.cz/download/audiolog/plus/2026/11/29/12.mp3) | nedělní | 4 / 195 | 196 / 196 | 1561 s |
| [18:33](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3) | nedělní | 3 / 195 | 196 / 196 | 1561 s |
| [23:04](https://croaod.cz/download/audiolog/plus/2026/11/29/23.mp3) | nedělní | 4 / 195 | 196 / 196 | 1561 s |

## Zpravodajské souhrny ve 12:00 a 18:00

V programu jde o dvě desetiminutové relace před následující publicistikou. Obě archivní vydání jsme porovnali s oběma hodinovými záznamy Plusu příkazem uvedeným níže při prahu 0,55. Počty shodných sond dokládají totožnost vydání. Délka jednotlivých vstupů zůstává neurčená.

| Termín a archivní karta | Shodné sondy v hodině | Nejdelší souvislá shoda | Shody v druhé hodině | Archivní nahrávka a SHA-256 |
| --- | ---: | ---: | ---: | --- |
| [12:00](https://www.mujrozhlas.cz/hlavni-zpravy/zpravodajsky-souhrn-3705662) | [62 / 69](https://croaod.cz/download/audiolog/plus/2026/11/29/12.mp3) | 240 s | 0 / 69 | [MP3](https://croaod.cz/download/2865e379-2bfb-438c-89d2-c088a6e8e183.mp3) · `3a290c31e158a46ef4b914c56e28d503305e74222e780c264cd97d58c29d8dd4` |
| [18:00](https://www.mujrozhlas.cz/hlavni-zpravy/zpravodajsky-souhrn-nejdulezitejsich-udalosti-dne-3705899) | [67 / 76](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3) | 256 s | 0 / 76 | [MP3](https://croaod.cz/download/7e3748bd-e07c-4d65-bd16-5b9074984911.mp3) · `c280f8e1d32d6ba6d51f5a88b1ee8741c729aab94cbcae6865c4a9d0f0f27ef6` |

## Polední Hlavní zprávy

Nahrávku témat Euro 7, voleb ve Španělsku a útoků u Libye potvrdilo v polední hodině 150 z 150 sond. Kontrola proti poledni předchozího dne našla 0 z 150. Redakční soupis uvádí Petra Knapa, Milana Slezáka a Michaela Romancova. [Archivní vydání](https://www.mujrozhlas.cz/hlavni-zpravy-rozhovory-komentare/emisni-norma-euro-7-predcasne-volby-ve-spanelsku-ukrajinske) · [Obsazení](https://radiozurnal.rozhlas.cz/emisni-norma-euro-7-predcasne-volby-ve-spanelsku-ukrajinske-dronove-utoky-u-9659785)

| Účastník | Představení | Rozloučení | Čas rozhovoru |
| --- | ---: | ---: | ---: |
| Petr Knap | 0:43–0:52 | 6:42–6:50 | 5:50 |
| Milan Slezák | 7:22–7:30 | 12:34–12:45 | 5:04 |
| Michael Romancov | 13:09–13:19 | 19:26–19:39 | 6:07 |

Časy jsou od začátku archivní nahrávky. Představení a rozloučení jsme vymezili podle dvou strojových přepisů. Všechny tři rozhovory spadají do souvislé zvukové shody s vysíláním Plusu. Mezi představením a rozloučením mají včetně otázek moderátora celkem **17:01**. Na dva externí hosty připadá **11:57**. Milan Slezák vystupuje jako zahraničněpolitický analytik. Radiožurnál ho v říjnovém vydání označuje za spolupracovníka ČRo. [Časová okna a zvukové doklady](../data/research/airtime/hlavni-zpravy-poledne-2026-11-29.json) · [Doklad o spolupráci s ČRo](https://radiozurnal.rozhlas.cz/mistni-referenda-v-cesku-poprava-americkeho-armadniho-psychiatra-cena-miru-pro-9648747)

Obě porovnání pořadů lze zopakovat příkazem `python3 scripts/compare_audio.py vydani.mp3 hodina.mp3 --scan --summary-json 0.55`. Pro Názory a argumenty spusťte porovnání dvakrát nad každou hodinou, jednou s každým vydáním.

| Stažený soubor | SHA-256 |
| --- | --- |
| [sobotní vydání](https://croaod.cz/download/55b94949-8e12-4a47-9999-c95abd6c4157.mp3) | `2cf29f8f77a6ea1e52ede5e9bf658419a5c4f0787087950ca1c9ac316c40dd61` |
| [nedělní vydání](https://croaod.cz/download/0310b492-09b4-46ed-8fb0-b8538bb7018e.mp3) | `d5e482541269223aa613d0fbfbda7ee4bd84d0b30d1b098778194d386f87ea71` |
| [polední publicistika](https://croaod.cz/download/9428e68d-f477-4984-b8f2-8f425e7bf8bc.mp3) | `e3319f17bb00d77e44bde5ad72cfd4adc42b32b0d965e5cce14408a8128c8f13` |
| [Plus 02:00](https://croaod.cz/download/audiolog/plus/2026/11/29/02.mp3) | `f52df850742309b0bb3b561b03ea37d621399d5dda1dd5f426ff19d08ae6bebc` |
| [Plus 06:00](https://croaod.cz/download/audiolog/plus/2026/11/29/06.mp3) | `5a77852b32551e83dc33bd55f580d444c2cdba5897f74558308c70cfb2af6adc` |
| [Plus 12:00](https://croaod.cz/download/audiolog/plus/2026/11/29/12.mp3) | `a6796382e08ea91c9201e124770b5c19db7e5f505dffa3301ae0c1889a030cc8` |
| [Plus 18:00](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3) | `ccccb42547d2c17dcbc0c66965d1c2908acc60543bc5a86425c5c6f56e782281` |
| [Plus 23:00](https://croaod.cz/download/audiolog/plus/2026/11/29/23.mp3) | `c9430c9a1f04b35bcdb7349c26de144cd6520387d5b7fcc444e3bb242559becd` |
| [kontrolní polední hodina 28. listopadu](https://croaod.cz/download/audiolog/plus/2026/11/28/12.mp3) | `5f11025793cb19900545de11f3268e81dc400b6c2f5e49a34113e7a7837ab59d` |

## Rozhovory v Odpoledním Plusu

Ve čtyřech nedělních blocích jsme v hodinových nahrávkách dohledali představení i rozloučení celkem u osmi účastníků. Časy v tabulce jsou od začátku odkazovaného souboru. Délka mezi oběma okny zahrnuje otázky moderátorky. Příspěvek Adély Burešové obsahuje také vložené výroky politiků.

| Plánovaný začátek | Účastník a téma | Představení | Rozloučení | Mezi okny |
| --- | --- | ---: | ---: | ---: |
| 15:07 | Michal Uhl, ředitel Domu zahraniční spolupráce. Granty programu Erasmus+. | [07:18–07:25](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=438,445) | [12:51–13:00](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=771,780) | 05:26 |
| 15:07 | Milan Slezák, mezinárodněpolitický analytik a [spolupracovník ČRo](https://radiozurnal.rozhlas.cz/mistni-referenda-v-cesku-poprava-americkeho-armadniho-psychiatra-cena-miru-pro-9648747). Povolební vyjednávání na Novém Zélandu. | [13:31–13:39](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=811,819) | [18:06–18:21](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1086,1101) | 04:27 |
| 16:07 | Jana Karasová, blízkovýchodní zpravodajka Českého rozhlasu v Ammánu. Situace na palestinských územích. | [07:15–07:25](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=435,445) | [12:12–12:23](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=732,743) | 04:47 |
| 16:07 | Štěpán Černoušek, [předseda a zakladatel Gulag.cz](https://www.gulag.cz/cs/o-nas). Paměť sovětských represí a dokumentace táborů. | [13:12–13:23](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=792,803) | [18:20–18:34](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1100,1114) | 04:57 |
| 17:05 | Adéla Burešová, reportérka domácí redakce Českého rozhlasu. Hodnocení ministra obrany prezidentem Pavlem. | [06:57–07:05](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=417,425) | [10:16–10:25](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=616,625) | 03:11 |
| 17:05 | Kateřina Havlíková, [zpravodajka Českého rozhlasu v Lotyšsku](https://informace.rozhlas.cz/cesky-rozhlas-posila-na-zpravodajske-posty-do-zahranici-zkusene-novinarky-8921340). Přeprava ruského obilí přes lotyšské přístavy. | [10:37–10:46](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=637,646) | [14:18–14:27](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=858,867) | 03:32 |
| 18:10 | Pavel Novák, zvláštní zpravodaj Českého rozhlasu v Madridu. Předčasné parlamentní volby ve Španělsku. | [11:21–11:28](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=681,688) | [15:42–15:50](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=942,950) | 04:14 |
| 18:10 | Kateřina Ferenčíková, [spolupracovnice Českého rozhlasu ve Španělsku](https://radiozurnal.rozhlas.cz/demonstrace-za-dostupne-bydleni-ve-spanelsku-nastup-sezony-respiracnich-9647415). Španělské volby a podpora strany Vox. | [15:50–16:01](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=950,961) | [20:13–20:30](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=1213,1230) | 04:12 |

[Časová okna, role a kontrolní součty čtyř hodinových souborů](../data/research/airtime/plus-hoste-2026-11-29.json)

### Reportáž z New Yorku

Po rozhovoru z Lotyšska uvádí moderátorka Janu Ciglerovou jako americkou zpravodajku. Od [předání slova v čase 15:02–15:10](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=902,910) do [podpisu z New Yorku v čase 19:20–19:24](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1160,1164) zbývá mezi okny **4:10**. V reportáži z přehlídky československých filmů v MoMA mluví také Magda Vášáryová a návštěvníci projekce. Jejich individuální minutáž zůstává otevřená. [Reportáž Jany Ciglerové na iROZHLASu](https://www.irozhlas.cz/zpravy-svet/nejhorsi-je-autocenzura-protoze-je-nakazliva-ja-uz-se-nikdy-nebudu-bat-rika-v_2611290950_bod)

### Školní rozhlas a rozhovor o blikání světel

Redaktorku Michaelu Bacílkovou [uvádí moderátorka v čase 19:43–19:47](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1183,1187). Příspěvek ke století prvního školního vysílání uzavírá [podpis redaktorky v čase 21:57–22:00](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1317,1320). V **2:10** mezi okny zazní také archivní hlasy. Vlastní řeč redaktorky není změřená samostatně.

Jako kontrolu opakování jsme ze 17. hodiny vyřízli 130 sekund od času 19:47 (PCM, mono, 16 kHz). Skript `scripts/compare_audio.py` s parametry `--scan --summary-json 0.60` našel ve zdrojové hodině všech 17 osmivteřinových sond při stejném posunu +1187,0 s. V souborech od 15, 16 a 18 hodin našel pokaždé 0 ze 17. Pro tyto tři hodiny tedy nepřibývá doložená repríza. Kontrolní součty všech čtyř hodin jsou v časových podkladech výše.

V rozhovoru o kolísání světelného toku odpovídá Leoš Kukačka z Technické univerzity v Liberci. Mezi [přivítáním v čase 22:41–22:49](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1361,1369) a [rozloučením v čase 28:48–29:06](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1728,1746) je **5:59** včetně otázek. Úvodní výklad moderátorky před spojením s hostem je mimo tento interval. [Profil výzkumníka a seznam publikací](https://www.fm.tul.cz/personal/leos.kukacka)

### Čechomor před zprávami v půl

Po rozloučení s Leošem Kukačkou moderátorka [uvádí výročí alba Proměny a koncert Čechomoru v čase 29:05–29:24](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1745,1764). Mezi uvedením a [podpisem Kryštofa Šimka v čase 30:35–30:41](https://croaod.cz/download/audiolog/plus/2026/11/29/17.mp3#t=1835,1841) je **1:11** včetně hudebních ukázek. Podpis bezprostředně předchází ohlášení zpráv v půl. Rozpis uvádí začátek zpráv v 17:30. Čas 30:41 označuje pozici v hodinovém souboru a samotný rozdíl nedokládá přesný čas přechodu na studiových hodinách. [Profil redaktora ČRo](https://informace.rozhlas.cz/krystof-simek-8861274)

### Reportáž z Madridu a rozhovor o pohybu dětí

Pavla Nováka uvádí moderátorka jako zvláštního zpravodaje v Madridu [v čase 19:15–19:20](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1155,1160). Do [podpisu v čase 21:06–21:11](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1266,1271) je **1:46**, včetně španělsky mluvících voličů a českého překladu. Bezprostředně po podpisu moderátorka ohlašuje další živý vstup autora po 18. hodině.

Pro ověření opakování jsme ze 16. hodiny vyřízli 106 sekund od času 19:20 (PCM, mono, 16 kHz). Při porovnání pomocí `scripts/compare_audio.py --scan --summary-json 0.60` mělo všech 14 osmivteřinových sond ve zdrojové hodině shodný posun +1160,0 s. V nedělních hodinách 02, 06, 10, 12, 15, 17, 18, 21 a 23 byla shoda pokaždé 0 ze 14. Pro žádnou z těchto hodin není doložené opakování dané reportáže.

Lucii Ruterlovou uvádí moderátorka jako zakladatelku projektu Školka v pohybu. Mezi [přivítáním v čase 24:34–24:47](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1474,1487) a [rozloučením v čase 29:54–30:05](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1794,1805) trvá rozhovor o pohybu dětí **5:07** včetně otázek. Zprávy v půl jsou v nahrávce ohlášeny až po rozloučení. [Rozhovor se zakladatelkou o vzniku projektu](https://www.startupnow.cz/lucie-ruterlova-skolka-v-pohybu-kdyz-se-detska-energie-promeni-v-radostny-pohyb/)

### Reportáž z Nové Pece ve vysílání v 16:07

Mezi reportáží z Madridu a rozhovorem s Lucií Ruterlovou zazní ukázka práce psovoda Václava Cipra s fenou Brigitou. Reportérka Kristýna Barchini se podepisuje na konci. [Článek ČRo z 26. listopadu](https://www.irozhlas.cz/zpravy-domov/ovcak-briketa-raketa-je-na-horach-nenahraditelna-v-lete-najde-ztracene-houbare-v_2611260817_tez) · [Nedělní hodinový záznam od začátku shody](https://croaod.cz/download/audiolog/plus/2026/11/29/16.mp3#t=1295.6)

Z 19 osmivteřinových sond [archivní nahrávky](https://www.irozhlas.cz/sites/default/files/audios/a8cf7e8a41edff979109c8c7868272c6.mp3) se v nedělní hodině shodovalo 18 při posunu +1295,6 s. Shoda zahrnuje v klipu časy 0–104 s a 112–150 s. V sobotní 16. hodině vyšlo při stejném prahu 0,55 celkem 0 shod z 19. Mezi představením a podpisem jsou po odečtení osmivteřinové mezery potvrzené **2:07**. V tomto společném čase zazní také otázky a komentář reportérky. [Okna, výsledky obou porovnání a kontrolní součty](../data/research/excerpts/odpoledni-plus-2026-11-29.json)

### Druhá polovina bloku od 15:07

| Účastník | Téma | Uvedení | Konec vstupu | Mezi okny |
| --- | --- | ---: | ---: | ---: |
| [Lucie Špetová](https://www.irozhlas.cz/lucie-spetova-8986701) | Koncepce ochrany obyvatelstva | [18:53–19:00](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1133,1140) | [22:24–22:31](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1344,1351) | 03:24 |
| [Silvie Mikulcová](https://www.irozhlas.cz/silvie-mikulcova-5002914) | Spotřeba elektřiny na ostravských vánočních trzích | [22:43–22:49](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1363,1369) | [24:12–24:21](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1452,1461) | 01:23 |
| [Adéla Jindrová](https://liberec.rozhlas.cz/adela-jindrova-9651135) | Spotřeba vánočního osvětlení na Liberecku | [24:12–24:21](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1452,1461) | [25:08–25:15](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1508,1515) | 00:47 |
| [Matěj Kratochvíl](https://www.eu.avcr.cz/cs/pracovnici/matej-kratochvil/) | Adventní písně a koledy | [25:51–26:03](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1551,1563) | [30:03–30:13](https://croaod.cz/download/audiolog/plus/2026/11/29/15.mp3#t=1803,1813) | 04:00 |

Ostravský a liberecký vstup jsou měřené odděleně podle předání slova. Společné rozloučení po liberecké části nepřidává ostravské reportérce další čas. V příspěvku Lucie Špetové jsou zahrnuty také vložené výroky, v rozhovoru s Matějem Kratochvílem otázky moderátorky.

### Poslední dva rozhovory po 18. hodině

Po volebním rozhovoru ze Španělska moderátorka uvádí prezidentovu kritiku práce ministra obrany. Na otázky pak odpovídá [politolog Ladislav Cabada ze Západočeské univerzity v Plzni](https://www.kap.zcu.cz/cs/vyzkum/research-fields.html). Mezi [přivítáním v čase 21:07–21:15](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=1267,1275) a [rozloučením v čase 26:01–26:14](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=1561,1574) je **4:46** včetně otázek. Při kontrole předchozího vstupu Adély Burešové (07:05–10:16 ze 17. hodiny) proti celé 18. hodině vyšlo při prahu 0,60 celkem 0 shod z 24 osmivteřinových sond.

Po úvodu k normě Euro 7 moderátorka [představuje Lukáše Hataše v čase 26:43–26:53](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=1603,1613). Na konci znovu [jmenuje hosta a jeho funkci v čase 29:44–29:53](https://croaod.cz/download/audiolog/plus/2026/11/29/18.mp3#t=1784,1793). Mezi oběma okny je **2:51** včetně otázek. [Vedení Asociace pro elektromobilitu České republiky](https://www.elektromobily-os.cz/kontakty)
