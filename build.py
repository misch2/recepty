import json
from collections import defaultdict
from html import escape
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent


class RecipeValidationError(ValueError):
    pass


def h(value):
    return escape(str(value), quote=True)


def load_units(definitions):
    units = {}
    unit_ids = {}
    for unit, definition in definitions.items():
        forms = definition.get("forms", {})
        label = definition.get("label", forms.get(1, unit))
        units[unit] = {
            "label": label,
            "whole": sorted(
                ((minimum, form) for minimum, form in forms.items() if minimum != "decimal"),
                reverse=True,
            ),
            "decimal": forms.get("decimal", label),
            "convert": definition.get("convert"),
        }
        for alias in (unit, label, *forms.values(), *definition.get("aliases", [])):
            if unit_ids.setdefault(alias, unit) != unit:
                raise ValueError(f"Jednotka {alias!r} odkazuje na více definic")
    return units, unit_ids


def resolve_ingredient(entry, names, unit_ids, context):
    if "options" in entry:
        return {
            **entry,
            "options": [resolve_ingredient(option, names, unit_ids, context) for option in entry["options"]],
        }

    item = entry.copy()
    if "ingredient" in item:
        ingredient_id = item.pop("ingredient")
        if ingredient_id not in names:
            raise ValueError(f"{context}: neznámá sdílená surovina {ingredient_id!r}")
        if "name" in item:
            raise ValueError(f"{context}: použij buď name, nebo ingredient")
        item["name"] = names[ingredient_id]
    if "unit" in item:
        item["unit"] = unit_ids.get(item["unit"], item["unit"])
    return item


def unit_label(unit, amount, units):
    definition = units.get(unit)
    if definition is None:
        return unit
    if amount % 1:
        return definition["decimal"]
    return next((label for minimum, label in definition["whole"] if amount >= minimum), definition["label"])


def amount_label(ingredient, units):
    if "measure" in ingredient:
        return ingredient["measure"]
    amount = ingredient["amount"]
    numbers = amount if isinstance(amount, list) else [amount]
    quantity = "–".join(str(number).replace(".", ",") for number in numbers)
    return quantity + " " + unit_label(ingredient["unit"], numbers[-1], units)


def ingredient_label(ingredient):
    if "options" in ingredient:
        return " nebo ".join(option["label"] for option in ingredient["options"])
    return ingredient["name"] + (" (volitelně)" if ingredient.get("optional") else "")


def classic_section(section, ingredients, units):
    heading = f'<h3>{h(section["title"])}</h3>'
    rows = []
    for key in section["ingredients"]:
        ingredient = ingredients[key]
        amount = f'<strong>{h(amount_label(ingredient, units))}</strong>' if "options" not in ingredient else ""
        rows.append(f'<li><span>{h(ingredient_label(ingredient))}</span>{amount}</li>')
    part = f'<ul class="ingredient-list">{"".join(rows)}</ul>' if rows else ""
    steps = []
    for step in section["steps"]:
        annotation = ' <small class="annotation">část kroku doplněna</small>' if step.get("inferred") else ""
        steps.append(f'<li>{h(step["text"])}{annotation}</li>')
    return f'<section class="recipe-section">{heading}{part}<ol class="method">{"".join(steps)}</ol></section>'


def trn_section(section, ingredients, earlier_results, units):
    class Grid:
        def __init__(self):
            self.leaves = []
            self.cells = {}
            self.used = set()

        def place(self, key):
            if key in self.used:
                raise ValueError(f"{section['title']}: {key} je ve větvích TRN použit vícekrát")
            self.used.add(key)
            if key not in steps:
                if key not in section["ingredients"] and key not in earlier_results:
                    raise ValueError(f"{section['title']}: neznámý vstup {key}")
                self.leaves.append(key)
                return 0
            start = len(self.leaves)
            step = steps[key]
            depth = max(self.place(child) for child in step["inputs"]) + 1
            span = len(self.leaves) - start
            self.cells[depth, start] = step, span
            for row in range(start + 1, start + span):
                self.cells[depth, row] = None
            return depth

    steps = {step["id"]: step for step in section["steps"]}
    if len(steps) != len(section["steps"]) or set(steps) & (ingredients.keys() | earlier_results.keys()):
        raise ValueError(f"{section['title']}: duplicitní klíč kroku")
    available = set(section["ingredients"]) | earlier_results.keys()
    for key, step in steps.items():
        if not step["inputs"] or not set(step["inputs"]) <= available:
            raise ValueError(f"{section['title']}: vstup kroku {key} chybí nebo je uveden až později")
        available.add(key)
    last = section["steps"][-1]
    grid = Grid()
    depth = grid.place(last["id"])
    if not (set(section["ingredients"]) | set(steps)) <= grid.used:
        raise ValueError(f"{section['title']}: některé suroviny nebo kroky nejsou propojeny s výsledkem")

    rows = []
    for row, key in enumerate(grid.leaves):
        if key in ingredients:
            ingredient = ingredients[key]
            amount = "" if "options" in ingredient else f'<small>{h(amount_label(ingredient, units))}</small>'
            source = h(ingredient_label(ingredient)) + amount
        else:
            source = h(earlier_results[key]) + '<small>z předchozí části</small>'
        cells = [f'<th scope="row">{source}</th>']
        for column in range(1, depth + 1):
            position = column, row
            if position not in grid.cells:
                cells.append('<td class="trn-empty"></td>')
            elif grid.cells[position] is not None:
                step, span = grid.cells[position]
                result = f'<strong>{h(step["result"])}</strong>' if "result" in step else ""
                annotation = '<small class="annotation">část kroku doplněna</small>' if step.get("inferred") else ""
                cells.append(f'<td class="trn-step" rowspan="{span}">{h(step["short"])}{annotation}{result}</td>')
        rows.append(f'<tr>{"".join(cells)}</tr>')

    if "result" in last:
        earlier_results[last["id"]] = last["result"]
    return (
        f'<section class="trn-section"><h3>{h(section["title"])}</h3>'
        f'<div class="table-wrap" tabindex="0" role="region" aria-label="{h(section["title"])}">'
        '<table class="trn-table"><colgroup><col class="trn-input"><col span="' + str(depth) + '"></colgroup>'
        f'<thead><tr><th scope="col">Suroviny a vstupy</th><th scope="colgroup" colspan="{depth}">Postup zleva doprava</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div></section>'
    )


def validate_section_ingredients(recipe, path):
    ingredients = recipe["ingredients"]
    references = defaultdict(list)
    for section_index, section in enumerate(recipe["sections"]):
        for ingredient_index, key in enumerate(section["ingredients"]):
            references[key].append(f"„{section['title']}“ (sections[{section_index}].ingredients[{ingredient_index}])")

    errors = []
    for key in ingredients:
        if key not in references:
            errors.append(f"Klíč {key!r} z ingredients chybí v seznamech surovin všech částí.")
    for key, positions in references.items():
        where = ", ".join(positions)
        if key not in ingredients:
            errors.append(f"Neznámý klíč {key!r} v {where}. V hlavním seznamu ingredients nemá definici.")
        elif len(positions) > 1:
            errors.append(f"Klíč {key!r} je uveden vícekrát v {where}.")

    if errors:
        details = "\n".join(f"  - {error}" for error in errors)
        raise RecipeValidationError(
            f"Chyba v {path.relative_to(ROOT).as_posix()} – {recipe['title']}\n"
            "Každá surovina musí být uvedena právě jednou v seznamu surovin některé části.\n"
            f"{details}"
        )


def recipe_article(recipe, index, units):
    earlier_results = {}
    sections = recipe["sections"]
    ingredients = recipe["ingredients"]
    classic = "".join(classic_section(section, ingredients, units) for section in sections)
    tables = "".join(trn_section(section, ingredients, earlier_results, units) for section in sections)
    notes = "".join(f"<li>{h(note)}</li>" for note in recipe["notes"])
    yield_text = recipe.get("yield")
    yield_block = (
        f'\n        <p class="recipe-yield"><strong>Výtěžnost na dávku</strong> {h(yield_text)}</p>'
        if yield_text else ""
    )
    notes_block = (
        f'\n        <section class="recipe-notes"><h2>Poznámky k předloze</h2><ul>{notes}</ul></section>'
        if notes else ""
    )
    visibility = " hidden" if index else ""
    return f'''
      <article class="recipe-sheet" id="recipe-{h(recipe["id"])}"{visibility}>
        <header class="recipe-heading">
          <h1>{h(recipe["title"])}</h1>
          <div class="recipe-actions">
            <button type="button" class="button secondary add-recipe">Přidat do nákupu</button>
            <button type="button" class="button secondary copy-recipe">Kopírovat</button>
            <button type="button" class="button primary print-recipe">Vytisknout</button>
          </div>
        </header>{yield_block}
        <div class="view-switch no-print" role="group" aria-label="Podoba receptu">
          <button type="button" data-mode="classic" aria-pressed="true">Klasický recept</button>
          <button type="button" data-mode="trn" aria-pressed="false">Tabular Recipe Notation</button>
        </div>
        <div class="recipe-view classic-view">{classic}</div>
        <div class="recipe-view trn-view" hidden>{tables}</div>{notes_block}
        <details class="transcript">
          <summary>Přepis původního zápisu</summary>
          <pre>{h(recipe["transcript"].rstrip())}</pre>
          <a class="no-print" href="{h(recipe["source"])}" target="_blank" rel="noopener">Otevřít zdrojovou fotku</a>
        </details>
      </article>
'''


def planner_row(recipe):
    key = recipe["id"]
    title = h(recipe["title"])
    options = []
    for ingredient_key, entry in recipe["ingredients"].items():
        if "options" in entry:
            choices = "".join(f'<option value="{index}">{h(option["label"])}</option>' for index, option in enumerate(entry["options"]))
            options.append(f'\n        <select data-option="{h(ingredient_key)}" aria-label="Varianta suroviny · {title}">{choices}</select>')
    return f'''
      <div class="planner-row" data-recipe="{h(key)}">
        <label class="planner-recipe"><input type="checkbox" class="include"> <span>{title}</span></label>
        <label class="batch-count"><span>Dávek</span>
          <input type="number" class="batches" aria-label="Počet dávek · {title}" min="0.25" step="0.25" value="1" disabled>
        </label>{"".join(options)}
      </div>
'''


def recipe_group(title, contents, open_by_default):
    expanded = " open" if open_by_default else ""
    return (
        f'<details class="recipe-group"{expanded}>\n'
        f'  <summary>{h(title)}</summary>\n'
        f'  <div class="recipe-group-items">\n{contents}\n  </div>\n'
        '</details>'
    )


def main():
    definitions = yaml.safe_load((ROOT / "definitions.yaml").read_text(encoding="utf-8"))
    units, unit_ids = load_units(definitions["units"])
    recipes_by_path = {
        path: yaml.safe_load(path.read_text(encoding="utf-8")) for path in sorted((ROOT / "recipes").glob("*.yaml"))
    }
    if not recipes_by_path or len({recipe["id"] for recipe in recipes_by_path.values()}) != len(recipes_by_path):
        raise ValueError("Receptář potřebuje recepty s jedinečnými ID")
    sections = definitions["recipe_sections"]
    grouped_recipes = {section["id"]: [] for section in sections}
    if not sections or len(grouped_recipes) != len(sections):
        raise ValueError("Receptář potřebuje sekce s jedinečnými ID")
    for path, recipe in recipes_by_path.items():
        default_section = "ceka-na-overeni" if recipe.get("needs_review") is True else "overeno"
        section_id = recipe.get("section", default_section)
        if not isinstance(section_id, str) or section_id not in grouped_recipes:
            raise ValueError(f"{recipe['id']}: neznámá sekce receptu {section_id!r}")
        validate_section_ingredients(recipe, path)
        grouped_recipes[section_id].append(recipe)
        recipe["ingredients"] = {
            key: resolve_ingredient(entry, definitions["ingredients"], unit_ids, f"{recipe['id']}/{key}")
            for key, entry in recipe["ingredients"].items()
        }

    picker = []
    planner = []
    recipes = []
    for section in sections:
        group = grouped_recipes[section["id"]]
        if not group:
            continue
        first_group = not recipes
        buttons = []
        for index, recipe in enumerate(group):
            selected = str(first_group and index == 0).lower()
            buttons.append(
                f'<button type="button" data-target="{h(recipe["id"])}" aria-pressed="{selected}">{h(recipe["title"])}</button>'
            )
        picker.append(recipe_group(section["title"], "\n".join(buttons), first_group))
        planner.append(recipe_group(section["title"], "".join(planner_row(recipe) for recipe in group).strip("\n"), first_group))
        recipes.extend(group)

    shopping_data = {recipe["id"]: recipe["ingredients"] for recipe in recipes}
    substitutions = {
        "PICKER": "\n          ".join(picker),
        "RECIPES": "".join(recipe_article(recipe, index, units) for index, recipe in enumerate(recipes)),
        "PLANNER": "\n            ".join(planner),
        "DATA": json.dumps({"recipes": shopping_data, "units": units}, ensure_ascii=False).replace("<", "\\u003c"),
        "STYLE": (ROOT / "web_src" / "recepty.css").read_text(encoding="utf-8"),
        "SCRIPT": (ROOT / "web_src" / "recepty.js").read_text(encoding="utf-8"),
    }
    page = (ROOT / "web_src" / "recepty.html").read_text(encoding="utf-8")
    for marker, value in substitutions.items():
        page = page.replace(f"<!-- {marker} -->", value)
    (ROOT / "recepty.html").write_text(page, encoding="utf-8", newline="\n")
    print(f"recepty.html: {len(recipes)} recepty")


if __name__ == "__main__":
    try:
        main()
    except RecipeValidationError as error:
        raise SystemExit(str(error)) from None
