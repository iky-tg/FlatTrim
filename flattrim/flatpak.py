"""Module flatpak : parsing de `flatpak list` et détection d'orphelins."""
from __future__ import annotations

import fnmatch
import re
import subprocess
from dataclasses import dataclass, field


@dataclass
class Ref:
    ref: str
    id: str
    arch: str
    branch: str
    size: int
    kind: str  # "app" | "runtime"


@dataclass
class Usage:
    apps: list[Ref] = field(default_factory=list)
    runtimes: list[Ref] = field(default_factory=list)
    orphans: list[Ref] = field(default_factory=list)
    total_bytes: int = 0
    orphan_bytes: int = 0


class AuthCancelled(Exception):
    """Levée quand l'utilisateur annule une demande d'authentification."""
    pass


def _is_auth_cancelled(proc) -> bool:
    """Détecte une annulation d'authentification dans la sortie de flatpak."""
    out = ((proc.stdout or "") + (proc.stderr or "")).lower()
    markers = [
        "cancelled",
        "canceled",
        "authentication failed",
        "not authorized",
        "action cancelled",
    ]
    return any(m in out for m in markers)


def _run(*args: str) -> str:
    """Exécute flatpak avec locale C.UTF-8 et retourne stdout.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    proc = subprocess.run(
        ["flatpak", *args],
        capture_output=True,
        text=True,
        env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
    )
    if proc.returncode != 0:
        if _is_auth_cancelled(proc):
            raise AuthCancelled()
        raise RuntimeError(f"flatpak {' '.join(args)}: {proc.stderr}")
    return proc.stdout


_SIZE_RE = re.compile(r"^([\d.,]+)\s*(\w+)$")
_SIZE_MULT = {
    "o": 1, "b": 1,
    "ko": 1024, "kb": 1024, "k": 1024,
    "mo": 1024 ** 2, "mb": 1024 ** 2, "m": 1024 ** 2,
    "go": 1024 ** 3, "gb": 1024 ** 3, "g": 1024 ** 3,
    "to": 1024 ** 4, "tb": 1024 ** 4, "t": 1024 ** 4,
}


def parse_size(s: str) -> int:
    """Convertit '537,4 Mo' en octets."""
    s = s.strip().replace(",", ".").replace("\u202f", " ").replace("\u00a0", " ")
    m = _SIZE_RE.match(s)
    if not m:
        return 0
    value = float(m.group(1))
    unit = m.group(2).lower()
    return int(value * _SIZE_MULT.get(unit, 1))


def _split_ref(ref: str) -> tuple[str, str, str]:
    """Retourne (id, arch, branch) depuis 'ID/arch/branch'."""
    parts = ref.split("/")
    if parts[0] in ("app", "runtime") and len(parts) >= 4:
        return parts[1], parts[2], parts[3]
    if len(parts) >= 3:
        return parts[0], parts[1], parts[2]
    return ref, "", ""


def _parse_list(output: str) -> list[Ref]:
    """Parse une sortie 'ref<TAB>size' (avec en-tête éventuel)."""
    refs = []
    lines = output.splitlines()
    if lines and lines[0].startswith("Ref"):
        lines = lines[1:]
    for line in lines:
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        ref, size_s = parts[0], parts[1]
        rid, arch, branch = _split_ref(ref)
        refs.append(Ref(ref=ref, id=rid, arch=arch, branch=branch,
                        size=parse_size(size_s), kind=""))
    return refs


def list_all() -> list[Ref]:
    """Liste toutes les refs : 2 appels séparés pour tagger le kind fiable."""
    apps = _parse_list(_run("list", "--app", "--columns=ref,size"))
    for a in apps:
        a.kind = "app"
    runtimes = _parse_list(_run("list", "--runtime", "--columns=ref,size"))
    for r in runtimes:
        r.kind = "runtime"
    return apps + runtimes


def _list_app_runtimes() -> list[str]:
    """Retourne les refs de runtimes utilisés par au moins une app."""
    out = _run("list", "--app", "--columns=runtime")
    seen = set()
    result = []
    for line in out.splitlines():
        line = line.strip().removeprefix("runtime/")
        if not line or line == "Runtime" or line in seen:
            continue
        seen.add(line)
        result.append(line)
    return result


def _list_extensions(runtime_ref: str) -> list[str]:
    """Parse `flatpak info --show-extensions <ref>`."""
    try:
        out = _run("info", "--show-extensions", runtime_ref)
    except RuntimeError:
        return []
    result = []
    for line in out.splitlines():
        line = line.strip()
        if not line.startswith("Extension: "):
            continue
        ref = line.removeprefix("Extension: ").removeprefix("runtime/")
        result.append(ref)
    return result


def _list_masked_patterns() -> list[str]:
    """Retourne la liste des motifs épinglés via `flatpak mask`."""
    try:
        out = _run("mask")
    except RuntimeError:
        return []
    return [line.strip() for line in out.splitlines() if line.strip()]


def mask(ref: str) -> None:
    """Épingle une ref (protégée de la purge et des MAJ).
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    _run("mask", ref)


def unmask(ref: str) -> None:
    """Retire l'épinglage d'une ref.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    _run("mask", "--remove", ref)


def is_masked(ref: str, patterns: list[str]) -> bool:
    """Vrai si `ref` correspond à un motif épinglé (wildcards supportés)."""
    for pattern in patterns:
        if fnmatch.fnmatch(ref, pattern):
            return True
        # flatpak mask accepte aussi "org.some.*" pour matcher les sous-refs
        if fnmatch.fnmatch(ref, pattern + "*"):
            return True
    return False


def _list_all_referenced_extensions() -> set[str]:
    """Parcourt chaque app installée et collecte toutes les extensions
    qu'elle déclare via `flatpak info --show-extensions <app>`.
    Retourne l'ensemble des refs d'extensions référencées (sans préfixe runtime/)."""
    try:
        apps_out = _run("list", "--app", "--columns=application")
    except RuntimeError:
        return set()

    referenced: set[str] = set()
    for line in apps_out.splitlines():
        line = line.strip()
        if not line or line == "Application ID":
            continue
        try:
            out = _run("info", "--show-extensions", line)
        except RuntimeError:
            continue
        for eline in out.splitlines():
            eline = eline.strip()
            if not eline.startswith("Extension: "):
                continue
            ext = eline.removeprefix("Extension: ").removeprefix("runtime/")
            referenced.add(ext)
    return referenced


def _list_apps_using_extension(ref: str) -> list[str]:
    """Parse `flatpak info <ref>` et retourne la liste des applications
    qui utilisent cette extension (section 'Applications using the extension')."""
    try:
        out = _run("info", ref)
    except RuntimeError:
        return []
    apps = []
    in_section = False
    for line in out.splitlines():
        stripped = line.strip()
        if stripped.startswith("Applications using the extension"):
            in_section = True
            continue
        if in_section:
            if not stripped:
                # fin de section
                if apps:
                    break
                continue
            # Les apps sont indentées (3 espaces minimum)
            if line.startswith("   ") and not line.startswith("      "):
                apps.append(stripped)
    return apps


def find_orphans(keep_dev_tools: bool = True) -> Usage:
    """Construit le graphe de dépendances et calcule les orphelins."""
    all_refs = list_all()
    app_runtimes = _list_app_runtimes()

    used: set[str] = set(app_runtimes)
    visited: set[str] = set()
    stack = list(app_runtimes)
    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)
        for ext in _list_extensions(cur):
            if ext not in used:
                used.add(ext)
                stack.append(ext)

    # Addons d'apps installées → considérés utilisés
    app_ids = {r.id for r in all_refs if r.kind == "app"}
    for r in all_refs:
        if r.kind != "runtime" or r.ref in used:
            continue
        for app_id in app_ids:
            if r.id.startswith(app_id + "."):
                used.add(r.ref)
                break

    # Vérification supplémentaire : parcourir toutes les apps installées
    # et récupérer leurs extensions déclarées. Tout ce qui est référencé
    # par au moins une app est marqué "utilisé".
    referenced_by_apps = _list_all_referenced_extensions()
    for ref in referenced_by_apps:
        used.add(ref)

    masked_patterns = _list_masked_patterns()

    u = Usage()
    for r in all_refs:
        u.total_bytes += r.size
        if r.kind == "app":
            u.apps.append(r)
        elif r.kind == "runtime":
            u.runtimes.append(r)
            if r.ref not in used:
                if keep_dev_tools and r.id.endswith(".Sdk"):
                    continue
                if is_masked(r.ref, masked_patterns):
                    continue
                u.orphans.append(r)
                u.orphan_bytes += r.size
    return u


def human_size(b: int) -> str:
    """Formate un nombre d'octets en Ko/Mo/Go."""
    if b < 1024:
        return f"{b} o"
    div, exp = 1024, 0
    n = float(b)
    while n >= 1024 and exp < 5:
        n /= 1024
        exp += 1
    return f"{n:.1f} {'KMGTP'[exp - 1]}o"


def count_available_updates() -> int:
    """Retourne le nombre de mises à jour disponibles (apps + runtimes).

    Retourne 0 en cas d'erreur (flatpak absent, réseau coupé, etc.).
    """
    try:
        proc = subprocess.run(
            ["flatpak", "remote-ls", "--updates", "--columns=ref"],
            capture_output=True,
            text=True,
            env={"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
        )
    except Exception:  # noqa: BLE001
        return 0
    if proc.returncode != 0:
        return 0
    return sum(1 for line in proc.stdout.splitlines() if line.strip())
