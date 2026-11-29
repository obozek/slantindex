import { data } from "../lib/data";

export function GET() {
  const provenance = data.mode === "demo"
    ? "Modelová ukázka. Všechny výsledky i osoby v tomto vydání jsou smyšlené."
    : "Pozorovaná data. Rozpis vysílání, doložená účast a schválená skóre mají odlišné pokrytí.";
  const text = `# SlantIndex

> Český rozhlas Plus, ${data.first} až ${data.last} včetně, časové pásmo Europe/Prague. ${provenance}

## Data

- [Souhrn vydání](/summary.json) obsahuje časově vážené indexy z hlavní stránky pro externí hosty a komentátory. Rozsah obou os je −2 až +2. Hodnota null znamená, že výsledek nelze zveřejnit. Nula je doložený výsledek.
- [Veřejný export](/data.json) obsahuje výpočty, doklady a odkazy na zdrojové nahrávky. V broadcasts je jeden díl na nahrávku, v jeho slots každý termín včetně repríz. Položky excerpts dokládají části pořadů a mají vlastní poslechová okna. V interviewCues jsou okna představení a rozloučení. verifiedCoreSeconds udává délku zvukově ověřeného úseku včetně otázek v sekundách. Pole clips[].authorRole dokládá vztah autora komentáře k redakci. Ohlášení mluvčího najdete v creditCues. Při doloženém rozdílu témat obsahuje announcementConflict ohlášené téma a poslechová okna v původním vydání. Ve stationCues najdete typ příspěvku a poslechová okna v hodinovém zvuku ČRo Plus. Pro citaci použijte zdroj nahrávky a denní program u příslušného termínu.
- [SQLite](/slantindex.sqlite) nabízí termíny, organizační příslušnost u jednotlivých dílů, ověřenou minutáž a výsledek na každé ose ke stažení.
- [Denní souhrny programu](/schedule.json) uvádějí dostupnost rozpisu ve sledovaném období. Samotná položka programu nedokládá účast hosta ani jeho postoj.

## Jak čísla ověřit

- [Metodika](/metodika/) vysvětluje vážení minut, rozhodné datum, význam obou os a publikační prahy.
- [Díly a termíny](/porady/) vedou k původním nahrávkám a dennímu programu.
- [Minutáž](/minuty/) ukazuje přiřazený čas u jednotlivých termínů.
- [Opravy](/opravy/) popisují postup při chybě v podkladech.
`;
  return new Response(text, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
