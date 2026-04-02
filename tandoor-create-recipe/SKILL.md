---
name: tandoor-create-recipe
description: Entwickelt aus lockeren Rezeptideen vollstaendige deutschsprachige Rezepte mit metrischen Einheiten und legt sie per Tandoor-API in Tandoor Recipes an. Use when Codex aus einer Idee, Zutatenliste oder einem Wunschgericht einen Rezeptentwurf erzeugen, vorhandene Tandoor-Rezepte als Basis einarbeiten, Duplikate bei Foods, Units, Keywords und Rezeptnamen vermeiden oder ein neues Rezept strukturiert in Tandoor speichern soll.
---

# Tandoor Create Recipe

## Overview

Verwende diesen Skill, um aus einer groben Rezeptidee einen belastbaren Rezeptentwurf zu machen und ihn anschliessend in Tandoor anzulegen. Arbeite standardmaessig auf Deutsch, mit metrischen Einheiten und mit einem sichtbaren Entwurf vor dem Speichern, ausser der Prompt verlangt ausdruecklich das direkte Anlegen ohne Entwurf.

## Defaults

- Schreibe Rezepttitel, Beschreibungen, Zutaten und Zubereitung auf Deutsch.
- Verwende metrische Einheiten.
- Zeige vor dem Speichern einen Entwurf, ausser der Nutzer schreibt eindeutig Dinge wie "direkt anlegen", "ohne Entwurf" oder "sofort speichern".
- Vermeide Duplikate. Suche zuerst nach vorhandenen Foods, Units, Keywords und Rezepten. Lege neue Eintraege nur an, wenn kein passender Treffer existiert.
- Lies `TANDOOR_API_URL` und `TANDOOR_API_KEY` aus der Umgebung.
- Verlasse dich fuer das Rezeptbuch auf Tandoor-Standardverhalten, solange der Nutzer kein bestimmtes Rezeptbuch nennt und `TANDOOR_DEFAULT_BOOK` nicht gesetzt ist.

## Workflow

1. Verstehen
- Bestimme Gericht, Stil, Portionszahl, Zeitbudget, Einschraenkungen, Geraete und besondere Anforderungen.
- Erkenne, ob der Nutzer ein vorhandenes Tandoor-Rezept als Basis verwenden will. Beispiel: "nutze dafuer mein Pizza-Teig-Rezept".
- Frage nur nach, wenn kritische Angaben fehlen. Sonst triff sinnvolle Annahmen und mache sie im Entwurf sichtbar.

2. Vorhandene Tandoor-Inhalte pruefen
- Suche bei Rezeptbezug zuerst mit [scripts/create_tandoor_recipe.py](scripts/create_tandoor_recipe.py) nach passenden Rezepten.
- Hole vorhandene Rezepte mit `show recipe`, wenn Zutaten, Teigbasis, Garzeiten oder Prozessschritte uebernommen oder adaptiert werden sollen.
- Ueberschreibe oder veraendere niemals das bestehende Basisrezept. Verwende es nur als Quelle.

3. Entwurf erstellen
- Erzeuge einen vollstaendigen Rezeptentwurf mit Name, Kurzbeschreibung, Portionen, Zeiten, Keywords, Zutaten und Schritten.
- Halte Zutaten strukturiert pro Schritt. Verwende keine separaten Zutatenueberschriften, wenn sie vermeidbar sind. Nutze stattdessen sprechende Schrittnamen.
- Vermeide einheitenlose Zutaten. Nutze lieber `Stueck`, `Prise`, `EL`, `TL`, `g`, `kg`, `ml` oder `l`.
- Wenn der Nutzer keinen Sofortspeicherwunsch formuliert hat, zeige den Entwurf erst in lesbarer Form und warte auf Freigabe zum Speichern.

4. Rezept in JSON ueberfuehren
- Verwende das JSON-Schema in [references/tandoor-api.md](references/tandoor-api.md).
- Halte Felder knapp und sauber. Lass unnoetige Felder weg.
- Setze `book` nur, wenn der Nutzer ein Rezeptbuch nennt oder `TANDOOR_DEFAULT_BOOK` gesetzt ist.
- Vermeide denselben Rezeptnamen erneut, wenn bereits ein exakter Treffer in Tandoor existiert. Passe den Titel an oder klaere den Konflikt.

5. In Tandoor anlegen
- Fuehre das Anlegen mit [scripts/create_tandoor_recipe.py](scripts/create_tandoor_recipe.py) aus.
- Verwende `search`, um vorhandene Rezepte, Foods, Units, Keywords oder Buecher zu finden.
- Verwende `show recipe`, um bestehende Rezeptdetails abzurufen.
- Verwende `create`, um das neue Rezept anzulegen. Das Skript loest vorhandene Foods, Units und Keywords auf, legt fehlende Eintraege bei Bedarf an und erstellt danach das Rezept.

6. Ergebnis berichten
- Gib mindestens Rezept-ID und Rezeptname zurueck.
- Melde, wenn neue Foods, Units oder Keywords angelegt werden mussten.
- Wenn die API nicht erreichbar ist oder Authentifizierung fehlschlaegt, stoppe klar und melde die Ursache statt eine erfolgreiche Anlage zu behaupten.

## Commands

```bash
python3 scripts/create_tandoor_recipe.py search recipe --query "Pizza Teig"
python3 scripts/create_tandoor_recipe.py show recipe --id 42
python3 scripts/create_tandoor_recipe.py create --input /tmp/tandoor-recipe.json
python3 scripts/create_tandoor_recipe.py create --input /tmp/tandoor-recipe.json --book "Dinner"
```

## Example Prompts

- Erstelle mir eine einfache After Work TexMex Bowl mit Haehnchen.
- Erstelle mir ein Rezept fuer saftige Zimtschnecken mit Kardamom.
- Erstelle mir ein Rezept fuer eine Pizza mit Mortadella, Pistazien und Rucola und nutze dafuer mein Pizza-Teig-Rezept.

## Input Contract

Nutze fuer `create` ausschliesslich JSON. Die erwartete Struktur steht in [references/tandoor-api.md](references/tandoor-api.md).

## Failure Handling

- Wenn mehrere exakte Treffer fuer ein Food, Keyword oder Rezeptbuch existieren, bevorzuge keinen zufaelligen neuen Eintrag. Nutze den bestehenden Treffer mit Warnhinweis oder frage nach, wenn die Auswahl fachlich relevant ist.
- Wenn die Instanz `401` oder `403` liefert, pruefe `TANDOOR_API_KEY` und setze optional `TANDOOR_AUTH_PREFIX` auf `Token` oder `Bearer`.
- Wenn der Nutzer einen Entwurf sehen will oder nicht explizit darauf verzichtet, fuehre `create` noch nicht aus.
- Speichere API-URL und API-Key nie in Skill-Dateien.

## Resources

- [scripts/create_tandoor_recipe.py](scripts/create_tandoor_recipe.py): Suche nach vorhandenen Tandoor-Objekten, lese bestehende Rezepte aus und lege neue Rezepte an.
- [references/tandoor-api.md](references/tandoor-api.md): Enthaelt Umgebungsvariablen, JSON-Schema und CLI-Beispiele.
