"""kubara.project.library -- model cards, bundled libraries and the file-access policy.

Three promises, each of which is a rule and not a preference:

1. **A design never reads a file path it was not given.**  v0.8 refused ``.include``/``.lib`` inside
   a netlist because a netlist that can read the filesystem is a remote-code-execution vector with a
   circuit editor's face.  This module is the one place that *may* read model text, and only from an
   allow-list of files bundled inside the release's own ``models/`` directory.  Anything else raises
   :class:`LibraryPolicyError` naming the file and the rule.
2. **A card is recorded with its provenance and licence.**  Every card that reaches a netlist is
   tagged "generic educational approximation" or the licence the catalog states, because presenting a
   generic SPICE card as a manufacturer model is how simulators get trusted and boards get respun.
3. **Custom cards are part of the design, not of the engine.**  ``project.models`` carries the user's
   own ``.model`` definitions; they override nothing silently and duplicate definitions are refused.
"""
from __future__ import annotations

import json
import os
import re

from ..core.errors import NetlistError, TopologyError
from .compiler import MODEL_LIBRARY

__all__ = ["LibraryPolicyError", "BUNDLED_FILES", "bundled_cards", "bundled_card_names",
           "open_bundled", "resolve_models", "library_report", "SUPPORTED_MODEL_KINDS"]

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS_DIR = os.path.join(ROOT, "models")

#: the only files this module will read.  Adding a card means adding a bundled file *and* a test.
BUNDLED_FILES = {
    "kubara-discrete-models.lib": "SPICE model cards, generic educational approximations (MIT)",
    "component-catalog.json": "Kubara component catalogue: families, kinds, status, licences",
}

SUPPORTED_MODEL_KINDS = ("D", "NPN", "PNP", "NMOS", "PMOS", "VSWITCH", "ISWITCH", "R", "L", "C")
_CARD = re.compile(r"^\s*\.model\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z]+)\s*(\(.*\))?\s*$",
                   re.IGNORECASE)
_PARAM = re.compile(r"([A-Za-z0-9_]+)\s*=\s*([^,)]+)")


class LibraryPolicyError(TopologyError):
    """A library request tried to reach outside the bundle, or named a file that is not a library."""


class LibraryCard(dict):
    """One ``.model`` line, with where it came from."""

    def __init__(self, name: str, kind: str, params: dict[str, str], *, source: str,
                 licence: str, qualified: bool = False):
        super().__init__(name=name.upper(), kind=kind.upper(), params=params, source=source,
                         licence=licence, qualified=qualified,
                         declaration=f".model {name.upper()} {kind.upper()}("
                                     + ",".join(f"{k}={v}" for k, v in params.items()) + ")")


def open_bundled(filename: str) -> str:
    """Read a bundled library file, refusing everything else -- including paths that *look* innocent."""
    base = os.path.basename(str(filename))
    if base != str(filename) or "/" in str(filename) or "\\" in str(filename):
        raise LibraryPolicyError(f"library reference '{filename}' is a path; only bundled Kubara "
                                 f"model files may be read (allow-list: "
                                 f"{', '.join(sorted(BUNDLED_FILES))})")
    if base not in BUNDLED_FILES:
        raise LibraryPolicyError(f"'{base}' is not a bundled Kubara library file; allow-list: "
                                 + ", ".join(sorted(BUNDLED_FILES)))
    path = os.path.join(MODELS_DIR, base)
    if not os.path.isfile(path):
        raise LibraryPolicyError(f"bundled library '{base}' is missing from this installation "
                                 f"(expected models/{base})")
    if os.path.realpath(os.path.dirname(path)) != os.path.realpath(MODELS_DIR):
        raise LibraryPolicyError(f"'{base}' resolves outside the models directory")
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def parse_cards(text: str, *, source: str, licence: str) -> list[LibraryCard]:
    """Extract ``.model`` cards from library text, rejecting unsupported model kinds."""
    cards: list[LibraryCard] = []
    for line in text.splitlines():
        match = _CARD.match(line)
        if not match:
            continue
        name, kind, body = match.group(1), match.group(2).upper(), match.group(3) or "()"
        if kind not in SUPPORTED_MODEL_KINDS:
            raise NetlistError(f"{source}: model '{name}' has unsupported kind '{kind}' "
                               f"(supported: {', '.join(SUPPORTED_MODEL_KINDS)})")
        params = {k.strip(): v.strip() for k, v in _PARAM.findall(body)}
        cards.append(LibraryCard(name, kind, params, source=source, licence=licence))
    return cards


def bundled_cards() -> dict[str, LibraryCard]:
    """Every card in the bundled ``.lib`` file, keyed by upper-case model name."""
    out: dict[str, LibraryCard] = {}
    for filename, licence in BUNDLED_FILES.items():
        if not filename.endswith(".lib"):
            continue
        for card in parse_cards(open_bundled(filename), source=f"models/{filename}",
                                licence=licence):
            if card["name"] in out and out[card["name"]] != card:
                raise LibraryPolicyError(f"model '{card['name']}' is defined twice in the bundled "
                                         "libraries with different parameters")
            out[card["name"]] = card
    return out


def bundled_card_names() -> set[str]:
    return set(bundled_cards()) | {c.split()[1].upper() for c in MODEL_LIBRARY.values()}


def project_cards(project) -> dict[str, LibraryCard]:
    """The project's own model cards, validated (this is what makes a design reproducible)."""
    out: dict[str, LibraryCard] = {}
    for blob in project.models:
        name = str(blob.get("name", "")).strip().upper()
        kind = str(blob.get("kind", "")).strip().upper()
        if not name:
            raise TopologyError("a custom model card needs a name")
        if kind not in SUPPORTED_MODEL_KINDS:
            raise TopologyError(f"model '{name}': unsupported kind '{kind or 'missing'}' "
                                f"(supported: {', '.join(SUPPORTED_MODEL_KINDS)})")
        params: dict[str, str] = {}
        raw = blob.get("params", "")
        if isinstance(raw, dict):
            params = {str(k): str(v) for k, v in raw.items()}
        elif isinstance(raw, str):
            params = {k.strip(): v.strip() for k, v in _PARAM.findall(raw)}
        else:
            raise TopologyError(f"model '{name}': params must be a string 'A=1,B=2' or an object")
        card = LibraryCard(name, kind, params,
                           source=str(blob.get("source", "declared in project.models")),
                           licence=str(blob.get("licence") or blob.get("license")
                                       or "declared in project"),
                           qualified=bool(blob.get("qualified", False)))
        if name in out and out[name]["declaration"] != card["declaration"]:
            raise TopologyError(f"model '{name}' is defined twice in this project with different "
                                "parameters -- rename one, they cannot both be meant")
        out[name] = card
    return out


def resolve_models(project) -> dict:
    """Every model a design actually uses, resolved to a card, with the refusals listed.

    Precedence is explicit: project card > bundled library card > generic Kubara card, and the first
    two may not disagree silently.  The return value is what the BOM, the API and the model-library
    screen show, so the answer a user sees is the answer the compiler used.
    """
    cards = bundled_cards()
    custom = project_cards(project)
    used: dict[str, dict] = {}
    missing: list[str] = []
    for part in project.parts:
        name = str(part.model or "").strip().upper()
        if not name:
            continue
        if name in used:
            continue
        card = custom.get(name)
        origin = "project"
        if card is None:
            card = cards.get(name)
            origin = "bundled"
        if card is None:
            for kind, text in MODEL_LIBRARY.items():
                if text.split()[1].upper() == name:
                    card = LibraryCard(name, kind.upper(), {}, source="kubara generic set",
                                       licence="MIT, generic educational approximation")
                    origin = "generic"
                    break
        if card is None:
            missing.append(name)
            continue
        used[name] = {**dict(card), "origin": origin, "used_by": sorted(
            {p.ref or p.id for p in project.parts if str(p.model or '').strip().upper() == name})}
    catalogue = json.loads(open_bundled("component-catalog.json"))
    return {"models": used, "missing": sorted(missing), "notice": catalogue.get("notice", ""),
            "families": len(catalogue.get("families", [])),
            "catalogue_version": catalogue.get("version", "")}


def library_report(document: dict) -> dict:
    """API-shaped report: this design's models, the bundled library, and their licences."""
    from ..core.project import load_document

    project = load_document(document)
    resolved = resolve_models(project)
    return {"project_models": resolved["models"], "missing": resolved["missing"],
            "generic": sorted(c.split()[1] for c in MODEL_LIBRARY.values()),
            "bundled": sorted(bundled_cards()),
            "bundled_licences": dict(BUNDLED_FILES),
            "catalogue": {"version": resolved["catalogue_version"], "families": resolved["families"],
                          "notice": resolved["notice"]},
            "allowed_files": sorted(BUNDLED_FILES)}
