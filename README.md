# Vánoční receptář

Otevři `recepty.html` v prohlížeči. Soubor funguje offline a tiskne právě zobrazený recept, tabulku TRN nebo nákupní seznam. Recepty lze kopírovat včetně tabulek. V prostém textu jsou sloupce TRN oddělené tabulátory.

V nákupním seznamu zaškrtni recepty, zvol počet dávek a případně variantu suroviny. Výchozí varianta lineckého jsou dvě celá vejce. Celá vejce, bílky a žloutky se uvádějí samostatně. Stejné suroviny se sčítají ve stejné jednotce, i když recepty používají různé tvary jako „sáček“ a „sáčky“. Vážené suroviny se přepočítávají na gramy a litry na mililitry. Orientační množství se vypisují slovně.

Výtěžnost na dávku se zobrazuje v kartě receptu, při tisku i při kopírování, pokud je v YAML uvedená jako `yield: "30 kousků"`.

## Publikování na GitHub Pages

V [nastavení Pages](https://github.com/misch2/recepty/settings/pages) vyber v části **Build and deployment → Source** možnost **GitHub Actions**. Po každém pushi do `master` workflow znovu sestaví receptář a publikuje ho i se zdrojovými fotkami. Průběh najdeš na kartě **Actions**. Po úspěšném nasazení otevři [online receptář](https://misch2.github.io/recepty/).

## Úpravy receptů

- `recipes/*.yaml` obsahují přepis, suroviny, kroky a poznámky. Ve `steps` odkazují `inputs` na suroviny nebo na výsledky předchozích kroků. `short` je krátká podoba kroku pro TRN. Pojmenovaný `result` na konci části lze použít jako vstup následující části.
- `src/` obsahuje původní fotky. V kartě receptu je odkaz pod položkou „Přepis původního zápisu“. Při přesunu samotného HTML otevřeš přepis i bez fotek. Pro odkazy na fotky zachovej adresář `src/` vedle vygenerovaného HTML.
- Po změně receptů, `definitions.yaml` nebo souborů ve `web_src/` spusť ve složce projektu `python build.py`. Pro sestavení je potřeba Python a PyYAML (`python -m pip install PyYAML`). Pro používání vygenerovaného HTML stačí prohlížeč.

### Sekce receptů

Pořadí rozbalovacích sekcí ve výběru receptů i v nákupním seznamu určuje seznam `recipe_sections` v [`definitions.yaml`](definitions.yaml). Každá položka má `id` a zobrazovaný `title`. Další sekci přidej na místo, kde se má zobrazit. Prázdné sekce se nezobrazují a první neprázdná je po otevření stránky rozbalená.

Každý recept přiřaď k jedné sekci pomocí `section`. Recept čekající na ověření má `section: ceka-na-overeni`. Po ověření ji změň na `section: overeno` a spusť `python build.py`.

### Sdílené suroviny a jednotky

V [`definitions.yaml`](definitions.yaml) jsou názvy surovin v části `ingredients` a jednotky v části `units`. V receptu použij `ingredient` pro odkaz na sdílený název nebo `name` pro vlastní název. Klíče vlevo, například `orechy`, slouží pro odkazy v postupu receptu. Stejnou sdílenou surovinu můžeš použít ve více částech receptu pod různými klíči.

```yaml
ingredients:
  orechy: {ingredient: orechy_vlasske, amount: 100, unit: g}
  van_cukr: {ingredient: van_cukr, amount: 2, unit: sacek}
  obal: {ingredient: van_cukr, measure: na obalení}
```

Jednu jednotku zapiš pod společným klíčem. Číselné klíče v `forms` určují dolní hranice pro celá množství. Z pravidel se použije nejvyšší hranice, která nepřekračuje množství. `decimal` je tvar pro necelá množství a u rozsahu rozhoduje horní mez.

```yaml
units:
  sacek:
    forms: {0: sáčků, 1: sáček, 2: sáčky, 5: sáčků, decimal: sáčku}
```

V `unit` funguje klíč jednotky i kterýkoli z jejích tvarů. Další zápisy lze přidat do seznamu `aliases`. U neměnných jednotek stačí klíč nebo volitelné `label` pro zobrazený text. `convert: [g, 1000]` přepočítá kilogramy na gramy při sestavování nákupu. Jednotky bez definice se zobrazí tak, jak jsou zapsané v receptu.
