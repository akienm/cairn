"""What a proof reads as text, and which of those reads nothing declares.

A proof's seal stales when the bytes in its closure move: what it imports, what its SCANS globs
match (ticket 76a5e369f7b6). A repo file it reads as text and neither imports nor names in SCANS
sits outside that closure, so an edit to it leaves the green standing. This tool finds those
reads statically, by AST, and names them. One reader, for every user: build_inspector's
a_proof_declares_what_it_reads_as_text sieve (d6b28bb73a08) and each proof's own tooth that
its SCANS covers what it reads (RULE 1, outline 19.6: a proof measures only its own component,
so the check that a proof's SCANS is whole is that proof's own, through this one helper).

Moved here, unchanged, from the d6b28bb73a08 build of build_inspector, which no other
component may import. Standard library, plus validation_store for a seal's closure.
"""
from __future__ import annotations

import os
from pathlib import Path


def repo_of(path) -> Path:
    """The repo a path sits in: the nearest ancestor holding ``.git`` beside a ``cairn/`` package.
    Raises ValueError when there is none."""
    here = Path(path).resolve()
    for p in (here, *here.parents):
        if (p / ".git").exists() and (p / "cairn").is_dir():
            return p
    raise ValueError(f"{path} sits in no repo holding a cairn/ package")


def uncovered_reads(proof, repo=None) -> dict:
    """``{repo-relative path: line}`` for each repo file the proof at ``proof`` reads as text that
    no SCANS glob of its own matches, it does not import, and its latest seal's runtime closure
    does not hold. Empty means every text read is declared. A read whose path is built at runtime
    is not resolvable statically and is never named here."""
    proof = Path(proof).resolve()
    repo = os.path.realpath(str(repo if repo is not None else repo_of(proof)))
    source = proof.read_text(encoding="utf-8")
    reads, _unresolved = _text_reads_of(source, str(proof))
    _globs, scanned = _text_read_scans(source, repo)
    imported = _text_read_imports(source, str(proof), repo)
    own = os.path.relpath(os.path.realpath(proof), repo).replace(os.sep, "/")
    sealed = _text_read_sealed_closure(proof)
    out: dict = {}
    for line, v in reads:
        for rel in _text_read_targets(v, repo):
            if rel != own and rel not in scanned and rel not in imported and rel not in sealed:
                out.setdefault(rel, line)
    return dict(sorted(out.items()))


def _text_read_resolve(node, env: dict, proof: str, depth: int = 0):
    """A path expression in a proof, evaluated statically: ``("path", abs)``, ``("glob", abs
    pattern)``, a plain ``("str", s)``, or None when it is built at runtime (an f-string, a
    call result, a name bound to something else). Only the anchors proofs are measured to use
    resolve: ``Path(__file__)`` and its ``.resolve()``/``.parent``/``.parents[k]``, ``/`` and
    ``os.path.join`` over string constants, and names bound to those."""
    import ast as _ast
    import os as _os
    if node is None or depth > 40:
        return None
    r = lambda n: _text_read_resolve(n, env, proof, depth + 1)  # noqa: E731

    def as_path(v):
        if v is None:
            return None
        if v[0] in ("path", "glob"):
            return v
        if v[0] == "str" and _os.path.isabs(v[1]):
            return ("path", _os.path.normpath(v[1]))
        return None

    def join(base, tail):
        b = as_path(base)
        if b is None or tail is None or tail[0] != "str":
            return None
        if b[0] == "glob":
            return ("glob", b[1] + "/" + tail[1])
        return ("path", _os.path.normpath(_os.path.join(b[1], tail[1])))

    if isinstance(node, _ast.Constant) and isinstance(node.value, str):
        return ("str", node.value)
    if isinstance(node, _ast.Name):
        if node.id == "__file__":
            return ("path", proof)
        if node.id in env:
            bound = env[node.id]
            if isinstance(bound, tuple):   # a loop variable bound to a glob, already resolved
                return bound
            return r(bound)
        return None
    if isinstance(node, _ast.BinOp) and isinstance(node.op, _ast.Div):
        return join(r(node.left), r(node.right))
    if isinstance(node, _ast.Attribute):
        if node.attr == "parent":
            v = as_path(r(node.value))
            return ("path", _os.path.dirname(v[1])) if v and v[0] == "path" else None
        if node.attr == "__file__":
            return None
        return None
    if isinstance(node, _ast.Subscript) and isinstance(node.value, _ast.Attribute) \
            and node.value.attr == "parents":
        v = as_path(r(node.value.value))
        k = node.slice
        if v and v[0] == "path" and isinstance(k, _ast.Constant) and isinstance(k.value, int):
            p = _os.path.dirname(v[1])
            for _ in range(k.value):
                p = _os.path.dirname(p)
            return ("path", p)
        return None
    if isinstance(node, _ast.Call):
        f = node.func
        name = f.id if isinstance(f, _ast.Name) else (f.attr if isinstance(f, _ast.Attribute) else None)
        if name in ("Path", "PurePath", "PosixPath") and node.args:
            out = as_path(r(node.args[0])) or r(node.args[0])
            for a in node.args[1:]:
                out = join(out, r(a))
            return as_path(out)
        if isinstance(f, _ast.Attribute) and name in ("resolve", "absolute") and not node.args:
            return as_path(r(f.value))
        if name in ("str", "fspath", "abspath", "realpath", "normpath") and len(node.args) == 1:
            return r(node.args[0])
        if name == "dirname" and len(node.args) == 1:
            v = as_path(r(node.args[0]))
            return ("path", _os.path.dirname(v[1])) if v and v[0] == "path" else None
        if name == "join" and isinstance(f, _ast.Attribute) and node.args \
                and isinstance(f.value, _ast.Attribute) and f.value.attr == "path":
            out = r(node.args[0])
            for a in node.args[1:]:
                out = join(out, r(a))
            return out
        if name == "joinpath" and isinstance(f, _ast.Attribute):
            out = r(f.value)
            for a in node.args:
                out = join(out, r(a))
            return out
    return None


def _text_read_glob(node, env: dict, proof: str):
    """The pattern a loop iterates when its iterable is ``<path>.glob(pat)``/``.rglob(pat)``/
    ``glob.glob(<path>)``, possibly wrapped in ``sorted``/``list``; None otherwise."""
    import ast as _ast
    while isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name) \
            and node.func.id in ("sorted", "list", "set", "tuple") and node.args:
        node = node.args[0]
    if not isinstance(node, _ast.Call) or not isinstance(node.func, _ast.Attribute):
        return None
    attr = node.func.attr
    if attr in ("glob", "rglob") and node.args:
        pat = _text_read_resolve(node.args[0], env, proof)
        base = _text_read_resolve(node.func.value, env, proof)
        if isinstance(node.func.value, _ast.Name) and node.func.value.id == "glob":
            v = pat if pat and pat[0] in ("path", "glob") else None
            return ("glob", v[1]) if v else None
        if base is None or base[0] != "path" or pat is None or pat[0] != "str":
            return None
        return ("glob", base[1] + "/" + ("**/" if attr == "rglob" else "") + pat[1])
    return None


_TEXT_READ_CAP = 256   # roots a read may stand for before it is left in the residue unjudged


def _text_read_many(node, env: dict) -> list:
    """``[(name, candidates)]`` for each name ``node`` reads, directly or through the local names
    it reads, that a loop binds to several roots."""
    import ast as _ast
    out, seen, stack = [], set(), [(node, 0)]
    while stack:
        n, depth = stack.pop()
        if depth > 20:
            continue
        for c in _ast.walk(n):
            if isinstance(c, _ast.Name) and c.id not in seen:
                seen.add(c.id)
                b = env.get(c.id)
                if isinstance(b, tuple) and b and b[0] == "many":
                    out.append((c.id, b[1]))
                elif isinstance(b, _ast.AST):
                    stack.append((b, depth + 1))
    return out


def _text_read_envs(node, env: dict) -> list:
    """One env per combination of the roots the names in ``node`` stand for; ``[env]`` when none
    stands for several, ``[]`` past _TEXT_READ_CAP combinations."""
    import itertools
    many = _text_read_many(node, env)
    if not many:
        return [env]
    count = 1
    for _name, cands in many:
        count *= len(cands)
    if count > _TEXT_READ_CAP:
        return []
    envs = []
    for combo in itertools.product(*[c for _n, c in many]):
        e = dict(env)
        e.update({name: v for (name, _c), v in zip(many, combo)})
        envs.append(e)
    return envs


def _text_read_iter(node, env: dict, proof: str, depth: int = 0) -> list:
    """Every path, glob or string a loop's iterable reaches, statically: ``<path>.glob/rglob(pat)``
    and ``glob.glob(<path>)`` (_text_read_glob), ``<path>.iterdir()``, a literal list, tuple or
    set, a name bound to one, either branch of a conditional, and the file names os.walk yields
    (``*``); wrapped in sorted/list/set/tuple/reversed or not. Empty when nothing resolves."""
    import ast as _ast
    if depth > 20:
        return []
    while isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name) \
            and node.func.id in ("sorted", "list", "set", "tuple", "reversed") and node.args:
        node = node.args[0]
    if isinstance(node, _ast.IfExp):
        return (_text_read_iter(node.body, env, proof, depth + 1)
                + _text_read_iter(node.orelse, env, proof, depth + 1))
    if isinstance(node, (_ast.List, _ast.Tuple, _ast.Set)):
        out = []
        for elt in node.elts:
            for e in _text_read_envs(elt, env):
                v = _text_read_resolve(elt, e, proof)
                if v is not None and v[0] in ("path", "glob", "str") and v[1]:
                    out.append(v)
        return out
    if isinstance(node, _ast.Name):
        b = env.get(node.id)
        if b == ("walkfiles",):
            return [("str", "*")]
        if isinstance(b, _ast.AST):
            return _text_read_iter(b, env, proof, depth + 1)
        return []
    if isinstance(node, _ast.Call) and isinstance(node.func, _ast.Attribute) \
            and node.func.attr == "iterdir" and not node.args:
        out = []
        for e in _text_read_envs(node.func.value, env):
            base = _text_read_resolve(node.func.value, e, proof)
            if base is not None and base[0] in ("path", "glob"):
                out.append(("glob", base[1] + "/*"))
        return out
    out = []
    for e in _text_read_envs(node, env):
        g = _text_read_glob(node, e, proof)
        if g is not None:
            out.append(g)
    return out


def _text_read_walk(node, env: dict, proof: str) -> list:
    """The roots ``os.walk(<root>)`` walks, when the iterable is that call over a resolvable root."""
    import ast as _ast
    while isinstance(node, _ast.Call) and isinstance(node.func, _ast.Name) \
            and node.func.id in ("sorted", "list") and node.args:
        node = node.args[0]
    if not (isinstance(node, _ast.Call) and node.args):
        return []
    f = node.func
    if not ((isinstance(f, _ast.Attribute) and f.attr == "walk" and isinstance(f.value, _ast.Name)
             and f.value.id == "os") or (isinstance(f, _ast.Name) and f.id == "walk")):
        return []
    out = []
    for e in _text_read_envs(node.args[0], env):
        v = _text_read_resolve(node.args[0], e, proof)
        if v is not None and v[0] == "path":
            out.append(v[1])
        elif v is not None and v[0] == "str" and os.path.isabs(v[1]):
            out.append(os.path.normpath(v[1]))
    return out


_TEXT_READ_ATTRS = ("read_text", "read_bytes")


def _text_reads_of(source: str, proof: str) -> tuple[list[tuple[int, tuple]], int]:
    """Each text read in a proof's source as ``(line, resolved)``, and the count of reads whose
    path could not be resolved statically (the residue: built at runtime, never claimed)."""
    import ast as _ast
    tree = _ast.parse(source)
    module_env: dict = {}
    for n in tree.body:
        if isinstance(n, _ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], _ast.Name):
            module_env[n.targets[0].id] = n.value
        elif isinstance(n, _ast.AnnAssign) and isinstance(n.target, _ast.Name) and n.value is not None:
            module_env[n.target.id] = n.value
    scopes = [(tree, module_env)]
    for fn in _ast.walk(tree):
        if isinstance(fn, (_ast.FunctionDef, _ast.AsyncFunctionDef)):
            local = dict(module_env)
            params = {a.arg for a in fn.args.args + fn.args.kwonlyargs + fn.args.posonlyargs}
            for p in params:
                local.pop(p, None)
            scopes.append((fn, local))
    reads, residue, seen = [], 0, set()
    for scope, env in scopes:
        body = scope.body
        # A def in this scope is its own scope: walked here, its calls would be judged with this
        # scope's names and marked seen before its own locals could resolve them.
        stack = [n for n in body if not isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
        nodes, parent = [], {}
        while stack:                       # this scope's nodes, never a nested function's
            n = stack.pop(0)
            nodes.append(n)
            for c in _ast.iter_child_nodes(n):
                if not isinstance(c, (_ast.FunctionDef, _ast.AsyncFunctionDef, _ast.ClassDef, _ast.Lambda)):
                    parent[id(c)] = n
                    stack.append(c)
        loopbind: dict = {}                # id(loop) -> the names that loop binds, as it binds them
        for n in nodes:                    # bind locals and loop variables first
            if scope is not tree and isinstance(n, _ast.Assign) and len(n.targets) == 1 \
                    and isinstance(n.targets[0], _ast.Name):
                env[n.targets[0].id] = n.value
            if isinstance(n, (_ast.For, _ast.comprehension)) and isinstance(n.target, _ast.Name):
                cands = list(dict.fromkeys(_text_read_iter(n.iter, env, proof)))
                if len(cands) == 1:
                    env[n.target.id] = cands[0]
                elif cands:            # a loop over several roots: each read is judged once per root
                    env[n.target.id] = ("many", cands)
                else:
                    env.pop(n.target.id, None)
                loopbind[id(n)] = {n.target.id: env.get(n.target.id)}
            elif isinstance(n, (_ast.For, _ast.comprehension)) and isinstance(n.target, _ast.Tuple):
                names = [x.id if isinstance(x, _ast.Name) else None for x in n.target.elts]
                for name in names:
                    if name:
                        env.pop(name, None)
                roots = list(dict.fromkeys(_text_read_walk(n.iter, env, proof)))
                if roots and len(names) == 3:   # for dirpath, dirs, files in os.walk(<root>)
                    tops = [("glob", r + "/**") for r in roots]
                    if names[0]:
                        env[names[0]] = tops[0] if len(tops) == 1 else ("many", tops)
                    if names[2]:
                        env[names[2]] = ("walkfiles",)
                loopbind[id(n)] = {name: env.get(name) for name in names if name}
        for n in nodes:
            if not isinstance(n, _ast.Call) or id(n) in seen:
                continue
            target = None
            f = n.func
            if isinstance(f, _ast.Attribute) and f.attr in _TEXT_READ_ATTRS:
                target = f.value
            elif isinstance(f, _ast.Attribute) and f.attr == "open" and not _text_read_writes(n, 0):
                if not (isinstance(f.value, _ast.Name) and f.value.id in ("os", "io", "codecs")):
                    target = f.value
                elif n.args:
                    target = n.args[0] if not _text_read_writes(n, 1) else None
            elif isinstance(f, _ast.Name) and f.id == "open" and n.args and not _text_read_writes(n, 1):
                target = n.args[0]
            if target is None:
                continue
            seen.add(id(n))
            enclosing, a = [], parent.get(id(n))
            while a is not None:           # the loops around this read, innermost first
                if isinstance(a, (_ast.For, _ast.AsyncFor)) and id(a) in loopbind:
                    enclosing.append(loopbind[id(a)])
                elif isinstance(a, (_ast.ListComp, _ast.SetComp, _ast.GeneratorExp, _ast.DictComp)):
                    for g in reversed(a.generators):
                        if id(g) in loopbind:
                            enclosing.append(loopbind[id(g)])
                a = parent.get(id(a))
            here = dict(env)
            for bound in reversed(enclosing):
                for name, v in bound.items():
                    if v is None:
                        here.pop(name, None)
                    else:
                        here[name] = v
            vals = []
            for e in _text_read_envs(target, here):
                v = _text_read_resolve(target, e, proof)
                if v is not None and v[0] in ("path", "glob", "str") and v[1]:
                    vals.append(v)
            if not vals:
                residue += 1
                continue
            for v in dict.fromkeys(vals):
                reads.append((n.lineno, v))
    return reads, residue


def _text_read_writes(call, mode_pos: int) -> bool:
    """Whether an ``open`` call opens for writing: its mode (positional ``mode_pos`` or the
    ``mode=`` keyword) carries w, a, x or +."""
    import ast as _ast
    mode = call.args[mode_pos] if len(call.args) > mode_pos else None
    for k in call.keywords:
        if k.arg == "mode":
            mode = k.value
    return isinstance(mode, _ast.Constant) and isinstance(mode.value, str) \
        and any(c in mode.value for c in "wax+")


def _text_read_imports(source: str, proof: str, repo: str) -> set:
    """The repo files a proof imports by name or loads by path (``spec_from_file_location``),
    repo-relative: what its seal's closure already holds, so a text read of one is covered."""
    import ast as _ast
    import os as _os
    out = set()
    tree = _ast.parse(source)

    def mod(dotted: str):
        base = _os.path.join(repo, *dotted.split("."))
        for cand in (base + ".py", _os.path.join(base, "__init__.py")):
            if _os.path.isfile(cand):
                out.add(_os.path.relpath(cand, repo).replace(_os.sep, "/"))
    for n in _ast.walk(tree):
        if isinstance(n, _ast.Import):
            for a in n.names:
                mod(a.name)
        elif isinstance(n, _ast.ImportFrom) and n.module and not n.level:
            mod(n.module)
            for a in n.names:
                mod(n.module + "." + a.name)
        elif isinstance(n, _ast.Call) and isinstance(n.func, _ast.Attribute) \
                and n.func.attr in ("spec_from_file_location", "SourceFileLoader") and len(n.args) > 1:
            v = _text_read_resolve(n.args[1], {}, proof)
            if v and v[0] == "path" and v[1].startswith(repo + _os.sep):
                out.add(_os.path.relpath(v[1], repo).replace(_os.sep, "/"))
    return out


def _text_read_scans(source: str, repo: str) -> tuple[list[str], set]:
    """The proof's SCANS globs, read by ``ast.literal_eval`` (never by import, and never through
    the tester: RULE 1), and the repo files they match under the tester's own matching rule
    (validation_store.scan_matches: recursive glob from the repo root, files only, no
    __pycache__). Matching is re-stated here only because scan_matches is bound to its own
    repo root and a fixture world is not that repo."""
    import ast as _ast
    import glob as _glob
    import os as _os
    globs = []
    for n in _ast.parse(source).body:
        targets = n.targets if isinstance(n, _ast.Assign) else (
            [n.target] if isinstance(n, _ast.AnnAssign) and n.value is not None else [])
        if any(isinstance(t, _ast.Name) and t.id == "SCANS" for t in targets):
            try:
                v = _ast.literal_eval(n.value)
            except (ValueError, SyntaxError, TypeError):
                v = []
            globs = [g for g in (v if isinstance(v, (list, tuple)) else []) if isinstance(g, str) and g]
            break
    matched = set()
    real_repo = _os.path.realpath(repo)
    for g in globs:
        if _os.path.isabs(g) or ".." in g.replace("\\", "/").split("/"):
            continue
        for full in _glob.glob(_os.path.join(real_repo, g), recursive=True):
            real = _os.path.realpath(full)
            if _os.path.isfile(real) and real.startswith(real_repo + _os.sep):
                rel = _os.path.relpath(real, real_repo).replace(_os.sep, "/")
                if "__pycache__" not in rel.split("/"):
                    matched.add(rel)
    return globs, matched


def _text_read_targets(v: tuple, repo: str) -> list[str]:
    """The repo files a resolved read reaches, repo-relative: one file for a path, every
    current match for a glob. A path outside the repo, a directory, or a file that does not
    exist reaches nothing a SCANS glob could name."""
    import glob as _glob
    import os as _os
    real_repo = _os.path.realpath(repo)
    if v[0] == "str":
        full = [_os.path.join(real_repo, v[1])] if not _os.path.isabs(v[1]) else [v[1]]
    elif v[0] == "path":
        full = [v[1]]
    else:
        full = _glob.glob(v[1], recursive=True)
    out = []
    for f in full:
        real = _os.path.realpath(f)
        if _os.path.isfile(real) and real.startswith(real_repo + _os.sep):
            rel = _os.path.relpath(real, real_repo).replace(_os.sep, "/")
            parts = rel.split("/")
            # A SEAL IS NOT A SCAN (df5bc66e8afa): a glob over validations/ puts each seal
            # the proof writes into its own closure, stale the moment it lands. The tester
            # traces the seals a run opens itself (a76fac6b650a), so they are never asked for.
            if "__pycache__" not in parts and not (len(parts) > 1 and parts[-2] == "validations"
                                                   and rel.endswith(".json")):
                out.append(rel)
    return sorted(set(out))


def _text_read_sealed_closure(proof: Path) -> set:
    """The repo files the proof's latest seal recorded in its runtime import closure.

    A file in that closure already stales the seal when its bytes change, so declaring it in
    SCANS again would be redundant (orchestrator, 2026-12-03). Measured the same day: the
    recorded closures covered 28 of the 142 proofs the static reads alone redded. Read through
    validation_store's ``closure_of``, the one reader of a seal's recipe (RULE 1: a published
    tool). No seal, or a seal taken before closures existed, covers nothing."""
    from cairn.tools.validation_store.validation_store import closure_of, read_validations
    seal_file = proof.parent.parent / "validations" / f"{proof.stem}.json"
    if not seal_file.is_file():
        return set()
    try:
        trail = read_validations(path=str(seal_file))
    except (OSError, ValueError):
        return set()
    if not trail:
        return set()
    return set(closure_of(trail[-1]) or [])
