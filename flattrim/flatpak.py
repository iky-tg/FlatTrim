"""Module flatpak : parsing de `flatpak list` et détection d'orphelins."""
from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from flattrim.i18n import tr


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


# Ces variables déplacent les installations : sans elles, des applications
# installées ailleurs seraient invisibles, et leurs données sembleraient oubliées.
_LOCATIONS = ("HOME", "XDG_DATA_HOME", "FLATPAK_USER_DIR", "FLATPAK_SYSTEM_DIR",
              "FLATPAK_CONFIG_DIR")
ENV = {"LC_ALL": "C.UTF-8", "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin",
       **{name: os.environ[name] for name in _LOCATIONS if name in os.environ}}


def _run(*args: str, tz: str = "") -> str:
    """Exécute flatpak avec locale C.UTF-8 et retourne stdout.
    `tz` : fuseau horaire des dates affichées, celui du système par défaut.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    proc = subprocess.run(
        ["flatpak", *args],
        capture_output=True,
        text=True,
        env={**ENV, "TZ": tz} if tz else ENV,
    )
    if proc.returncode != 0:
        if _is_auth_cancelled(proc):
            raise AuthCancelled()
        raise RuntimeError(f"flatpak {' '.join(args)}: {proc.stderr}")
    return proc.stdout


_SIZE_RE = re.compile(r"^([\d.,]+)\s*(\w+)$")
# Flatpak affiche les tailles en base 1000 (g_format_size)
_SIZE_MULT = {
    "o": 1, "b": 1, "byte": 1, "bytes": 1,
    "ko": 1000, "kb": 1000, "k": 1000,
    "mo": 1000 ** 2, "mb": 1000 ** 2, "m": 1000 ** 2,
    "go": 1000 ** 3, "gb": 1000 ** 3, "g": 1000 ** 3,
    "to": 1000 ** 4, "tb": 1000 ** 4, "t": 1000 ** 4,
}


def parse_size(s: str) -> int:
    """Convertit '537,4 Mo' en octets."""
    s = s.strip().replace(",", ".").replace("\u202f", " ").replace("\u00a0", " ")
    m = _SIZE_RE.match(s)
    if not m:
        return 0
    value = float(m.group(1))
    unit = m.group(2).lower()
    return round(value * _SIZE_MULT.get(unit, 1))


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
        env=ENV,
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


def allow_updates(r: Ref) -> None:
    """Garde un runtime épinglé (`pin`), mais le laisse se mettre à jour.

    L'épingle est posée avant de retirer le masque : une annulation ne laisse
    jamais le runtime moins protégé qu'avant.
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    pattern = f"runtime/{r.ref}"
    if pattern not in _patterns("pin", r.installation):
        _run("pin", _installation_flag(r.installation), pattern)
    _remove_patterns("mask", r)
    if is_masked(r.ref, list_masked_patterns([r])):
        # Masqué aussi par un motif plus large, à retirer à la main.
        raise RuntimeError(f"flatpak mask: {r.ref} matches a wider pattern")


def _remove_patterns(command: str, r: Ref) -> bool:
    """Retire les motifs `mask` ou `pin` qui visent exactement `r`.
    Retourne False s'il n'y en avait pas."""
    names = (r.ref, f"runtime/{r.ref}")
    installations = {r.installation}
    if command == "mask":
        # Les anciennes versions masquaient toujours dans l'installation système.
        installations.add("system")
    found = False
    for inst in sorted(installations):
        for pattern in _patterns(command, inst):
            if pattern in names:
                _run(command, _installation_flag(inst), "--remove", pattern)
                found = True
    return found


def unprotect(r: Ref) -> None:
    """Retire la protection d'un runtime (`mask` et `pin`).
    Lève AuthCancelled si l'utilisateur annule l'authentification."""
    found = [_remove_patterns(command, r) for command in ("mask", "pin")]
    if not any(found):
        # Protégé par un motif plus large (ex: org.foo.*), à retirer à la main.
        raise RuntimeError(f"flatpak mask/pin: no exact pattern for {r.ref}")


def is_masked(ref: str, patterns: list[str], kind: str = "runtime") -> bool:
    """Vrai si `ref` (ID/arch/branche, de type `kind`) correspond à un motif
    `flatpak mask` ou `flatpak pin`. Une partie vide ou absente accepte tout."""
    other = "app/" if kind == "runtime" else "runtime/"
    for pattern in patterns:
        if pattern.startswith(other):
            continue
        parts = pattern.removeprefix(f"{kind}/").split("/")
        if all(not part or fnmatch.fnmatchcase(value, part)
               for value, part in zip(ref.split("/"), parts)):
            return True
    return False


def list_protection(runtimes: list[Ref]) -> dict[tuple[str, str], str]:
    """Protection de chaque runtime, par (ref, installation).

    "full" : ni purgé ni mis à jour (pin et mask). "purge" : jamais purgé, mais
    mis à jour (pin seul, posé aussi d'office par flatpak sur un runtime
    installé explicitement). "mask" : plus mis à jour, mais un nettoyage
    automatique peut le supprimer (mask seul). "" : aucune."""
    masked = list_masked_patterns(runtimes)
    pinned = {inst: _patterns("pin", inst)
              for inst in {r.installation for r in runtimes}}
    result = {}
    for r in runtimes:
        result[(r.ref, r.installation)] = {
            (True, True): "full", (True, False): "purge",
            (False, True): "mask", (False, False): "",
        }[is_masked(r.ref, pinned[r.installation]), is_masked(r.ref, masked)]
    return result


def _list_extensions(ref: str, installation: str) -> list[str]:
    """Extensions installées d'une app ou d'un runtime (ID/arch/branche)."""
    out = _run("info", _installation_flag(installation), "--show-extensions", ref)
    return [line.split(":", 1)[1].strip().removeprefix("runtime/")
            for line in out.splitlines() if line.strip().startswith("Extension:")]


_NVIDIA_GL_RE = re.compile(r"\.GL(?:32)?\.(nvidia-.+)$")


def is_inactive_nvidia(r: Ref, gl_drivers: set[str]) -> bool:
    """Vrai pour le runtime d'un pilote Nvidia autre que celui chargé.

    Sans pilote Nvidia chargé, on ne conclut pas : la carte peut être
    simplement désactivée (portables hybrides)."""
    m = _NVIDIA_GL_RE.search(r.id)
    loaded = {d for d in gl_drivers if d.startswith("nvidia-")}
    return bool(m and loaded and m.group(1) not in loaded)


def list_gl_drivers() -> set[str]:
    """Pilotes graphiques actifs selon flatpak. Vide si inconnus."""
    try:
        return set(_run("--gl-drivers").split())
    except (AuthCancelled, RuntimeError):
        return set()


def is_dev_tool(r: Ref) -> bool:
    """Vrai pour un SDK ou une extension de SDK (sert à compiler)."""
    return "Sdk" in r.id.split(".")


def list_usage(runtimes: list[Ref]) -> dict[str, list[str]]:
    """Applications qui utilisent chaque runtime : {ref: [noms triés]}.

    Une app utilise son runtime, ses extensions, et les extensions de ceux-ci.
    Un ancien pilote Nvidia est déclaré comme extension mais ne sert plus : il
    est ignoré. Une ref présente dans deux installations a la même réponse
    pour les deux."""
    copies: dict[str, list[Ref]] = {}
    drivers = list_gl_drivers()
    for r in runtimes:
        if not is_inactive_nvidia(r, drivers):
            copies.setdefault(r.ref, []).append(r)

    extensions: dict[str, set[str]] = {}

    def extensions_of(ref: str) -> set[str]:
        if ref not in extensions:
            extensions[ref] = {
                ext for r in copies[ref]
                for ext in _list_extensions(ref, r.installation)
            }
        return extensions[ref]

    usage: dict[str, set[str]] = {r.ref: set() for r in runtimes}
    out = _run("list", "--app", "--columns=ref,runtime,installation,name")
    for line in out.splitlines():
        cells = [c.strip() for c in line.split("\t")]
        if len(cells) < 3 or "/" not in cells[0]:
            continue
        app_ref, runtime, installation = cells[:3]
        name = (cells[3] if len(cells) > 3 else "") or _split_ref(app_ref)[0]
        todo = [runtime.removeprefix("runtime/"),
                *_list_extensions(app_ref, installation)]
        seen: set[str] = set()
        while todo:
            ref = todo.pop()
            if ref in seen or ref not in copies:
                continue
            seen.add(ref)
            usage[ref].add(name)
            todo.extend(extensions_of(ref))
    return {ref: sorted(names, key=str.casefold) for ref, names in usage.items()}


def is_unused_pin(r: Ref, state: str, apps: list[str]) -> bool:
    """Vrai pour un runtime épinglé que rien n'utilise.

    Seulement épinglé ("purge") : flatpak le fait souvent d'office, et un ancien
    pilote peut rester ainsi des mois, donc à signaler. "full" est toujours un
    choix de l'utilisateur."""
    return state == "purge" and not apps and not is_dev_tool(r)


def list_unused_pins() -> list[Ref]:
    """Runtimes épinglés qui semblent inutilisés."""
    runtimes = [r for r in list_all() if r.kind == "runtime"]
    protection = list_protection(runtimes)
    if "purge" not in protection.values():
        return []
    usage = list_usage(runtimes)
    return [r for r in runtimes if is_unused_pin(
        r, protection[(r.ref, r.installation)], usage[r.ref])]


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
    """Formate un nombre d'octets en base 1000, comme flatpak."""
    units = tr("size_units").split()
    if b < 1000:
        return f"{b} {units[0]}"
    n, exp = float(b), 0
    while round(n, 1) >= 1000 and exp < len(units) - 1:
        n /= 1000
        exp += 1
    return f"{n:.1f} {units[exp]}".replace(".", tr("size_decimal"))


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

    Les refs masquées sont retirées : `remote-ls --updates` les liste, mais
    `flatpak update` ne les met jamais à jour.
    `erreur` est vide si la vérification a réussi. Elle peut accompagner une
    liste partielle, par exemple quand un seul dépôt est injoignable."""
    proc = subprocess.run(
        ["flatpak", "remote-ls", "--updates", "--columns=ref,version"],
        capture_output=True, text=True, env=ENV,
    )
    error = ""
    if proc.returncode != 0:
        error = proc.stderr.strip() or f"code {proc.returncode}"
    remote = _parse_versions(proc.stdout)
    if not remote:
        return [], error
    local: dict[str, str] = {}
    installations: dict[str, set[str]] = {}
    for line in _run("list", "--columns=ref,version,installation").splitlines():
        cells = [c.strip() for c in line.split("\t")] + ["", ""]
        name = cells[0].removeprefix("app/").removeprefix("runtime/")
        local[name] = cells[1]
        installations.setdefault(name, set()).add(cells[2] or "system")
    masked = {inst: _patterns("mask", inst)
              for inst in set().union(*installations.values())}
    updates = []
    for ref, version in remote.items():
        kind = "app" if ref.startswith("app/") else "runtime"
        name = ref.removeprefix("app/").removeprefix("runtime/")
        # Installée à deux endroits : ignorée seulement si masquée partout
        places = installations.get(name)
        if places and all(is_masked(name, masked[i], kind) for i in places):
            continue
        updates.append((ref, local.get(name) or "?", version or "?"))
    return updates, error


def list_commits() -> dict[tuple[str, str], tuple[str, str]]:
    """Commit et nom de chaque ref installée, applications d'abord :
    {(ref, installation): (commit, nom)}."""
    commits = {}
    for kind in ("--app", "--runtime"):
        out = _run("list", kind, "--columns=ref,installation,active,name")
        for line in out.splitlines():
            cells = [c.strip() for c in line.split("\t")]
            if len(cells) >= 3 and "/" in cells[0]:
                name = (cells[3] if len(cells) > 3 else "") or _split_ref(cells[0])[0]
                commits[(cells[0], cells[1])] = (cells[2], name)
    return commits


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _parse_history_time(text: str, now: datetime) -> datetime | None:
    """Convertit 'Dec 27 06:24:19'. L'année absente est déduite : la date la
    plus récente qui n'est pas dans le futur."""
    try:
        month, day, clock = text.split()
        hour, minute, second = (int(x) for x in clock.split(":"))
        month_number = _MONTHS.index(month) + 1
    except ValueError:
        return None
    for year in (now.year, now.year - 1):
        try:
            when = datetime(year, month_number, int(day), hour, minute, second)
        except ValueError:  # 29 février d'une année non bissextile
            continue
        if when <= now + timedelta(days=1):
            return when
    return None


def list_history(now: datetime | None = None) -> list[tuple[datetime, str, str, str]]:
    """Opérations encore présentes dans le journal système, par n'importe quel
    outil : [(date UTC, opération, ref complète, installation)].

    En UTC, pour qu'une même opération garde sa date si le fuseau change.
    Limité à 360 jours : flatpak n'affiche pas l'année."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    since = (now - timedelta(days=360)).strftime("%Y-%m-%d")
    out = _run("history", f"--since={since}",
               "--columns=time,change,ref,installation", tz="UTC")
    operations = []
    for line in out.splitlines():
        cells = [c.strip() for c in line.split("\t")] + ["", "", ""]
        when = _parse_history_time(cells[0], now)
        if when is not None:
            operations.append((when, cells[1], cells[2], cells[3] or "system"))
    return operations
