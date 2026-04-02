# Tandoor API Reference

## Environment

Set these variables before using the script:

```bash
export TANDOOR_API_URL="http://host:port/api"
export TANDOOR_API_KEY="tda_..."
```

Optional variables:

```bash
export TANDOOR_AUTH_PREFIX="Token"
export TANDOOR_DEFAULT_BOOK="Dinner"
```

Notes:

- `TANDOOR_API_URL` should point to the API root, usually ending in `/api`.
- If `TANDOOR_AUTH_PREFIX` is unset, the script tries `Authorization: <key>`, `Authorization: Token <key>`, and `Authorization: Bearer <key>` until one works.
- If `TANDOOR_DEFAULT_BOOK` is unset, the script does not attach a recipe book explicitly and leaves book handling to normal Tandoor behavior.

## Supported Commands

```bash
python3 scripts/create_tandoor_recipe.py search recipe --query "Pizza"
python3 scripts/create_tandoor_recipe.py search food --query "Mortadella"
python3 scripts/create_tandoor_recipe.py show recipe --id 42
python3 scripts/create_tandoor_recipe.py create --input /tmp/tandoor-recipe.json
```

Entities for `search` and `show`:

- `recipe`
- `food`
- `unit`
- `keyword`
- `book`

## Recipe JSON Schema

The `create` command expects JSON with this shape:

```json
{
  "name": "After Work TexMex Bowl",
  "description": "Schnelle Bowl mit Reis, Haehnchen und Limetten-Joghurt.",
  "servings": 2,
  "servings_text": "2 Portionen",
  "working_time": 25,
  "waiting_time": 0,
  "keywords": ["After Work", "TexMex", "Haehnchen"],
  "private": false,
  "internal": false,
  "show_ingredient_overview": true,
  "book": null,
  "steps": [
    {
      "name": "Reis garen",
      "instruction": "Den Reis nach Packungsangabe garen.",
      "time": 15,
      "ingredients": [
        {"amount": 150, "unit": "g", "food": "Langkornreis"},
        {"amount": 300, "unit": "ml", "food": "Wasser"}
      ]
    },
    {
      "name": "Haehnchen und Toppings zubereiten",
      "instruction": "Haehnchen anbraten und die Bowl mit Toppings vollenden.",
      "time": 10,
      "ingredients": [
        {"amount": 300, "unit": "g", "food": "Haehnchenbrust", "note": "in Streifen"},
        {"amount": 1, "unit": "EL", "food": "Olivenoel"},
        {"amount": 150, "unit": "g", "food": "Mais"},
        {"amount": 1, "unit": "Stueck", "food": "Avocado"}
      ]
    }
  ]
}
```

## Field Notes

- `name`: required recipe title.
- `description`: optional short summary.
- `servings`: optional integer.
- `servings_text`: optional display string.
- `working_time` and `waiting_time`: minutes as integers.
- `keywords`: optional list of keyword names or objects with `name` or `id`.
- `book`: optional recipe book name or numeric ID. Omit or set `null` to avoid explicit recipe-book assignment.
- `steps`: required list.

Step fields:

- `name`: optional but recommended.
- `instruction`: required instruction text.
- `time`: optional integer minutes.
- `ingredients`: list of structured ingredients for that step.

Ingredient fields:

- `food`: string name, numeric ID, or object with `name` or `id`.
- `unit`: string name, numeric ID, object with `name` or `id`, or `null`.
- `amount`: numeric. Use `0` together with `no_amount: true` if no quantity should be shown.
- `note`: optional note.
- `original_text`: optional raw ingredient text.
- `no_amount`: optional boolean.

## Duplicate Handling

The script first searches for exact normalized matches:

- Foods by `name`
- Units by canonical metric aliases and `name`
- Keywords by `name`
- Recipe books by `name`
- Recipes by `name`

If an exact recipe name already exists, creation stops unless `--allow-duplicate-recipe` is passed.

If a food, unit, or keyword does not exist, the script creates it automatically.

## Referencing Existing Recipes

Use this pattern when the user references an existing Tandoor recipe:

```bash
python3 scripts/create_tandoor_recipe.py search recipe --query "Pizza Teig"
python3 scripts/create_tandoor_recipe.py show recipe --id 42
```

Read the returned recipe JSON, adapt only the relevant parts, and create a new recipe instead of modifying the existing one.
