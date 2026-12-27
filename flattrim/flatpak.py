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
    installation: str = "system"  # "system" | "user" | nom personnalisé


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


_ENV = {"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"}


def _run(*args: str) -> str:
    """Exécute flatpak avec locale C.UTF-8 et retourne stdout.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    proc = subprocess.run(
        ["flatpak", *args],
        capture_output=True,
        text=True,
        env=_ENV,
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
    """Parse une sortie 'ref<TAB>size<TAB>installation' (en-tête éventuel)."""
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
                        size=parse_size(size_s), kind="",
                        installation=(parts[2].strip() if len(parts) > 2 else "")
                        or "system"))
    return refs


def list_all() -> list[Ref]:
    """Liste toutes les refs : 2 appels séparés pour tagger le kind fiable."""
    apps = _parse_list(_run("list", "--app", "--columns=ref,size,installation"))
    for a in apps:
        a.kind = "app"
    runtimes = _parse_list(_run("list", "--runtime", "--columns=ref,size,installation"))
    for r in runtimes:
        r.kind = "runtime"
    return apps + runtimes


def _installation_flag(installation: str) -> str:
    """Option flatpak qui cible une installation précise."""
    if installation in ("system", "user"):
        return f"--{installation}"
    return f"--installation={installation}"


# Ligne de transaction : " 1.<TAB>   <TAB>ID<TAB>arch<TAB>branche<TAB>r"
# (la colonne arch n'apparaît qu'avec --arch)
_OP_RE = re.compile(r"^\s*\d+\.\s*\t")


def _parse_unused(output: str) -> set[tuple[str, str]]:
    """Extrait les couples (id, branche) du tableau affiché par
    `flatpak uninstall --unused` avant la demande de confirmation."""
    result = set()
    for line in output.splitlines():
        if not _OP_RE.match(line):
            continue
        cells = [c.strip() for c in line.split("\t")[1:]]
        cells = [c for c in cells if c]
        if len(cells) >= 3 and cells[-1] == "r":
            result.add((cells[0], cells[-2]))
    return result


def _query_unused(installation: str, arch: str) -> set[tuple[str, str]]:
    """Demande à flatpak ce que `--unused` supprimerait, sans rien supprimer.

    Sans `-y` et sans entrée standard, flatpak affiche la liste puis répond
    lui-même « non » à la confirmation (code retour 1)."""
    proc = subprocess.run(
        ["flatpak", "uninstall", "--unused", "--no-related",
         _installation_flag(installation), f"--arch={arch}"],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        env=_ENV,
    )
    unused = _parse_unused(proc.stdout)
    if unused:
        return unused
    if proc.returncode == 0:
        return set()
    # Échec, ou format de sortie inconnu : ne pas faire croire qu'il n'y a rien.
    raise RuntimeError(
        f"flatpak uninstall --unused: {(proc.stderr or proc.stdout).strip()}"
    )


def list_unused(runtimes: list[Ref]) -> list[Ref]:
    """Retourne les runtimes que flatpak juge inutilisés."""
    targets = sorted({(r.installation, r.arch) for r in runtimes})
    unused = {t: _query_unused(*t) for t in targets}
    return [r for r in runtimes
            if (r.id, r.branch) in unused[(r.installation, r.arch)]]


def uninstall_commands(refs: list[Ref]) -> list[list[str]]:
    """Commandes qui suppriment exactement `refs`, une par installation.

    `--no-related` évite d'emporter des extensions que l'utilisateur
    n'a pas cochées."""
    by_installation: dict[str, list[str]] = {}
    for r in refs:
        by_installation.setdefault(r.installation, []).append(f"runtime/{r.ref}")
    return [
        ["flatpak", "uninstall", "-y", "--no-related", _installation_flag(inst), *names]
        for inst, names in by_installation.items()
    ]


def _patterns(command: str, installation: str) -> list[str]:
    """Motifs enregistrés par `flatpak mask` ou `flatpak pin`."""
    out = _run(command, _installation_flag(installation))
    return [line.strip() for line in out.splitlines() if line.strip()]


def list_masked_patterns(refs: list[Ref]) -> list[str]:
    """Motifs masqués dans toutes les installations concernées par `refs`."""
    result: list[str] = []
    for inst in sorted({"system"} | {r.installation for r in refs}):
        result += _patterns("mask", inst)
    return result


def protect(r: Ref) -> None:
    """Protège un runtime : `pin` contre la purge, `mask` contre les MAJ.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    flag = _installation_flag(r.installation)
    pattern = f"runtime/{r.ref}"
    already_pinned = pattern in _patterns("pin", r.installation)
    if not already_pinned:
        _run("pin", flag, pattern)
    try:
        _run("mask", flag, r.ref)
    except (AuthCancelled, RuntimeError):
        if not already_pinned:
            try:
                _run("pin", flag, "--remove", pattern)
            except (AuthCancelled, RuntimeError):
                pass  # reste épinglé : sans danger
        raise


def unprotect(r: Ref) -> None:
    """Retire la protection d'un runtime (`mask` et `pin`).
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    names = (r.ref, f"runtime/{r.ref}")
    found = False
    # Les anciennes versions masquaient toujours dans l'installation système.
    targets = [("mask", inst) for inst in sorted({"system", r.installation})]
    targets.append(("pin", r.installation))
    for command, inst in targets:
        for pattern in _patterns(command, inst):
            if pattern in names:
                _run(command, _installation_flag(inst), "--remove", pattern)
                found = True
    if not found:
        # Protégé par un motif plus large (ex: org.foo.*), à retirer à la main.
        raise RuntimeError(f"flatpak mask/pin: no exact pattern for {r.ref}")


def is_masked(ref: str, patterns: list[str]) -> bool:
    """Vrai si le runtime `ref` (ID/arch/branche) correspond à un motif
    `flatpak mask` ou `flatpak pin`. Une partie vide ou absente accepte tout."""
    for pattern in patterns:
        if pattern.startswith("app/"):
            continue
        parts = pattern.removeprefix("runtime/").split("/")
        if all(not part or fnmatch.fnmatchcase(value, part)
               for value, part in zip(ref.split("/"), parts)):
            return True
    return False


def list_protection(runtimes: list[Ref]) -> dict[tuple[str, str], str]:
    """Protection de chaque runtime, par (ref, installation).

    "full" : ni purgé ni mis à jour (mask). "purge" : jamais purgé, mais mis à
    jour (pin seul, posé d'office par flatpak sur un runtime installé
    explicitement). "" : aucune."""
    masked = list_masked_patterns(runtimes)
    pinned = {inst: _patterns("pin", inst)
              for inst in {r.installation for r in runtimes}}
    result = {}
    for r in runtimes:
        if is_masked(r.ref, masked):
            state = "full"
        elif is_masked(r.ref, pinned[r.installation]):
            state = "purge"
        else:
            state = ""
        result[(r.ref, r.installation)] = state
    return result


def find_orphans(keep_dev_tools: bool = True) -> Usage:
    """Liste les refs installées et les orphelins proposés à la purge.

    Orphelin = jugé inutilisé par flatpak, non protégé, et pas un SDK
    (si keep_dev_tools)."""
    all_refs = list_all()
    u = Usage(
        apps=[r for r in all_refs if r.kind == "app"],
        runtimes=[r for r in all_refs if r.kind == "runtime"],
        total_bytes=sum(r.size for r in all_refs),
    )
    masked = list_masked_patterns(u.runtimes)
    for r in list_unused(u.runtimes):
        if keep_dev_tools and r.id.endswith(".Sdk"):
            continue
        if is_masked(r.ref, masked):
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


def _parse_versions(output: str) -> dict[str, str]:
    """Parse 'ref<TAB>version'. La version est vide pour beaucoup de runtimes."""
    result = {}
    for line in output.splitlines():
        ref, _, version = line.partition("\t")
        ref = ref.strip()
        if ref and ref != "Ref":
            result[ref] = version.strip()
    return result


def list_updates() -> tuple[list[tuple[str, str, str]], str]:
    """Retourne ([(ref, version installée, version disponible)], erreur).

    `erreur` est vide si la vérification a réussi. Elle peut accompagner une
    liste partielle, par exemple quand un seul dépôt est injoignable."""
    proc = subprocess.run(
        ["flatpak", "remote-ls", "--updates", "--columns=ref,version"],
        capture_output=True, text=True, env=_ENV,
    )
    error = ""
    if proc.returncode != 0:
        error = proc.stderr.strip() or f"code {proc.returncode}"
    remote = _parse_versions(proc.stdout)
    local = {
        ref.removeprefix("app/").removeprefix("runtime/"): version
        for ref, version in _parse_versions(
            _run("list", "--columns=ref,version")).items()
    }
    updates = [
        (ref,
         local.get(ref.removeprefix("app/").removeprefix("runtime/")) or "?",
         version or "?")
        for ref, version in remote.items()
    ]
    return updates, error
