import { data } from "../lib/data";

export function GET() {
  const provenance = data.mode === "demo"
    ? "Modelová ukázka. Všechny výsledky i osoby v tomto vydání jsou smyšlené."
    : "Pozorovaná data. Rozpis vysílání, doložená účast a schválená skóre mají odlišné pokrytí.";
  const text = `# SlantIndex

> Český rozhlas Plus, ${data.first} až ${data.last} včetně, časové pásmo Europe/Prague. ${provenance}

## Data

- [Souhrn vydání](/summary.json) obsahuje časově vážené indexy z hlavní stránky pro externí hosty a komentátory. Rozsah obou os je −2 až +2. Hodnota null znamená, že výsledek nelze zveřejnit. Nula je doložený výsledek. dataSha256 označuje přesné bajty odpovídajícího souboru data.json.
- [Veřejný export](/data.json) obsahuje výpočty, doklady a odkazy na zdrojové nahrávky. V broadcasts je jeden díl na nahrávku, v jeho slots každý termín včetně repríz. Položky excerpts dokládají části pořadů a mají vlastní poslechová okna. V interviewCues jsou okna představení a rozloučení. verifiedCoreSeconds udává délku zvukově ověřeného úseku včetně otázek v sekundách. Pro přepočet spojte překrývající se intervaly matchedReferenceWindows a odečtěte jejich průnik s recordedInsertWindows. Časy jsou vztaženy k archivní nahrávce, pole aircheck odkazuje na porovnávaný záznam stanice. Pole clips[].authorRole dokládá vztah autora komentáře k redakci. Ohlášení mluvčího najdete v creditCues. Při doloženém rozdílu témat obsahuje announcementConflict ohlášené téma a poslechová okna v původním vydání. Ve stationCues najdete typ příspěvku a poslechová okna v hodinovém zvuku ČRo Plus. Pro citaci použijte zdroj nahrávky a denní program u příslušného termínu.
- [SQLite](/slantindex.sqlite) nabízí termíny, organizační příslušnost u jednotlivých dílů, odhad přidělených minut, ověřené rozhovorové úseky v sekundách a výsledek na každé ose ke stažení.
- [Denní souhrny programu](/schedule.json) uvádějí dostupnost rozpisu ve sledovaném období. Samotná položka programu nedokládá účast hosta ani jeho postoj.

${data.mode === "observed" ? `- [Denní podklady za ${data.last}](/den/${data.last}.json) mají pro každý spárovaný termín ID ČRo, čas, pořad a odkazy na nahrávku a program. Pole entries obsahuje celý archivovaný rozpis. Hodnota null znamená, že podrobný rozpis pro toto vydání chybí. Pole excerpts a stationCues dokládají i části pořadů bez spárovaného celého dílu. U části odvysílané v jiné hodině uvádí segments[].aircheck její vlastní slotId. Pro jiný den v období změňte datum v cestě. externalGuests a estimatedMinutes jsou null, když chybí kontrola minutáže. Kladný počet účastníků může mít nulovou přidělenou minutáž.` : ""}

## Jak čísla ověřit

- [Ověření výsledků](/overeni/) ukazuje přepočet a jeho meze. [Samostatný ověřovač](/verify_release.py) ověřuje zveřejněné výpočty z data.json, s volbou --day také shodu s denním programem ČRo.

- [Metodika](/metodika/) vysvětluje vážení minut, rozhodné datum, význam obou os a publikační prahy.
- [Díly a termíny](/porady/) vedou k původním nahrávkám a dennímu programu.
- [Minutáž](/minuty/) ukazuje přiřazený čas u jednotlivých termínů.
- [Opravy](/opravy/) popisují postup při chybě v podkladech.
`;
  return new Response(text, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
}
