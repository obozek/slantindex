# Podklady za 29. října až 27. listopadu 2026

Denní program ČRo Plus obsahuje 2,594 položek ve 30 pražských dnech. [Katalog nahrávek](../data/research/broadcasts/) spojuje 202 různých dílů s 513 termíny. U 176 dílů a 456 termínů máme čas přidělený externím hostům či komentátorům. Ve 15 pořadech jde celkem o 200 různých lidí a 11 578 odhadovaných minut. Čas v pořadu s nedoloženým složením panelu či délkou příspěvku zůstává nepřidělený.

| Ukazatel | Ekonomická osa | Kulturní osa |
| --- | ---: | ---: |
| Schválené minuty | 0 | 0 |
| Minuty s použitelným návrhem | 1 375.5 | 1 320.17 |
| Různí hosté s návrhem | 31 | 28 |
| Vystoupení s návrhem v ověřených premiérách | 35 | 32 |
| Podíl minut s návrhem | 11.88 % | 11.4 % |
| Do hranice 60 % při schválení návrhů zbývá minut | 5 571.3 | 5 626.63 |

Publikační hranice je 6 946.8 minut na osu. Doložená příslušnost k organizaci připadá na 6 154 externích minut. I kdyby všechny uvedené instituce získaly skóre, chybělo by 792.8 minut. Výsledek nelze dopočítat přiřazením nuly dosud nezařazeným lidem. Nula vyžaduje doložený středový postoj.

Příklad z kontroly rozdělení času: Kulatý stůl 9. listopadu měl tři účastníky. V padesátiminutovém termínu dostává každý 16 minut a 40 sekund. SPD a Motoristé pozvání odmítli a za tento díl mají nulu výskytů. [Seznam hostů přímo u vysílatele](https://radiozurnal.rozhlas.cz/jak-vypada-nova-koncepce-armady-a-kolik-penez-melo-jit-na-obranu-poslechnete-si-9655409)

[Termíny, minuty a oba zdrojové odkazy](../data/research/airtime/2026-11-27.csv) · [Součty podle pořadu a organizace](../data/research/windows/2026-11-27.json) · [Zastoupení organizací](november-organization-research.md) · [Metodika](../METHODOLOGY.md)

## Reprodukce ze SQLite

```sh
python3 -m slantindex.research_window --db SlantIndex-listopad-2026.sqlite --to 2026-11-27
python3 -m slantindex.research_window --db SlantIndex-listopad-2026.sqlite --to 2026-11-27 --format airings
```

Výpočet vybírá návrh platný ke vzniku dílu. Překryvy přiděluje před filtrem rolí a do jmenovatele zahrnuje i vystoupení bez skóre. Veřejný ukazatel využívá pouze schválené posudky.
