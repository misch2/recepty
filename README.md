# Vánoční receptář

Otevři `recepty.html` v prohlížeči. Soubor funguje offline a tiskne právě zobrazený recept, tabulku TRN nebo nákupní seznam. Recepty lze kopírovat včetně tabulek. V prostém textu jsou sloupce TRN oddělené tabulátory.

V nákupním seznamu zaškrtni recepty, zvol počet dávek a případně variantu suroviny. Výchozí varianta lineckého jsou dvě celá vejce. Celá vejce, bílky a žloutky se uvádějí samostatně. Máslo, mouka a další vážené suroviny se sčítají v gramech při shodě názvu. Orientační množství se vypisují slovně.

V kartě receptu můžeš doplnit výtěžnost na jednu dávku, například „30 kousků“ nebo „asi 2 plechy“. Údaj se uloží pro tento prohlížeč a zobrazí se také při tisku a kopírování. Chceš-li jej přenést i do dalších kopií receptáře, doplň do příslušného YAML volitelný řádek `yield: "30 kousků"` a sestav HTML.

## Úpravy receptů

- `recipes/*.yaml` obsahují přepis, suroviny, kroky a poznámky. Ve `steps` odkazují `inputs` na suroviny nebo na výsledky předchozích kroků. `short` je krátká podoba kroku pro TRN. Pojmenovaný `result` na konci části lze použít jako vstup následující části.
- `src/` obsahuje původní fotky. V kartě receptu je odkaz pod položkou „Přepis původního zápisu“. Při přesunu samotného HTML otevřeš přepis i bez fotek. Pro odkazy na fotky zachovej adresář `src/` vedle vygenerovaného HTML.
- Po změně YAML nebo souborů ve `web_src/` spusť ve složce projektu `python build.py`. Pro sestavení je potřeba Python a PyYAML (`python -m pip install PyYAML`). Pro používání vygenerovaného HTML stačí prohlížeč.
