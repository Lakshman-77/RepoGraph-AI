"""Static ML evidence. Never import repository code or open model artifacts."""

import ast
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import PurePosixPath
import re


@dataclass(frozen=True)
class Site:
    stage: str
    detail: str
    row: tuple
    owner: str
    target: str = ""
    column: int = -1


def units(rows):
    """Restore Python section boundaries and line offsets. Keep cells independent."""
    files = defaultdict(list)
    for path, name, first, text in rows:
        if path.endswith(".py"):
            files[path].append((first, text))
        elif path.endswith(".ipynb") and name.endswith("· code"):
            yield (path, name, first, text)
    for path, chunks in files.items():
        lines = []
        for first, text in sorted(chunks):
            lines.extend([""] * (first - 1 - len(lines)))
            lines.extend(text.split("\n"))
        yield path, PurePosixPath(path).name, 1, "\n".join(lines)


def dotted(node):
    names = []
    while isinstance(node, ast.Attribute):
        names.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        names.append(node.id)
    return ".".join(reversed(names))


def classify(name, call, scope, target, constructors):
    short = name.split(".")[-1]
    if short == "load_state_dict" and re.search(
        r"(?i)\b_*(?:[a-z]+_)*(?:opt|optimizer|scheduler|scaler)\w*\.load_state_dict",
        name,
    ):
        return
    opts = {k.arg: k.value for k in call.keywords}
    model_context = re.search(
        r"model|estimator|classifier|regressor|weights?|checkpoint|gan|predict|network|\bclf\b",
        scope + " " + target,
        re.I,
    )
    if short == "from_pretrained":
        if re.search("Tokenizer|Processor|Extractor|Config", name):
            return "Prepare", "Load input configuration or processor"
        return "Load", "Pretrained checkpoint"
    if short in {
        "readNet",
        "readNetFromDarknet",
        "readNetFromONNX",
        "readNetFromTensorflow",
        "readNetFromCaffe",
        "InferenceSession",
        "load_weights",
        "load_model",
        "load_state_dict",
        "load_checkpoint",
        "load_state_dict_from_url",
        "load_from_checkpoint",
    }:
        return "Load", "Model or weights loader"
    if name in {
        "torch.hub.load",
        "tensorflow.saved_model.load",
        "tensorflow_hub.load",
        "torch.jit.load",
        "torch.load",
        "onnx.load",
    }:
        return "Load", (
            "Model hub or checkpoint reader"
            if name != "torch.load"
            else "PyTorch artifact reader"
        )
    if name in {
        "safetensors.torch.load_file",
        "safetensors.numpy.load_file",
        "torch.utils.model_zoo.load",
    }:
        return "Load", "Checkpoint reader"
    if name in {"pickle.load", "joblib.load", "cloudpickle.load", "dill.load"}:
        if model_context or (
            call.args
            and re.search(
                "model|weights|classifier|regressor|checkpoint",
                dotted(call.args[0]),
                re.I,
            )
        ):
            return "Load", "Serialized artifact in model code"
    if short in {"YOLO", "YOLOWorld", "SentenceTransformer"}:
        return "Load" if call.args or "model" in opts else "Build", short
    if short == "pipeline" and ("transformers." in name or "model" in opts):
        return "Load", "Inference pipeline"
    if (
        "pretrained" in opts
        and isinstance(opts["pretrained"], ast.Constant)
        and opts["pretrained"].value is True
    ) or (
        "weights" in opts
        and (
            isinstance(opts["weights"], ast.Attribute)
            or isinstance(opts["weights"], ast.Constant)
            and bool(opts["weights"].value)
        )
    ):
        return "Load", "Explicit weights requested"
    if constructors(short):
        return "Build", constructors(short)
    if short in {
        "DataLoader",
        "read_csv",
        "read_excel",
        "read_parquet",
        "load_dataset",
        "imread",
        "read_image",
        "ImageFolder",
    }:
        return "Input", "Read input"
    if short in {
        "dropna",
        "fillna",
        "get_dummies",
        "StandardScaler",
        "MinMaxScaler",
        "SimpleImputer",
        "train_test_split",
        "fit_transform",
        "transform",
        "resize",
        "Resize",
        "normalize",
        "Normalize",
        "log_mel_spectrogram",
        "pad_or_trim",
        "ToTensor",
        "blobFromImage",
        "cvtColor",
        "preprocess_input",
        "tokenize",
        "Compose",
    }:
        return "Prepare", "Prepare inputs"
    # A model factory or a class-valued local can look like a prediction.
    if name in {"model", "net", "network", "classifier", "detector", "predictor"}:
        if (
            re.match(r"^(?:create|build|make|init|get|construct)_", scope)
            or target in {"instance", "model", "network", "net"}
            or (
                call.args
                and dotted(call.args[0])
                in {"opt", "opts", "args", "cfg", "config", "options"}
            )
        ):
            return None
    if name in {
        "model",
        "net",
        "network",
        "detector",
        "classifier",
        "predictor",
        "self.model",
        "self.net",
    }:
        return "Predict", "Possible model invocation"
    if name.endswith((".decode", ".encode_image", ".encode_text")) and re.search(
        r"(?:^|\.)(?:model|net)$", name.rsplit(".", 1)[0]
    ):
        return "Predict", "Model encoding or decoding"
    if re.fullmatch(r"self\.(?:[a-z_]*gan|generator|encoder|decoder|backbone)", name):
        return "Predict", "Possible neural network call"
    if short in {"fit", "fit_generator", "train_on_batch"}:
        return "Fit", "Fit an estimator or transformer"
    if (
        short
        in {
            "predict",
            "predict_proba",
            "forward",
            "generate",
            "detectMultiScale",
            "infer",
            "classify",
        }
        or short == "run"
        and not (
            call.args
            and isinstance(call.args[0], ast.Constant)
            and isinstance(call.args[0].value, str)
        )
        and (model_context or re.search("session|model|network|gan", name, re.I))
    ):
        return "Predict", "Prediction or forward call"
    if short in {
        "save_model",
        "save_weights",
        "write_predictions",
        "to_csv",
        "imwrite",
        "NMSBoxes",
        "argmax",
        "postprocess",
    }:
        return "Output", "Save or postprocess results"
    if name in {"torch.save", "joblib.dump", "pickle.dump"}:
        return "Output", "Serialize an artifact"


def instance_links(tree, imports, path, owners, symbols, exports):
    """Resolve local instances with one assignment in their enclosing scope."""
    bindings = defaultdict(list)
    methods = []
    instances = {}
    stack = [(tree, path)]
    while stack:
        n, owner = stack.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            owner = owners.get(n.lineno)
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            bindings[owner, n.id].append(n.lineno)
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and isinstance(n.func.value, ast.Name)
        ):
            methods.append((owner, n.func.value.id, n.func.attr, n.lineno))
        stack.extend((child, owner) for child in ast.iter_child_nodes(n))
        if (
            not isinstance(n, ast.Assign)
            or len(n.targets) != 1
            or not isinstance(n.targets[0], ast.Name)
            or not isinstance(n.value, ast.Call)
        ):
            continue
        root, sep, tail = dotted(n.value.func).partition(".")
        symbol = imports.get(root, root) + sep + tail
        if "." not in symbol:
            symbol = path[:-3].replace("/", ".") + "." + symbol
        package, _, cls = symbol.rpartition(".")
        targets = {symbol} | {m + "." + cls for m in exports.get(package, ())}
        found = [t for t in targets if symbols.get(t) == "class"]
        if len(found) == 1:
            instances[owner, n.targets[0].id] = found[0]
    for owner, var, method, line in methods:
        assignments = bindings[owner, var]
        if not owner or len(assignments) != 1 or assignments[0] >= line:
            continue
        cls = instances.get((owner, var))
        if not cls or symbols.get(cls + "." + method) != "method":
            continue
        yield (owner, line, cls + "." + method)
        if cls + ".__init__" in symbols:
            yield (owner, assignments[0], cls + ".__init__")


def inspect_sources(rows, graph, constructors):
    owners = defaultdict(dict)
    for node in graph.get("symbols", []):
        owners[node["file"]][node["line"]] = node["name"]
    sites, calls, contents = [], defaultdict(list), {}
    extra = set()
    symbols = {n["name"]: n["kind"] for n in graph.get("symbols", [])}
    exports = defaultdict(set)
    for path, _, _, text in rows:
        if path.endswith("/__init__.py"):
            package = path.rsplit("/", 1)[0].replace("/", ".")
            for module in re.findall(r"(?m)^from \.([a-zA-Z_]\w*) import \*\s*$", text):
                exports[package].add(package + "." + module)
    # A repository wrapper named load_model is a call edge. Inspect its body
    # before claiming that the wrapper itself reads a checkpoint.
    resolved = {
        (e["caller"], e["line"], e["callee"].split(".")[-1])
        for e in graph.get("calls", [])
    }
    for row in units(rows):
        path, section, first, text = row
        book = path.endswith(".ipynb")
        lines = text.split("\n")
        if not book:
            contents[path] = lines
        try:
            tree = ast.parse(text)
        except (ValueError, SyntaxError, RecursionError):
            continue
        parents = {
            child: node
            for node in ast.walk(tree)
            for child in ast.iter_child_nodes(node)
        }
        imports = {}
        for n in tree.body:
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    prefix = (
                        (n.module or "") + "." if isinstance(n, ast.ImportFrom) else ""
                    )
                    if prefix or a.asname:
                        imports[a.asname or a.name] = prefix + a.name
        if not book:
            extra.update(
                instance_links(tree, imports, path, owners[path], symbols, exports)
            )
        for n in ast.walk(tree):
            if not isinstance(n, ast.Call):
                continue
            raw = dotted(n.func)
            if not raw:
                continue
            root, sep, tail = raw.partition(".")
            name = imports.get(root, root) + sep + tail
            owner = path if not book else f"{path} · {section}"
            scope = ""
            target = ""
            parent = parents.get(n)
            while parent:
                if isinstance(parent, (ast.Assign, ast.AnnAssign)):
                    target = dotted(
                        parent.targets[0]
                        if isinstance(parent, ast.Assign)
                        else parent.target
                    )
                if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not scope:
                        scope = parent.name
                        owner = f"{path} · {section} · {scope} at {parent.lineno}"
                    if parent.lineno in owners[path]:
                        owner = owners[path][parent.lineno]
                        break
                parent = parents.get(parent)
            hit = (
                row
                if book
                else (
                    path,
                    scope or section,
                    n.lineno,
                    "\n".join(lines[n.lineno - 1 : min(n.end_lineno, n.lineno + 5)]),
                )
            )
            # Bound the displayed expression even for a large tensor literal.
            excerpt = (
                lines[n.lineno - 1].encode()[n.col_offset :].decode(errors="replace")
            )
            if n.end_lineno == n.lineno:
                excerpt = excerpt.encode()[: n.end_col_offset - n.col_offset].decode(
                    errors="replace"
                )
            else:
                excerpt += " " + " ".join(
                    lines[n.lineno : min(n.end_lineno, n.lineno + 5)]
                )
            excerpt = " ".join(excerpt.split())[:155]
            if not book and isinstance(n.func, ast.Name):
                calls[(path, raw)].append((owner, hit, excerpt, name))
            identified = classify(name, n, scope, target, constructors)
            if (
                (owner, n.lineno, raw.split(".")[-1]) in resolved
                and identified
                and identified[0] in {"Load", "Predict", "Fit"}
            ):
                continue
            if not identified:
                continue
            if (
                identified[0] == "Prepare"
                and n.args
                and re.search(
                    r"(?i)\b(?:pred(?:iction)?s?|logits|results?|outputs?|onnx_result|mosaic|visualization)(?:\b|_)",
                    excerpt.partition("(")[2].split(",")[0],
                )
            ):
                continue
            stage, label = identified
            detail = f"{label} · {excerpt}"
            if (
                stage == "Load"
                and name.endswith("from_pretrained")
                and n.args
                and isinstance(n.args[0], ast.Name)
            ):
                key = n.args[0].id
                values = [
                    a
                    for a in tree.body
                    if isinstance(a, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == key for t in a.targets)
                ]
                if (
                    len(values) == 1
                    and values[0].lineno < n.lineno
                    and isinstance(values[0].value, ast.Constant)
                    and isinstance(values[0].value.value, str)
                ):
                    a = values[0]
                    source = (
                        row if book else (path, section, a.lineno, lines[a.lineno - 1])
                    )
                    sites.append(
                        Site(
                            stage,
                            f"Module setting · {key} = {a.value.value[:100]}",
                            source,
                            owner,
                        )
                    )
            if scope and stage == "Load":
                detail = f"{scope} · " + detail
            sites.append(Site(stage, detail, hit, owner, target, n.col_offset))
            if len(sites) >= 1200:
                break
        if len(sites) >= 1200:
            break
    # A loader wrapper may receive the only concrete checkpoint name at its call site.
    for site in list(sites):
        if site.stage != "Load":
            continue
        path, scope = site.row[:2]
        for owner, hit, expr, _ in calls.get((path, scope), []):
            if re.search(r"['\"][^'\"]+['\"]", expr):
                sites.append(Site("Load", f"Arguments to {scope} · {expr}", hit, owner))
                break
    return sites, calls, contents, extra


TRAIN = re.compile(
    r"(?:^|[._/ ])(?:train(?:ing)?|fit|optim(?:izer)?|scheduler|augment|save_checkpoint)(?:[._/ (]|$)",
    re.I,
)
EVAL = re.compile(
    r"(?:^|[._/ ])(?:val|valid|validate|validation|eval|evaluate|predict|inference|infer|detect|sample|sampling|demo)(?:[._/ (]|$)",
    re.I,
)


def inference_evidence(found, contents, nodes):
    """Avoid mixing training loaders with prediction calls in a shared driver."""
    filtered = []
    arguments = set()
    for site, route in found:
        if site.stage != "Predict":
            continue
        for caller, line, child in route:
            if not EVAL.search(child):
                continue
            path = nodes.get(caller, {}).get("file", caller)
            if path in contents and 0 < line <= len(contents[path]):
                arguments.update(re.findall(r"\b\w+\b", contents[path][line - 1]))
    for site, route in found:
        if (
            site.stage == "Fit"
            or TRAIN.search(site.target)
            or any("warmup" in child.lower() for _, _, child in route)
        ):
            continue
        if site.stage == "Load" and re.search(
            r"\b(?:opt|optimizer|scheduler|scaler)\w*\.load_state_dict",
            site.detail,
            re.I,
        ):
            continue
        if site.stage == "Output" and re.search(
            r"\b(?:torch.save|save_model|dump)\b", site.detail
        ):
            continue
        if any(TRAIN.search(child.rsplit(".", 1)[-1]) for _, _, child in route):
            continue
        if (
            site.stage == "Input"
            and "DataLoader(" in site.detail
            and re.search(r"\b\w*train\w*\b", site.detail, re.I)
        ):
            continue
        if site.stage == "Prepare" and re.search(
            r"augment|new_data_aug|train_transform", site.owner, re.I
        ):
            continue
        if (
            site.stage == "Predict"
            and TRAIN.search(site.owner)
            and not EVAL.search(site.owner)
        ):
            continue
        filtered.append((site, route))

    def priority(pair):
        site, route = pair
        return (
            site.target not in arguments,
            not EVAL.search(site.target + " " + site.owner),
            len(route),
        )

    return sorted(filtered, key=priority)


def connected(sites, graph, calls, contents, query, extra):
    """Pick one reachable component. Never infer a call from stage order."""
    edges = defaultdict(list)
    nodes = {n["name"]: n for n in graph.get("symbols", []) if n["file"] in contents}
    for e in graph.get("calls", []):
        if e["caller"] in nodes and e["callee"] in nodes:
            edges[e["caller"]].append((e["line"], e["callee"]))
    for owner, line, child in sorted(extra):
        if child in nodes:
            edges[owner].append((line, child))
    # The graph excludes module-level entry points. Resolve only explicit imports
    # and unique definitions within the same file for these calls.
    for (path, raw), uses in calls.items():
        for owner, hit, _, name in uses:
            if owner != path:
                continue
            if "." in name:
                targets = [k for k in nodes if k == name or k.endswith("." + name)]
            else:
                targets = [
                    k
                    for k, v in nodes.items()
                    if v["file"] == path
                    and k.rsplit(".", 1)[-1] == raw
                    and v["kind"] == "function"
                ]
            if len(targets) == 1:
                edges[path].append((hit[2], targets[0]))
    groups = defaultdict(list)
    for s in sites:
        groups[s.owner].append(s)
    reverse = defaultdict(set)
    for caller, children in edges.items():
        for _, child in children:
            reverse[child].add(caller)
    roots = set(groups)
    for _ in range(5):
        roots.update({p for child in roots for p in reverse[child]})
    inference = bool(re.search(r"\b(?:inference|predictions?|predict)\b", query))
    best = None
    for root in sorted(roots, key=lambda k: (k not in edges, k))[:400]:
        queue = deque([(root, [])])
        visited = {root}
        found = []
        while queue and len(visited) <= 300:
            owner, route = queue.popleft()
            found.extend((s, route) for s in groups[owner])
            for line, child in sorted(edges.get(owner, ())):
                if child not in visited and len(route) < 5:
                    visited.add(child)
                    queue.append((child, route + [(owner, line, child)]))
        if inference:
            found = inference_evidence(found, contents, nodes)
        if not found:
            continue
        stages = {s.stage for s, _ in found}
        if not stages.intersection({"Build", "Load", "Fit", "Predict"}):
            continue
        if inference:
            relevance = int("Predict" in stages) + int(
                "Load" in stages and "Predict" in stages
            )
        elif "training" in query:
            relevance = int("Fit" in stages)
        else:
            relevance = 0
        score = (
            not any(
                re.search(r"(^|/)(?:tests?[/_]|conftest\.)", s.row[0]) for s, _ in found
            ),
            relevance,
            len(stages),
            len({s.row[0] for s, _ in found}),
            -max(len(r) for _, r in found),
        )
        if best is None or score > best[0]:
            best = (score, root, found)
    if best:
        from .lineage import trace

        lineage = (
            trace(best[1], sites, nodes, contents, edges, best[2])
            if inference
            else None
        )
        return (*best, lineage)


def explain_step(text, row):
    from .evidence import source_location

    location = source_location(row)
    if " calls " in text:
        caller, _, code = text.partition(" · ")
        return f"{caller} in {location}. The call site is {code}"
    for marker, verb in (
        ("Read input", "reads data"),
        ("Prepare inputs", "prepares data"),
    ):
        if marker + " · " in text:
            target, _, code = text.partition(marker + " · ")
            target = target.removesuffix(" · ")
            assignment = f" into {target}" if target.isidentifier() else ""
            return f"The code {verb}{assignment} using {code} in {location}."
    return f"{text} · {location}"


def describe_pipeline(ev, sites, graph, calls, contents, query, extra):
    from .evidence import source_location

    best = connected(sites, graph, calls, contents, query, extra)
    if not best:
        return (
            ev.result(
                "I couldn't verify a connected model pipeline from the indexed Python calls."
            )
            if sites or re.search(r"\b(?:inference|predictions?)\b", query)
            else None
        )
    _, root, found, lineage = best
    traced = set()
    if lineage:
        value, prediction, stack = lineage
        inputs = [(text, row) for text, row in value.steps if "Read input · " in text]
        if inputs:
            text, row = inputs[-1]
            target = text.partition(" · Read input")[0]
            subject = target if target.isidentifier() else "the loaded data"
            action = "may supply" if value.uncertain else "supplies"
            ev.add(
                f"In {prediction.owner}, {subject} {action} input to the model at {source_location(prediction.row)}.",
                row,
                prediction.row,
            )
        if value.uncertain:
            ev.lines.append(
                "The prediction input depends on unresolved branches. I cannot identify one input path from this revision."
            )
        if value.steps:
            if not inputs and not value.uncertain:
                ev.lines.append(
                    f"These calls contribute to the input of {prediction.owner}."
                )
            for text, row in dict.fromkeys(value.steps):
                ev.add(explain_step(text, row), row)
                traced.add((row[0], row[2]))
        elif not value.uncertain:
            ev.lines.append(
                "There is no verified call path from input preparation to this prediction."
            )
        ev.add(
            f"{'A possible model call' if 'Possible' in prediction.detail else 'The prediction call'} is {prediction.detail.split(' · ')[-1]} in {source_location(prediction.row)}.",
            prediction.row,
        )
        found = [(s, r) for s, r in found if s.stage in {"Load", "Build"}]
        if found:
            ev.lines.append(
                "The same entry point can also reach the following model setup code."
            )
    elif re.search(r"\b(?:inference|predict|predictions?)\b", query):
        ev.lines.append(
            "Partial trace. I found these operations but could not verify how data moves between them."
        )
        # A fallback without a data path cannot assign a transformation to model inputs.
        found = [(s, r) for s, r in found if s.stage not in {"Prepare", "Output"}]
    stages = {s.stage for s, _ in found}
    actions = {
        "Input": "reads input",
        "Prepare": "prepares data",
        "Load": "loads model artifacts",
        "Build": "constructs an estimator",
        "Fit": "fits a model or transformer",
        "Predict": "contains a prediction or forward call",
        "Output": "saves or postprocesses results",
    }
    activities = [desc for key, desc in actions.items() if key in stages]
    if len(activities) > 1:
        activities[-2:] = [" and ".join(activities[-2:])]
    if not lineage:
        ev.lines.append(
            f"Under {root}, the indexed code "
            + ", ".join(activities)
            + ". Static references do not establish runtime order or data transfer."
        )
    seen = {"Predict"} if lineage else set()
    loads = 0
    links = set()
    for stage in ("Input", "Prepare", "Load", "Build", "Fit", "Predict", "Output"):
        for site, route in found:
            if site.stage != stage or (
                stage in seen and (stage != "Load" or loads >= 3)
            ):
                continue
            if stage == "Load":
                loads += 1
            seen.add(stage)
            for caller, line, child in route:
                if (caller, line, child) in links:
                    continue
                links.add((caller, line, child))
                path = next(
                    (
                        n["file"]
                        for n in graph.get("symbols", [])
                        if n["name"] == caller
                    ),
                    caller,
                )
                if (
                    (path, line) not in traced
                    and path in contents
                    and 0 < line <= len(contents[path])
                ):
                    row = (path, caller, line, contents[path][line - 1])
                    ev.add(f"{caller} calls {child} · {source_location(row)}", row)
            if stage == "Input" and site.target and site.target.isidentifier():
                ev.add(
                    f"Input · {site.target} · {site.detail} · {source_location(site.row)}",
                    site.row,
                )
                continue
            ev.add(f"{stage} · {site.detail} · {source_location(site.row)}", site.row)
    other = [
        s
        for s in sites
        if s.stage not in seen and s.stage in {"Load", "Fit", "Predict"}
    ]
    if re.search(r"\b(?:inference|predictions?|predict)\b", query):
        other = [s for s in other if s.stage == "Load" and not TRAIN.search(s.owner)]
        if (
            not lineage
            and "Predict" in seen
            and not seen.intersection({"Input", "Prepare", "Load", "Build"})
        ):
            ev.lines.append(
                "There is no verified call path from input preparation or model loading to this prediction."
            )
        if "Predict" not in seen:
            ev.lines.append(
                "I could not verify a prediction call from this entry point."
            )
    if other:
        ev.lines.append(
            "Other indexed operations have no verified call path from this entry point."
        )
        for s in other:
            if s.stage in seen:
                continue
            seen.add(s.stage)
            ev.add(f"{s.stage} · {s.detail} · {source_location(s.row)}", s.row)
    return ev.result()
