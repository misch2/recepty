"use strict";

const { recipes, units: unitData } = JSON.parse(document.querySelector("#recipe-data").textContent);
const units = new Map(Object.entries(unitData));
const screens = {
  recipes: document.querySelector("#recipes-screen"),
  shop: document.querySelector("#shop-screen"),
};
const recipeList = document.querySelector(".recipe-list");
const recipeButtons = Array.from(recipeList.querySelectorAll("[data-target]"));
const recipeSeparator = recipeList.querySelector(".recipe-separator");
const reviewBoundary = recipeButtons.indexOf(recipeSeparator?.nextElementSibling);
const planner = document.querySelector("#planner");
const plannerRows = Array.from(planner.querySelectorAll(".planner-row"));
const results = document.querySelector("#shopping-results");
const selectedCount = document.querySelector("#selected-count");
const copyShop = document.querySelector("#copy-shop");
const printShop = document.querySelector("#print-shop");
const yieldDialog = document.querySelector("#yield-dialog");
const yieldText = document.querySelector("#yield-text");
const modeStorageKey = "vanocni-receptar:v1:recipe-mode";
let recipeMode = storedRecipeMode();
let editingYield;
const maximumFractionDigits = 4;
const formatter = new Intl.NumberFormat("cs-CZ", { maximumFractionDigits });

function showScreen(screen) {
  for (const [name, element] of Object.entries(screens)) element.hidden = name !== screen;
  document.querySelectorAll("[data-screen]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.screen === screen));
  });
}

function showRecipe(key) {
  showMode(document.getElementById("recipe-" + key), recipeMode);
  for (const id of Object.keys(recipes)) document.getElementById("recipe-" + id).hidden = id !== key;
  recipeButtons.forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.target === key));
  });
}

function yieldStorageKey(button) {
  return "vanocni-receptar:v1:yield:" + button.closest("article").id;
}

function storedYield(button) {
  try {
    return localStorage.getItem(yieldStorageKey(button)) || "";
  } catch {
    return "";
  }
}

function displayYield(button, override) {
  const value = override || button.dataset.sourceYield;
  const line = button.previousElementSibling;
  line.querySelector("span").textContent = value;
  line.hidden = !value;
  button.textContent = value ? "Upravit výtěžnost" : "Doplnit výtěžnost";
}

function storedRecipeMode() {
  try {
    return localStorage.getItem(modeStorageKey) === "trn" ? "trn" : "classic";
  } catch {
    return "classic";
  }
}

function showMode(recipe, mode) {
  for (const button of recipe.querySelectorAll("[data-mode]")) {
    const active = button.dataset.mode === mode;
    recipe.querySelector("." + button.dataset.mode + "-view").hidden = !active;
    button.setAttribute("aria-pressed", String(active));
  }
}

function selectedRecipes() {
  const selected = [];
  for (const row of plannerRows) {
    const included = row.querySelector(".include").checked;
    const count = row.querySelector(".batches");
    count.disabled = !included;
    if (included) {
      selected.push({
        title: row.querySelector(".planner-recipe span").textContent,
        ingredients: recipes[row.dataset.recipe],
        batches: count.valueAsNumber,
        valid: count.validity.valid && Number.isFinite(count.valueAsNumber),
        options: Object.fromEntries(Array.from(row.querySelectorAll("[data-option]"), (select) => [
          select.dataset.option,
          Number(select.value),
        ])),
      });
    }
  }
  return selected;
}

function shoppingTotals(selected) {
  const measured = new Map();
  const unmeasured = new Map();
  const optional = new Map();
  for (const recipe of selected) {
    for (const [key, entry] of Object.entries(recipe.ingredients)) {
      const item = entry.options ? entry.options[recipe.options[key]] : entry;
      if (item.measure !== undefined) {
        const group = item.optional ? optional : unmeasured;
        group.set(item.name + "\n" + item.measure, [item.name, item.measure]);
        continue;
      }

      const [unit, factor] = units.get(item.unit)?.convert ?? [item.unit, 1];
      const scale = recipe.batches * factor;
      const [lower, upper = lower] = [].concat(item.amount);
      if (item.optional) {
        const quantity = formatTotal({ unit, min: lower * scale, max: upper * scale });
        optional.set(item.name + "\n" + quantity, [item.name, quantity]);
        continue;
      }
      const totalKey = item.name + "\n" + unit;
      const total = measured.get(totalKey) || { name: item.name, unit, min: 0, max: 0 };
      total.min += lower * scale;
      total.max += upper * scale;
      measured.set(totalKey, total);
    }
  }
  const byName = ([a], [b]) => a.localeCompare(b, "cs");
  return {
    measured: Array.from(measured.values(), (item) => [item.name, formatTotal(item)]).sort(byName),
    unmeasured: Array.from(unmeasured.values()).sort(byName),
    optional: Array.from(optional.values()).sort(byName),
  };
}

function formatTotal({ unit, min, max }) {
  const scale = 10 ** maximumFractionDigits;
  const amount = Math.round(max * scale) / scale;
  const lower = formatter.format(Math.round(min * scale) / scale);
  const upper = formatter.format(amount);
  const quantity = lower === upper ? upper : lower + "–" + upper;
  const definition = units.get(unit);
  if (!definition) return quantity + " " + unit;

  const label = Number.isInteger(amount)
    ? definition.whole.find(([minimum]) => amount >= minimum)?.[1] ?? definition.label
    : definition.decimal;
  return quantity + " " + label;
}

function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content) node.textContent = content;
  if (className) node.className = className;
  return node;
}

function addShoppingGroup(title, entries) {
  if (!entries.length) return;
  const section = element("section", "", "shop-group");
  if (title) section.append(element("h3", title));
  const list = element("ul", "", "ingredient-list");
  for (const [name, quantity] of entries) {
    const row = element("li");
    row.append(element("span", name), element("strong", quantity));
    list.append(row);
  }
  section.append(list);
  results.append(section);
}

function updateShopping() {
  const selected = selectedRecipes();
  const valid = selected.length > 0 && selected.every((recipe) => recipe.valid);
  selectedCount.hidden = selected.length === 0;
  selectedCount.textContent = selected.length;
  copyShop.disabled = !valid;
  printShop.disabled = !valid;
  results.replaceChildren();
  if (!valid) {
    const message = selected.length
      ? "U vybraných receptů zadej počet dávek od 0,25 v krocích po čtvrtině."
      : "Zaškrtni recepty, které chceš péct.";
    results.append(element("p", message, "empty-state"));
    return;
  }

  const summary = selected.map(({ title, batches }) => title + " × " + formatter.format(batches)).join(" · ");
  results.append(element("p", summary, "shopping-summary"));
  const totals = shoppingTotals(selected);
  addShoppingGroup("", totals.measured);
  addShoppingGroup("Orientačně nebo bez množství", totals.unmeasured);
  addShoppingGroup("Volitelné", totals.optional);
}

function tableAsTsv(table) {
  const rowSpans = [];
  const lines = [];
  for (const row of table.tBodies[0].rows) {
    const columns = [];
    let column = 0;
    for (const cell of row.cells) {
      while (rowSpans[column]) {
        columns[column] = "";
        rowSpans[column] -= 1;
        column += 1;
      }
      columns[column] = cell.innerText.trim().replace(/\s*\n\s*/g, " · ");
      rowSpans[column] = cell.rowSpan - 1;
      column += 1;
    }
    while (column < rowSpans.length) {
      columns[column] = "";
      rowSpans[column] = Math.max(0, rowSpans[column] - 1);
      column += 1;
    }
    lines.push(columns.join("\t"));
  }
  return lines.join("\n");
}

function listAsText(list) {
  return Array.from(list.children, (item, index) => {
    const prefix = list.tagName === "OL" ? (index + 1) + ". " : "• ";
    return prefix + item.innerText.trim().replace(/\s*\n\s*/g, " · ");
  }).join("\n");
}

function copyText(parts) {
  return parts.flatMap((part) => {
    if (part.matches("h1, h2, p")) return part.innerText;
    const fields = part.querySelectorAll("h2, h3, ul, ol, table, p");
    return Array.from(fields, (node) => {
      if (node.matches("ul, ol")) return listAsText(node);
      if (node.matches("table")) return tableAsTsv(node);
      return node.innerText;
    });
  }).join("\n\n");
}

function copyMarkup(parts) {
  const root = element("div");
  root.append(...parts.map((part) => part.cloneNode(true)));
  for (const wrapper of root.querySelectorAll(".table-wrap")) wrapper.replaceWith(...wrapper.childNodes);
  for (const table of root.querySelectorAll("table")) table.style.borderCollapse = "collapse";
  for (const cell of root.querySelectorAll("th, td")) {
    cell.style.border = "1px solid #bbb";
    cell.style.padding = "5px";
    cell.style.verticalAlign = "middle";
    if (cell.classList.contains("trn-step")) cell.style.backgroundColor = "#e4ede7";
  }
  for (const amount of root.querySelectorAll(".ingredient-list strong")) amount.prepend(" ");
  return root.innerHTML;
}

function announce(message) {
  const status = document.querySelector("#status");
  clearTimeout(announce.timer);
  status.hidden = false;
  status.textContent = message;
  announce.timer = setTimeout(() => { status.hidden = true; }, 2500);
}

async function copyParts(parts) {
  const plain = copyText(parts);
  const html = copyMarkup(parts);
  try {
    const clipboard = navigator.clipboard;
    if (clipboard && window.ClipboardItem) {
      await clipboard.write([new ClipboardItem({
        "text/plain": new Blob([plain], { type: "text/plain" }),
        "text/html": new Blob([html], { type: "text/html" }),
      })]);
      announce("Zkopírováno");
      return;
    }
  } catch {
    // Local file and embedded viewers can restrict direct clipboard access.
  }

  const writeCopy = (event) => {
    event.clipboardData.setData("text/plain", plain);
    event.clipboardData.setData("text/html", html);
    event.preventDefault();
  };
  document.addEventListener("copy", writeCopy, { once: true });
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    // Offer a selectable text version when automated copying is unavailable.
  } finally {
    document.removeEventListener("copy", writeCopy);
  }
  if (copied) {
    announce("Zkopírováno");
  } else {
    const box = document.querySelector("#copy-text");
    box.value = plain;
    document.querySelector("#copy-dialog").showModal();
    box.select();
  }
}

for (const button of document.querySelectorAll("[data-screen]")) {
  button.addEventListener("click", () => showScreen(button.dataset.screen));
}
document.querySelector(".wordmark").addEventListener("click", (event) => {
  event.preventDefault();
  showScreen("recipes");
});
for (const button of recipeButtons) {
  button.addEventListener("click", () => showRecipe(button.dataset.target));
}
const recipeSearch = document.querySelector("#recipe-search");
function searchKey(value) {
  return value.toLocaleLowerCase("cs").normalize("NFD").replace(/\p{M}/gu, "");
}
recipeSearch.addEventListener("input", () => {
  const query = searchKey(recipeSearch.value.trim());
  for (const button of recipeButtons) button.hidden = !searchKey(button.textContent).includes(query);
  document.querySelector("#no-recipe-match").hidden = recipeButtons.some((button) => !button.hidden);
  if (recipeSeparator) {
    recipeSeparator.hidden = !recipeButtons.slice(0, reviewBoundary).some((button) => !button.hidden)
      || !recipeButtons.slice(reviewBoundary).some((button) => !button.hidden);
  }
});
document.querySelector("#cancel-yield").addEventListener("click", () => yieldDialog.close());
document.querySelector("#yield-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const value = yieldText.value.trim();
  try {
    const key = yieldStorageKey(editingYield);
    if (value) localStorage.setItem(key, value);
    else localStorage.removeItem(key);
    announce("Výtěžnost uložena");
  } catch {
    announce("Výtěžnost platí do zavření stránky");
  }
  displayYield(editingYield, value);
  yieldDialog.close();
});
for (const recipe of document.querySelectorAll(".recipe-sheet")) {
  if (!recipe.hidden) showMode(recipe, recipeMode);
  for (const button of recipe.querySelectorAll("[data-mode]")) {
    button.addEventListener("click", () => {
      recipeMode = button.dataset.mode;
      showMode(recipe, recipeMode);
      try {
        localStorage.setItem(modeStorageKey, recipeMode);
      } catch {
        // The preference still applies while the page is open.
      }
    });
  }
  const edit = recipe.querySelector(".edit-yield");
  displayYield(edit, storedYield(edit));
  edit.addEventListener("click", () => {
    editingYield = edit;
    yieldText.value = edit.previousElementSibling.querySelector("span").textContent;
    yieldDialog.showModal();
  });
  recipe.querySelector(".add-recipe").addEventListener("click", () => {
    const row = plannerRows.find((candidate) => "recipe-" + candidate.dataset.recipe === recipe.id);
    row.querySelector(".include").checked = true;
    updateShopping();
    announce("Přidáno do nákupního seznamu");
  });
  recipe.querySelector(".copy-recipe").addEventListener("click", () => {
    copyParts(Array.from(recipe.querySelectorAll("h1, .recipe-yield:not([hidden]), .recipe-view:not([hidden]), .recipe-notes")));
  });
  recipe.querySelector(".print-recipe").addEventListener("click", () => window.print());
}
planner.addEventListener("input", updateShopping);
copyShop.addEventListener("click", () => copyParts([document.querySelector(".shop-heading h1"), results]));
printShop.addEventListener("click", () => window.print());
updateShopping();
