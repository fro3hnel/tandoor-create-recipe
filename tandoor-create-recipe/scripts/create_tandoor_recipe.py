#!/usr/bin/env python3
"""Search Tandoor entities and create nested recipes from structured JSON."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib import error, parse, request


API_URL_ENV = "TANDOOR_API_URL"
API_KEY_ENV = "TANDOOR_API_KEY"
AUTH_PREFIX_ENV = "TANDOOR_AUTH_PREFIX"
DEFAULT_BOOK_ENV = "TANDOOR_DEFAULT_BOOK"

ENTITY_PATHS = {
    "recipe": "recipe",
    "food": "food",
    "unit": "unit",
    "keyword": "keyword",
    "book": "recipe-book",
}

UNIT_ALIASES = {
    "g": "g",
    "gramm": "g",
    "gram": "g",
    "kg": "kg",
    "kilogramm": "kg",
    "mg": "mg",
    "ml": "ml",
    "milliliter": "ml",
    "millilitre": "ml",
    "cl": "cl",
    "dl": "dl",
    "l": "l",
    "liter": "l",
    "litre": "l",
    "el": "EL",
    "essloffel": "EL",
    "esslffel": "EL",
    "essloeffel": "EL",
    "tl": "TL",
    "teeloffel": "TL",
    "teelffel": "TL",
    "teeloeffel": "TL",
    "prise": "Prise",
    "stuck": "Stueck",
    "stueck": "Stueck",
    "stk": "Stueck",
    "zehe": "Zehe",
    "zehen": "Zehe",
    "bund": "Bund",
    "dose": "Dose",
    "dosen": "Dose",
    "scheibe": "Scheibe",
    "scheiben": "Scheibe",
}


class ApiError(RuntimeError):
    """Raised when the Tandoor API call fails."""


def normalize_text(value: str) -> str:
    text = value.strip().casefold()
    text = (
        text.replace("ae", "a")
        .replace("oe", "o")
        .replace("ue", "u")
        .replace("ss", "s")
    )
    text = (
        text.replace("ä", "a")
        .replace("ö", "o")
        .replace("ü", "u")
        .replace("ß", "s")
    )
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " ".join(text.split())


def canonical_unit_name(name: str) -> str:
    lookup = normalize_text(name)
    return UNIT_ALIASES.get(lookup, name.strip())


def pretty_json(data: Any) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False)


def coerce_int(value: Any, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be an integer, not a boolean")
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be an integer") from exc


def coerce_float(value: Any, field_name: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a number, not a boolean")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a number") from exc


def read_json_input(path: str) -> dict[str, Any]:
    if path == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Input is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Top-level recipe input must be a JSON object")
    return data


def extract_name(value: Any) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    if isinstance(value, dict):
        for key in ("name", "full_name", "label"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                return candidate.strip()
    return None


def extract_id(value: Any) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    if isinstance(value, dict):
        nested = value.get("id")
        if isinstance(nested, int) and not isinstance(nested, bool):
            return nested
    return None


def ensure_list(value: Any, field_name: str) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    raise ValueError(f"{field_name} must be a list")


@dataclass
class TandoorClient:
    base_url: str
    api_key: str
    auth_prefixes: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "TandoorClient":
        base_url = os.environ.get(API_URL_ENV, "").strip()
        api_key = os.environ.get(API_KEY_ENV, "").strip()
        if not base_url:
            raise ApiError(f"Missing environment variable {API_URL_ENV}")
        if not api_key:
            raise ApiError(f"Missing environment variable {API_KEY_ENV}")
        if not base_url.rstrip("/").endswith("/api"):
            base_url = base_url.rstrip("/") + "/api"
        prefix_override = os.environ.get(AUTH_PREFIX_ENV)
        prefixes = [prefix_override.strip()] if prefix_override and prefix_override.strip() else ["", "Token", "Bearer"]
        return cls(base_url=base_url.rstrip("/"), api_key=api_key, auth_prefixes=prefixes)

    def build_auth_value(self, prefix: str) -> str:
        return f"{prefix} {self.api_key}".strip()

    def build_url(self, path: str, params: dict[str, Any] | None = None) -> str:
        if path.startswith("http://") or path.startswith("https://"):
            url = path
        else:
            url = f"{self.base_url}/{path.lstrip('/')}"
        if params:
            encoded = parse.urlencode(params, doseq=True)
            if encoded:
                separator = "&" if "?" in url else "?"
                url = f"{url}{separator}{encoded}"
        return url

    def _single_request(
        self,
        method: str,
        url: str,
        prefix: str,
        payload: Any | None = None,
    ) -> Any:
        data = None
        headers = {
            "Accept": "application/json",
            "Authorization": self.build_auth_value(prefix),
        }
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url, method=method.upper(), data=data, headers=headers)
        try:
            with request.urlopen(req) as response:
                raw = response.read()
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise ApiError(f"{method.upper()} {url} failed with {exc.code}: {body}") from exc
        except error.URLError as exc:
            raise ApiError(f"{method.upper()} {url} failed: {exc.reason}") from exc

        if not raw:
            return None
        text = raw.decode("utf-8")
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text

    def request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        payload: Any | None = None,
    ) -> Any:
        url = self.build_url(path, params)
        last_error: Exception | None = None
        for index, prefix in enumerate(list(self.auth_prefixes)):
            try:
                result = self._single_request(method, url, prefix, payload)
                if index:
                    self.auth_prefixes.insert(0, self.auth_prefixes.pop(index))
                return result
            except ApiError as exc:
                message = str(exc)
                if " 401:" in message or " 403:" in message:
                    last_error = exc
                    continue
                raise
        if last_error:
            raise last_error
        raise ApiError(f"{method.upper()} {url} failed")

    def list_entities(self, entity: str, query: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
        path = ENTITY_PATHS[entity]
        params: dict[str, Any] = {"page_size": min(max(limit, 1), 100)}
        if query:
            params["query"] = query
        items: list[dict[str, Any]] = []
        next_path: str | None = f"{path}/"
        next_params: dict[str, Any] | None = params

        while next_path and len(items) < limit:
            response = self.request("GET", next_path, params=next_params)
            next_params = None
            if isinstance(response, dict) and "results" in response:
                batch = response.get("results") or []
                items.extend(batch)
                next_path = response.get("next")
            elif isinstance(response, list):
                items.extend(response)
                next_path = None
            else:
                raise ApiError(f"Unexpected list response for {entity}: {response!r}")

        return items[:limit]

    def get_entity(self, entity: str, entity_id: int) -> dict[str, Any]:
        return self.request("GET", f"{ENTITY_PATHS[entity]}/{entity_id}/")

    def create_entity(self, entity: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self.request("POST", f"{ENTITY_PATHS[entity]}/", payload=payload)


def exact_match(items: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    target = normalize_text(name)
    matches = [item for item in items if normalize_text(str(item.get("name", ""))) == target]
    if not matches:
        return None
    if len(matches) > 1:
        ids = ", ".join(str(item.get("id")) for item in matches)
        print(
            f"Warning: multiple exact matches for '{name}' found. Reusing the lowest id from: {ids}",
            file=sys.stderr,
        )
    return sorted(matches, key=lambda item: int(item.get("id", 0)))[0]


def resolve_existing_or_create(
    client: TandoorClient,
    entity: str,
    spec: Any,
    *,
    create_missing: bool = True,
) -> dict[str, Any] | None:
    if spec is None:
        return None

    entity_id = extract_id(spec)
    if entity_id is not None:
        obj = client.get_entity(entity, entity_id)
        return {"id": obj["id"], "name": obj.get("name")}

    name = extract_name(spec)
    if not name:
        raise ValueError(f"Cannot resolve {entity}: missing name or id")

    lookup_name = canonical_unit_name(name) if entity == "unit" else name.strip()
    candidates = client.list_entities(entity, query=lookup_name, limit=20)
    match = exact_match(candidates, lookup_name)
    if match:
        return {"id": match["id"], "name": match.get("name")}

    if not create_missing:
        return None

    created = client.create_entity(entity, {"name": lookup_name})
    return {"id": created["id"], "name": created.get("name")}


def resolve_book_id(client: TandoorClient, spec: Any | None) -> int | None:
    if spec is None:
        return None

    entity_id = extract_id(spec)
    if entity_id is not None:
        return entity_id

    name = extract_name(spec)
    if not name:
        raise ValueError("Recipe book must be a numeric id or a name")
    candidates = client.list_entities("book", query=name, limit=20)
    match = exact_match(candidates, name)
    if not match:
        raise ApiError(f"Recipe book '{name}' was not found")
    return int(match["id"])


def ensure_recipe_is_unique(client: TandoorClient, name: str, allow_duplicate: bool) -> None:
    if allow_duplicate:
        return
    candidates = client.list_entities("recipe", query=name, limit=20)
    match = exact_match(candidates, name)
    if match:
        raise ApiError(
            "A recipe with the same normalized name already exists: "
            f"{match.get('name')} (id={match.get('id')}). "
            "Use a more specific title or pass --allow-duplicate-recipe."
        )


def build_ingredient_payload(client: TandoorClient, ingredient: dict[str, Any], order: int) -> dict[str, Any]:
    if not isinstance(ingredient, dict):
        raise ValueError("Each ingredient must be an object")

    no_amount = bool(ingredient.get("no_amount", False))
    amount = ingredient.get("amount", 0 if no_amount else None)
    if amount is None:
        raise ValueError("Ingredient amount is required unless no_amount is true")

    payload: dict[str, Any] = {
        "amount": coerce_float(amount, "ingredient.amount"),
        "food": resolve_existing_or_create(client, "food", ingredient.get("food")),
        "unit": resolve_existing_or_create(client, "unit", ingredient.get("unit")) if ingredient.get("unit") is not None else None,
        "note": ingredient.get("note"),
        "order": coerce_int(ingredient.get("order", order), "ingredient.order"),
        "is_header": bool(ingredient.get("is_header", False)),
        "no_amount": no_amount,
        "original_text": ingredient.get("original_text"),
    }
    return payload


def build_step_payload(client: TandoorClient, step: dict[str, Any], order: int) -> dict[str, Any]:
    if not isinstance(step, dict):
        raise ValueError("Each step must be an object")
    instruction = step.get("instruction")
    if not isinstance(instruction, str) or not instruction.strip():
        raise ValueError("Each step needs a non-empty instruction")

    ingredients = ensure_list(step.get("ingredients"), "step.ingredients")
    payload: dict[str, Any] = {
        "name": step.get("name"),
        "instruction": instruction.strip(),
        "ingredients": [
            build_ingredient_payload(client, ingredient, ingredient_order)
            for ingredient_order, ingredient in enumerate(ingredients, start=1)
        ],
        "time": coerce_int(step.get("time", 0), "step.time"),
        "order": coerce_int(step.get("order", order), "step.order"),
        "show_as_header": bool(step.get("show_as_header", False)),
        "show_ingredients_table": bool(step.get("show_ingredients_table", True)),
    }
    return payload


def build_recipe_payload(client: TandoorClient, raw_recipe: dict[str, Any]) -> tuple[dict[str, Any], int | None]:
    name = raw_recipe.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Recipe name is required")

    steps = ensure_list(raw_recipe.get("steps"), "steps")
    if not steps:
        raise ValueError("At least one step is required")

    keywords = ensure_list(raw_recipe.get("keywords"), "keywords")
    payload: dict[str, Any] = {
        "name": name.strip(),
        "description": raw_recipe.get("description"),
        "keywords": [
            resolve_existing_or_create(client, "keyword", keyword)
            for keyword in keywords
        ],
        "steps": [
            build_step_payload(client, step, order)
            for order, step in enumerate(steps, start=1)
        ],
        "working_time": coerce_int(raw_recipe.get("working_time", 0), "working_time"),
        "waiting_time": coerce_int(raw_recipe.get("waiting_time", 0), "waiting_time"),
        "source_url": raw_recipe.get("source_url"),
        "internal": bool(raw_recipe.get("internal", False)),
        "show_ingredient_overview": bool(raw_recipe.get("show_ingredient_overview", True)),
        "servings": coerce_int(raw_recipe.get("servings", 0), "servings") if raw_recipe.get("servings") is not None else None,
        "servings_text": raw_recipe.get("servings_text"),
        "private": bool(raw_recipe.get("private", False)),
    }

    book_spec = raw_recipe.get("book")
    if book_spec is None:
        default_book = os.environ.get(DEFAULT_BOOK_ENV, "").strip()
        if default_book:
            book_spec = default_book
    book_id = resolve_book_id(client, book_spec) if book_spec is not None else None
    return payload, book_id


def command_search(args: argparse.Namespace) -> int:
    client = TandoorClient.from_env()
    results = client.list_entities(args.entity, query=args.query, limit=args.limit)
    simplified = []
    for item in results:
        simplified.append(
            {
                "id": item.get("id"),
                "name": item.get("name"),
                "full_name": item.get("full_name"),
                "description": item.get("description"),
            }
        )
    print(pretty_json(simplified))
    return 0


def command_show(args: argparse.Namespace) -> int:
    client = TandoorClient.from_env()
    result = client.get_entity(args.entity, args.id)
    print(pretty_json(result))
    return 0


def command_create(args: argparse.Namespace) -> int:
    client = TandoorClient.from_env()
    raw_recipe = read_json_input(args.input)
    if args.no_book:
        raw_recipe["book"] = None
    if args.book is not None:
        raw_recipe["book"] = args.book

    ensure_recipe_is_unique(client, str(raw_recipe.get("name", "")), args.allow_duplicate_recipe)
    payload, book_id = build_recipe_payload(client, raw_recipe)
    created = client.request("POST", "recipe/", payload=payload)

    book_entry = None
    if book_id is not None:
        book_entry = client.request(
            "POST",
            "recipe-book-entry/",
            payload={"book": book_id, "recipe": created["id"]},
        )

    result = {
        "recipe": {
            "id": created.get("id"),
            "name": created.get("name"),
            "api_url": client.build_url(f"recipe/{created.get('id')}/"),
        },
        "book_entry": {
            "id": book_entry.get("id"),
            "book": book_entry.get("book"),
        }
        if isinstance(book_entry, dict)
        else None,
    }
    print(pretty_json(result))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    search = subparsers.add_parser("search", help="Search Tandoor entities by query")
    search.add_argument("entity", choices=sorted(ENTITY_PATHS))
    search.add_argument("--query", required=True)
    search.add_argument("--limit", type=int, default=10)
    search.set_defaults(func=command_search)

    show = subparsers.add_parser("show", help="Show a Tandoor entity by id")
    show.add_argument("entity", choices=sorted(ENTITY_PATHS))
    show.add_argument("--id", required=True, type=int)
    show.set_defaults(func=command_show)

    create = subparsers.add_parser("create", help="Create a Tandoor recipe from JSON")
    create.add_argument("--input", required=True, help="Path to a JSON file or - for stdin")
    create.add_argument("--book", help="Recipe book name or id")
    create.add_argument("--no-book", action="store_true", help="Do not attach a recipe book, even if TANDOOR_DEFAULT_BOOK is set")
    create.add_argument(
        "--allow-duplicate-recipe",
        action="store_true",
        help="Allow creating a recipe even when an exact normalized recipe name already exists",
    )
    create.set_defaults(func=command_create)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except (ApiError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
