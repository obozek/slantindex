# Podklady za 29. října až 27. listopadu 2026

Denní program ČRo Plus obsahuje 2 594 položek ve 30 pražských dnech. [Katalog nahrávek](../data/research/broadcasts/) spojuje 296 různých dílů s 741 termíny. U 192 dílů a 498 termínů evidujeme externího hosta či komentátora. Ve 19 pořadech jde celkem o 211 různých lidí a 12 667 odhadovaných minut. Čas v pořadu s nedoloženým složením panelu či délkou příspěvku zůstává nepřidělený.

| Ukazatel | Ekonomická osa | Kulturní osa |
| --- | ---: | ---: |
| Schválené minuty | 0 | 0 |
| Minuty s použitelným návrhem | 1 375,5 | 1 320,17 |
| Různí hosté s návrhem | 31 | 28 |
| Vystoupení s návrhem v ověřených premiérách | 35 | 32 |
| Podíl minut s návrhem | 10,86 % | 10,42 % |
| Do hranice 60 % při schválení návrhů zbývá minut | 6 224,7 | 6 280,03 |

Publikační hranice je 7 600,2 minut na osu. Doložená příslušnost k organizaci připadá na 6 197,67 externích minut. I kdyby všechny uvedené instituce získaly skóre, chybělo by 1 402,53 minut. Výsledek nelze dopočítat přiřazením nuly dosud nezařazeným lidem. Nula vyžaduje doložený středový postoj.

Kulatý stůl 9. listopadu měl tři účastníky. V padesátiminutovém termínu dostává každý 16 minut a 40 sekund. SPD a Motoristé pozvání odmítli a za tento díl mají nulu výskytů. [Seznam hostů přímo u vysílatele](https://radiozurnal.rozhlas.cz/jak-vypada-nova-koncepce-armady-a-kolik-penez-melo-jit-na-obranu-poslechnete-si-9655409)

[Termíny, minuty a oba zdrojové odkazy](../data/research/airtime/2026-11-27.csv) · [Součty podle pořadu a organizace](../data/research/windows/2026-11-27.json) · [Zastoupení organizací](november-organization-research.md) · [Ověření pořadu PAQ v hodinových nahrávkách](paq-listopad.md) · [Metodika](../METHODOLOGY.md)

## Reprodukce ze SQLite

```sh
python3 -m slantindex.research_window --db SlantIndex-listopad-2026.sqlite --to 2026-11-27
python3 -m slantindex.research_window --db SlantIndex-listopad-2026.sqlite --to 2026-11-27 --format airings
```

Výpočet vybírá návrh platný ke vzniku dílu. Překryvy přiděluje před filtrem rolí a do jmenovatele zahrnuje i vystoupení bez skóre. Veřejný ukazatel využívá pouze schválené posudky.
