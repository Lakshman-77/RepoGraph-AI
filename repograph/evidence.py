"""Answer verifiable repository questions directly from the indexed revision."""

import ast
import json
from pathlib import PurePosixPath
import re
from .chat import references, words
from .overview import introduction


def basename(row):
    return PurePosixPath(row[0]).name


def stem(row):
    return PurePosixPath(row[0]).stem.replace("_", " ").replace("-", " ")


def lines(row, pattern):
    return [
        line.strip() for line in row[3].splitlines() if re.search(pattern, line, re.I)
    ]


def relevant(rows, q):
    terms = words(q)

    def weight(row):
        return len(terms & words(row[3])) + 2 * len(terms & words(stem(row)))

    return sorted((r for r in rows if weight(r)), key=weight, reverse=True)


class Evidence:
    def __init__(self, repo, sha):
        self.repo = repo
        self.sha = sha
        self.hits = []
        self.lines = []

    def add(self, statement, *rows):
        markers = []
        for row in rows:
            hit = next(references(self.repo, self.sha, [row]))
            if hit not in self.hits:
                self.hits.append(hit)
            marker = f"[{self.hits.index(hit)+1}]"
            if marker not in markers:
                markers.append(marker)
        self.lines.append(statement + " " + " ".join(markers))

    def result(
        self, empty="I couldn't verify that from this revision's indexed evidence."
    ):
        return (
            "resolved",
            self.hits,
            dict(
                strategy=(
                    "repository evidence" if self.hits else "insufficient evidence"
                ),
                tools=["Revision inventory", "Source evidence"],
                answer="\n".join(self.lines) or empty,
                results=self.hits,
                citations=[h["url"] for h in self.hits],
            ),
        )


def manifest_answers(ev, rows, q):
    deps = re.search(r"\b(dependenc\w*|requirements|packages|libraries)\b", q)
    setup = re.search(
        r"\b(install|installation|set up|setup|run (?:this |the )?(?:(?:project|repo|app|application) )?locally|getting started|how (?:do i|to) run)\b",
        q,
    )
    scripts = re.search(r"\b(tests?|testing|scripts?)\b", q) and re.search(
        r"\b(command|npm|package.json|scripts?|run)\b", q
    )
    if not (deps or setup or scripts):
        return
    manifests = {}
    for row in rows:
        if basename(row) in ("package.json", "pyproject.toml", "requirements.txt"):
            manifests.setdefault(row[0], []).append(row)
    for path, parts in sorted(manifests.items(), key=lambda x: (x[0].count("/"), x[0]))[
        :6
    ]:
        name = basename(parts[0])
        if any(
            f in q and name != f
            for f in ("package.json", "pyproject.toml", "requirements.txt")
        ):
            continue
        text = "\n".join(r[3] for r in parts)
        if name == "requirements.txt" and (deps or setup):
            packages = [
                l.strip()
                for l in text.splitlines()
                if re.match(r"^[\w.-]", l.strip()) and not l.strip().startswith("-")
            ]
            if packages:
                ev.add(
                    f"{path} lists "
                    + ", ".join(packages[:30])
                    + (" (first 30 entries)." if len(packages) > 30 else "."),
                    *parts[:3],
                )
        elif name == "package.json":
            try:
                data = json.loads(text)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            if scripts and isinstance(data.get("scripts"), dict):
                for key, val in data["scripts"].items():
                    if key.lower() in q or key == "test" and "test" in q:
                        matches = [
                            r
                            for r in parts
                            if json.dumps(key) in r[3] and str(val) in r[3]
                        ]
                        if matches:
                            ev.add(f"{path} · npm run {key} runs {val}", matches[0])
            if deps and isinstance(data.get("dependencies"), dict):
                pkgs = list(data["dependencies"])
                if pkgs:
                    ev.add(
                        "Runtime dependencies: " + ", ".join(pkgs[:25]),
                        *[
                            r
                            for r in parts
                            if any('"' + k + '"' in r[3] for k in pkgs[:25])
                        ],
                    )
        elif name == "pyproject.toml" and deps:
            m = re.search(r"(?ms)^\[project\]\s*\n(.*?)(?=^\[|\Z)", text)
            packages = (
                re.search(r"(?ms)^dependencies\s*=\s*\[(.*?)\]", m[1]) if m else None
            )
            if packages:
                deps_list = re.findall(r"""['"]([^'"]+)['"]""", packages[1])[:25]
                if deps_list:
                    ev.add(
                        "Declared project dependencies: " + ", ".join(deps_list),
                        *[r for r in parts if any(x in r[3] for x in deps_list)],
                    )
    if setup:
        for r in rows:
            if basename(r).lower().startswith("readme"):
                cmds = lines(
                    r,
                    r"^\s*(?:\$ )?(?:pip3? install|python3? -m pip install|jupyter (?:notebook|lab)|npm (?:ci|install|start|run ))",
                )
                if cmds:
                    ev.add("Documented commands: " + " → ".join(cmds[:5]), r)
                if re.search("github.com/yourusername/", r[3], re.I):
                    ev.add(
                        f"The README uses a placeholder. The actual clone URL is https://github.com/{ev.repo}.git",
                        r,
                    )
        tables = {basename(r): r for r in rows if r[1] == "Table summary"}
        for r in rows:
            if not r[0].endswith((".py", ".ipynb")):
                continue
            for name in re.findall(
                r"""read_csv\(\s*["'](?:\./)?([^/"']+\.csv)["']""", r[3]
            ):
                if (
                    name in tables
                    and PurePosixPath(r[0]).parent
                    != PurePosixPath(tables[name][0]).parent
                ):
                    ev.add(
                        f"Check the working directory. {basename(r)} reads {name} by relative name, but the file is at {tables[name][0]}. Adjust the path before running.",
                        r,
                        tables[name],
                    )
                    return ev.result()
    if ev.lines:
        return ev.result()


def table_answer(ev, tables, q):
    named = [r for r in tables if basename(r).lower() in q]
    if not named and not re.search(
        r"\b(datasets?|samples|rows|columns|csv|data size|dataset size|records)\b", q
    ):
        return
    if not named and re.search(
        r"accuracy|perform|best|model|label|target|leakage|pca|distribution|correlation|missing",
        q,
    ):
        return
    if (
        re.search(r"\b(split|predict|prediction|imput\w*|outlier\w*)\b", q)
        and not named
    ):
        return
    if (
        named
        and re.search(r"\byears?\b", q)
        and re.search(r"latest|most recent|earliest|range|first year|last year", q)
    ):
        for r in named:
            match = re.search(r"Year range: (\d{4}) to (\d{4})", r[3])
            if match:
                ev.add(
                    f"{basename(r)} · earliest year {match[1]}, latest year {match[2]} (nonempty Year values).",
                    r,
                )
        return ev.result("I cannot verify the year range from this table summary.")
    if named and not re.search(
        r"row|sample|column|feature|shape|size|schema|record|how (?:big|large)", q
    ):
        return

    def priority(r):
        p = r[0].lower()
        return (
            0 if "/raw/" in "/" + p else 1 if "processed/" in p or "clean" in p else 2,
            0 if "train" in p else 1 if "val" in p else 2,
            p,
        )

    selected = named or sorted(tables, key=priority)
    if not named:
        for selector in ("raw", "scaled", "processed", "train", "test", "validation"):
            if re.search(r"\b" + selector + r"\b", q):
                matches = [
                    r for r in selected if selector in re.split(r"[/_.-]", r[0].lower())
                ]
                if matches:
                    selected = matches
    for r in selected[:5]:
        summary = (
            r[3]
            if named or re.search(r"\b(?:columns?|schema|fields?)\b", q)
            else r[3].split(" (first record")[0]
        )
        cols = r[3].split(". Year range:")[0].partition("Columns: ")[2].split(", ")
        if (
            not named
            and cols[-1].lower() in ("label", "target", "target_class", "class")
            and len(cols) < 60
        ):
            summary += f". Excluding {cols[-1]} leaves {len(cols)-1} candidate inputs"
        ev.add(f"{basename(r)} · {summary}", r)
    if len(selected) > 5:
        ev.lines.append(
            f"Showing 5 of {len(selected)} tables. Ask for a filename to inspect its schema."
        )
    return ev.result()


def source_location(row):
    if row[0].lower().endswith(".ipynb"):
        return f"{row[0]} · {row[1].split(' · ')[0]}"
    return f"{row[0]} · L{row[2]}"


def estimator(symbol):
    names = {
        "CascadeClassifier": "Cascade Classifier",
        "SVC": "Support Vector Machine (SVM)",
        "SVR": "Support Vector Regression",
        "XGBClassifier": "XGBoost",
        "XGBRegressor": "XGBoost",
        "KMeans": "K-Means",
        "GaussianNB": "Gaussian Naive Bayes",
        "MultinomialNB": "Multinomial Naive Bayes",
        "Ridge": "Ridge Regression",
        "Lasso": "Lasso Regression",
    }
    if symbol in names:
        return names[symbol]
    if re.fullmatch(
        r"(?:(?:RandomForest|DecisionTree|ExtraTrees|KNeighbors|GradientBoosting|"
        r"AdaBoost|MLP|CatBoost|LGBM)(?:Classifier|Regressor)|"
        r"(?:Logistic|Linear)Regression|LinearSV[CR])",
        symbol,
    ):
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", symbol)


def model_inventory(ev, rows, q, graph=None):
    from .ml import inspect_sources, describe_pipeline

    q = q.lower()
    if re.search(
        r"\b(?:accuracy|performance|scores?|highest|best|worst|lowest|report|deployed|production|why|compare|outperform\w*)\b",
        q,
    ):
        return
    pipeline = bool(
        re.search(
            r"\b(?:pipeline|workflow|end.to.end|flow|trace|across files|from .{1,55} to)\b",
            q,
        )
        and re.search(
            r"\b(?:ml|machine learning|model|prediction|inference|training|preprocessing|predictions|predict)\b",
            q,
        )
    )
    loaded = bool(
        re.search(r"\b(?:pre[- ]?trained|weights?|checkpoints?|load(?:ed|ing|s)?)\b", q)
        and re.search(r"\b(?:models?|weights?|checkpoints?|pre[- ]?trained)\b", q)
    )
    inventory = bool(
        re.search(
            r"\b(?:which|what|list|name|show)(?:\s+\w+){0,5}\s+(?:models?|classifiers|regressors|algorithms)\b",
            q,
        )
    )
    if (
        not pipeline
        and not loaded
        and (
            not inventory
            or re.search(
                r"\b(?:saved|trained|training|results|how|file|outputs?|returns?|inputs?|parameters?|format)\b",
                q,
            )
        )
    ):
        return
    if not rows:
        return
    graph = graph or {}
    sites, calls, contents, extra = inspect_sources(rows, graph, estimator)
    if pipeline:
        return describe_pipeline(ev, sites, graph, calls, contents, q, extra)

    def rank(site):
        path = site.row[0].lower()
        detail = site.detail
        auxiliary = bool(
            re.search(r"(?:^|/)(?:tests?|examples?|benchmarks?)/|(?:^|/)test_", path)
        )
        loader = site.stage == "Load"
        direct = any(
            x in detail
            for x in (
                "load_state_dict(",
                "from_pretrained(",
                "load_weights(",
                "load_model(",
                "readNet",
                "hub.load(",
            )
        )
        return (auxiliary, not loader, not direct)

    candidates = [
        s for s in sites if s.stage == "Load" or (s.stage == "Build" and not loaded)
    ]
    seen = set()
    selected = []
    per_file = {}
    for site in sorted(candidates, key=rank):
        detail = site.detail
        key = detail if site.stage == "Load" else detail.split(" · ")[0]
        path = site.row[0]
        if key in seen or (site.stage == "Load" and per_file.get(path, 0) >= 3):
            continue
        seen.add(key)
        selected.append(site)
        per_file[path] = per_file.get(path, 0) + 1
        if len(selected) >= 7:
            break
    if selected:
        loaders = [s for s in selected if s.stage == "Load"]
        if loaders:
            first = next(
                (
                    s
                    for s in loaders
                    if not s.detail.startswith(("Module setting · ", "Arguments to "))
                ),
                loaders[0],
            )
            settings = [
                s.row
                for s in loaders
                if s.row[0] == first.row[0]
                and s.detail.startswith("Module setting · ")
                and re.search(
                    r"\b" + re.escape(s.detail.split(" · ")[1].split(" = ")[0]) + r"\b",
                    first.detail,
                )
            ]
            call = first.detail.split(" · ")[-1].split("(")[0]
            if "load_state_dict" in call:
                action = "applies a parameter dictionary"
            elif "from_pretrained" in call:
                action = "requests a pretrained model"
            elif "readNet" in call:
                action = "loads a network for inference"
            else:
                action = "reads a model or serialized artifact"
            ev.add(
                f"Start in {source_location(first.row)}. The code {action} using {call}.",
                *settings,
                first.row,
            )
        else:
            labels = list(dict.fromkeys(s.detail.split(" · ")[0] for s in selected))
            ev.lines.append(
                "The indexed code constructs "
                + (", ".join(labels[:-1]) + " and " if len(labels) > 1 else "")
                + labels[-1]
                + "."
            )
        for site in selected:
            ev.add(f"{site.detail} · {source_location(site.row)}", site.row)
        if loaders:
            ev.lines.append(
                "These calls show where loading happens. The index cannot verify the contents of the weights."
            )
        return ev.result()
    if loaded or re.search(r"\b(?:machine learning|ml|classifiers|regressors)\b", q):
        return ev.result(
            "I couldn't verify a matching model or checkpoint call in the indexed Python code."
        )


def preprocessing(ev, sources, q):
    if not re.search(
        r"\b(preprocess\w*|imput\w*|cleaning|scaling|normaliz\w*|one.hot encoding)\b", q
    ):
        return
    from textwrap import dedent

    operations = {
        "drop_duplicates": "Duplicate removal",
        "dropna": "Remove missing values",
        "fillna": "Fill missing values",
        "to_numeric": "Numeric conversion",
        "cvtColor": "Color conversion",
        "get_dummies": "One-hot encoding",
        "OneHotEncoder": "One-hot encoding",
        "LabelEncoder": "Label encoding",
        "mask": "Masking",
        "SimpleImputer": "Imputation",
        "StandardScaler": "Scaling",
        "MinMaxScaler": "Scaling",
        "RobustScaler": "Scaling",
    }
    seen = set()
    for r in sorted(sources, key=lambda r: "preprocess" not in r[0].lower()):
        if (
            len(seen) >= 3
            and "preprocess" not in r[0].lower()
            and all("preprocess" in path.lower() for path, _ in seen)
        ):
            break
        try:
            tree = ast.parse(dedent(r[3]))
        except (SyntaxError, ValueError, RecursionError):
            continue
        matches = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = (
                    func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
                )
                label = operations.get(name)
            elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in {"lower_bound", "upper_bound"}
                for t in node.targets
            ):
                label = "Outlier threshold"
            elif (
                isinstance(node, ast.Subscript)
                and getattr(node.value, "attr", "") == "loc"
                and any(
                    isinstance(n, ast.Name)
                    and re.search("keep|filter|mask", n.id, re.I)
                    for n in ast.walk(node.slice)
                )
            ):
                label = "Row selection"
            else:
                continue
            if label:
                matches.append((node.lineno, node.end_lineno, label))
        lines = r[3].split("\n")
        for first, last, label in sorted(matches):
            key = (r[0], label)
            if key in seen:
                continue
            seen.add(key)
            snippet = "\n".join(lines[first - 1 : last])
            if len(snippet) > 160 or "\\\n" in snippet:
                # Keep chained operations visible even after long expressions.
                snippet = next(
                    (
                        line.strip()
                        for line in snippet.splitlines()
                        if any(
                            op in line
                            for op, title in operations.items()
                            if title == label
                        )
                    ),
                    snippet,
                )
            hit = r if r[0].endswith(".ipynb") else (*r[:2], r[2] + first - 1, snippet)
            ev.add(
                f"{label} · {source_location(hit)} · {' '.join(snippet.split())[:200]}",
                hit,
            )
            if len(seen) >= 12:
                return ev.result()
    if ev.hits:
        paths = list(dict.fromkeys(h["file"] for h in ev.hits))
        if len(paths) == 1:
            ev.lines.insert(0, f"I found preprocessing in {paths[0]}. [1]")
        return ev.result()
    if sources and re.fullmatch(
        r"where is (?:the )?(?:data )?preprocessing (?:implemented|located)\??",
        q.strip(),
    ):
        if not any(
            re.search(r"\b(?:preprocess\w*|read_csv|transform|load_data)\b", r[3], re.I)
            for r in sources
        ):
            return ev.result(
                "I couldn't verify a data preprocessing step in the indexed Python code."
            )


def saved_scores(ev, rows, outputs, q):
    readme = [r for r in rows if basename(r).lower().startswith("readme")]
    table = []
    for r in readme:
        for line in lines(r, r"^\s*\|[^|]+\|[^|]*\d.*%"):
            table.append((r, line.strip("| ").replace(" | ", " ")))
    scores = {}
    for r in outputs:
        for match in re.finditer(
            r"(?im)^([^\n]*?test accuracy)\s*[:=]\s*(\d+(?:\.\d+)?)(%?)", r[3]
        ):
            value = float(match[2])
            if not match[3]:
                if value > 1:
                    continue
                value *= 100
            if 0 <= value <= 100 and (r[0] not in scores or value > scores[r[0]][0]):
                scores[r[0]] = (value, r)
    if not scores and not table:
        return
    if table:
        ev.add(
            "README results · " + " · ".join(v for _, v in table[:8]),
            *[r for r, _ in table[:8]],
        )
    if scores:
        top = max(round(v, 2) for v, _ in scores.values())
        winners = [(v, r) for v, r in scores.values() if round(v, 2) == top]
        ev.add(
            f"Highest saved test accuracy among explicitly labeled test scores: {top:.2f}% · "
            + ", ".join(stem(r) for _, r in winners)
            + (" (tied to two decimals)." if len(winners) > 1 else "."),
            *[r for _, r in winners],
        )
        for v, r in sorted(scores.values(), key=lambda pair: -pair[0])[:8]:
            config = lines(r, r"^Config\s*:")
            ev.add(
                f"{stem(r)} · {v:.2f}% test accuracy"
                + (" · " + config[0] if config else ""),
                r,
            )
            for source, label in table:
                if stem(r).lower() not in label.lower():
                    continue
                interval = re.search(
                    r"(\d+(?:\.\d+)?)\s*[%]?\s*[-–]\s*(\d+(?:\.\d+)?)%", label
                )
                if interval and not float(interval[1]) <= round(v, 2) <= float(
                    interval[2]
                ):
                    ev.add(
                        f"The {stem(r)} run at {v:.2f}% falls outside the README range {interval[1]}–{interval[2]}%.",
                        source,
                        r,
                    )
        ev.lines.append(
            "These are stored results, not a fresh evaluation. Check that the splits and preprocessing match before ranking models."
        )
    return ev.result()


def documented_behavior(ev, rows, repo, query):
    """Prefer the project's own overview and scoped option descriptions."""
    q = query.lower()
    name = re.escape(repo.split("/")[-1].lower())
    if re.search(
        rf"^what (?:does (?:this|the) (?:repo|repository) contain|is {name} (?:used )?for|is {name})[?.! ]*$",
        q,
    ):
        intro = introduction(rows)
        if intro:
            ev.add(intro[3][:550], intro)
            return ev.result()
    if not re.match(r"(?i)(?:what happens|how (?:does|do)|when does)", query):
        return
    tokens = set(re.findall(r"\b\w+\b", query))
    identifiers = {t for t in tokens if "_" in t or re.search("[a-z][A-Z]", t)}
    if not identifiers:
        return
    terms = words(" ".join(tokens - identifiers))
    if len(terms) < 2:
        return
    for r in rows:
        if not r[0].lower().endswith(".md"):
            continue
        for m in re.finditer(r"(?ms)^#{2,6} [^\n]+\n.*?(?=^#{1,6} |\Z)", r[3]):
            block = m[0].strip()
            if not identifiers.issubset(set(re.findall(r"\x60(\w+)\x60", block))):
                continue
            if not terms.issubset(words(block)) or len(block) > 1200:
                continue
            if "Default:" not in block or not re.search(r"(?i)\b(when|if)\b", block):
                continue
            row = (r[0], r[1], r[2] + r[3][: m.start()].count("\n"), block)
            ev.add(
                re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", block).replace(
                    "\\\n", "\n"
                ),
                row,
            )
            return ev.result()


def conclusion(ev, pages):
    for r in pages:
        heading = re.search(r"(?im)^\s*(?:[\d.]+\s+)?conclusions?\s*$", r[3])
        if not heading:
            continue
        following = next((p for p in pages if p[0] == r[0] and p[2] == r[2] + 1), None)
        text = r[3][heading.end() :]
        if following:
            text = re.sub(r"\n\d+\s*$", "", text) + " " + following[3]
        text = re.sub(r"(\w)-\n(?=\w)", r"\1", text)
        sentences = re.split(r"(?<=[.!?])\s+|•", " ".join(text.split()))
        findings = [
            line.strip()
            for line in sentences
            if 45 < len(line) < 300
            and re.search(
                r"(?i)\b(achieved|outperform\w*|indicat(?:e|ed|ing|es)|demonstrat\w*|showed|suggest\w*|found|revealed|conclud\w*|result\w*)\b",
                line,
            )
        ]
        if findings:
            refs = [r] + ([following] if following else [])
            ev.add(
                f"{basename(r)} · report conclusion, page {r[2]}"
                + (f"–{following[2]}" if following else "")
                + " — "
                + " ".join("“" + f + "”" for f in findings[:3]),
                *refs,
            )
            return ev.result()


def notebook_concept(ev, docs, q):
    # Use a lesson's own motivation and explanation instead of a table of contents.
    match = re.search(
        r"\b(?:purpose of|what is (?!the purpose of)|explain) ([\w-]+(?: [\w-]+){0,3}?)(?: in | for |[?.!]|$)",
        q,
    )
    if not match:
        return
    topic = match[1].strip()
    if len(topic) < 5:
        return
    for r in docs:
        if (
            not r[1].endswith("· markdown")
            or topic not in r[3].lower()[:130]
            or not r[3].startswith("# ")
        ):
            continue
        for v in docs:
            if v[0] != r[0] or not v[1].endswith("· markdown"):
                continue
            if not r[2] < v[2] <= r[2] + 10:
                continue
            if re.search(r"(?i)\b(motivation|goal|objective|purpose)\b", v[3]) or (
                topic in v[3].lower() and "answer:" in v[3].lower()
            ):
                ev.add(
                    f"{basename(v)} · cell {v[2]} — " + " ".join(v[3].split())[:490], v
                )
        if ev.hits:
            return ev.result()


def notebook_definition(ev, code, query):
    tokens = set(re.findall(r"\b[A-Za-z_]\w*\b", query))
    for r in code:
        for m in re.finditer(r"(?m)^(?:async )?(?:def|class) (\w+)\b.*", r[3]):
            if m[1] not in tokens:
                continue
            label = f"{basename(r)} · cell {r[2]}"
            if re.search(r"(?i)\b(defined|definition|implemented)\b", query):
                ev.add(f"{label} defines {m[0][:160]}", r)
            elif re.search(r"(?i)\b(how|explain|what does)\b", query):
                try:
                    node = next(
                        n
                        for n in ast.parse(r[3]).body
                        if getattr(n, "name", None) == m[1]
                    )
                except (StopIteration, ValueError, RecursionError, SyntaxError):
                    continue
                body = ast.get_source_segment(r[3], node)
                if not body or len(body) > 900:
                    continue
                detail = ""
                for n in ast.walk(node):
                    if (
                        isinstance(n, ast.Call)
                        and isinstance(n.func, ast.Attribute)
                        and n.func.attr == "mask"
                        and len(n.args) == 1
                        and not n.keywords
                        and "pd.to_numeric" in body
                    ):
                        detail = "The numeric conversion is followed by a pandas mask. Matching values become missing, leaving the rows in place. "
                ev.add(f"{label} · {detail}\n{body}", r)
    if ev.hits:
        return ev.result()


def repository_context(repo, sha, project, query, previous=""):
    parts = re.split(
        r"(?i)(?<=\?)\s+(?=(?:what|where|which|how|does|is)\b)", query.strip()
    )
    if 1 < len(parts) <= 3 and not any(
        re.search(r"(?i)\b(it|its|they|them|those|that|each|this function)\b", part)
        for part in parts
    ):
        from .reliability import combine

        replies = [
            (part, _single(repo, sha, project, part, previous)) for part in parts
        ]
        if all(
            ctx
            and ctx[0] == "resolved"
            and ctx[2]["strategy"] in ("repository evidence", "insufficient evidence")
            for _, ctx in replies
        ):
            return combine(replies)
    return _single(repo, sha, project, query, previous)


def _single(repo, sha, project, query, previous):
    rows = project["rows"]
    q = query.lower()
    ev = Evidence(repo, sha)
    names = project.get("manifest") or sorted({r[0] for r in rows})
    if re.search(r"\b(it|that|those|its|they|them)\b", q) and previous:
        q += " " + " ".join(
            n.split("/")[-1].lower()
            for n in names
            if n.split("/")[-1].lower() in previous.lower()
        )
    if re.search(
        r"\b(indexed files|files (?:are |were )?(?:indexed|skipped|ignored|missing)|index coverage|what did you index)\b",
        q,
    ):
        present = {r[0] for r in rows}
        omitted = sorted(set(names) - present)
        ev.lines.append(
            f"{len(present)} of {len(set(names))} visible paths provided indexed evidence. Hidden and vendor paths are excluded."
        )
        if omitted:
            ev.lines.append("Without extracted text: " + ", ".join(omitted[:20]))
        ev.lines.extend(project.get("workspace", {}).get("warnings", [])[:6])
        return (
            "resolved",
            [],
            dict(
                strategy="inventory",
                tools=["Revision inventory"],
                answer="\n".join(ev.lines),
                results=[],
                citations=[],
            ),
        )
    explicit = re.findall(
        r"[\w-]+(?:\.[\w-]+)*\.(?:ipynb|csv|tsv|pdf|py|js|ts|pkl|joblib|pt|onnx)\b", q
    )
    files = {p.split("/")[-1].lower() for p in names}
    missing = [n for n in explicit if n not in files]
    if missing:
        return ev.result(
            f"I couldn't find {', '.join(missing)} in the indexed revision. I can't verify that premise."
        )
    if re.search(
        r"\b(flask|django|fastapi|express|api|endpoint|endpoints)\b", q
    ) and re.search(r"\b(endpoint|endpoints|routes?|api|server)\b", q):
        framework = re.search(r"\b(flask|django|fastapi|express|openai)\b", q)
        code = [
            r
            for r in rows
            if r[0].endswith((".py", ".js", ".ts", ".ipynb"))
            and not r[1].endswith("saved output")
        ]
        if framework and not any(
            re.search(r"\b" + framework[1] + r"\b", r[3], re.I) for r in code
        ):
            return ev.result(
                f"I couldn't verify an endpoint for {framework[1]} in this revision. No matching framework code was indexed."
            )
    if explicit and not any(basename(r).lower() in explicit for r in rows):
        return ev.result(
            "The file is listed, but its contents were not indexed. I cannot verify its behavior."
        )
    from .reasoning import prerequisite
    from .explanations import explain

    answer = (
        prerequisite(ev, project, query)
        or documented_behavior(ev, rows, repo, query)
        or manifest_answers(ev, rows, q)
        or explain(ev, project, query)
    )
    if answer:
        return answer
    docs = [r for r in rows if r[0].lower().endswith(".ipynb")]
    tables = [r for r in rows if r[1] == "Table summary"]
    if tables:
        answer = table_answer(ev, tables, q)
        if answer:
            return answer
    from .reasoning import investigate

    resolved = investigate(ev, project, query, repo)
    if resolved:
        return resolved
    pages = [
        r
        for r in rows
        if r[0].lower().endswith(".pdf")
        and (not explicit or basename(r).lower() in explicit)
    ]
    if pages and (
        re.search(r"\b(pdf|report|paper)\b", q) and not "classification report" in q
    ):
        if re.search(
            r"\b(?:summari[zs]e|summary|overview|abstract|in brief|about)\b", q
        ):
            for path in list(dict.fromkeys(r[0] for r in pages))[:3]:
                sections = [r for r in pages if r[0] == path]
                for r in sections:
                    heading = re.search(
                        r"(?im)^\s*(?:abstract|executive summary|summary)\s*[:.]?\s*$",
                        r[3],
                    )
                    if heading and r[3][heading.end() :].strip():
                        body = r[3][heading.end() :]
                        break
                else:
                    r = next(
                        (r for r in sections if len(r[3].split()) > 50), sections[0]
                    )
                    body = r[3]
                clean = " ".join(re.sub(r"(\w)-\s*\n(?=\w)", r"\1", body).split())
                excerpt = " ".join(re.split(r"(?<=[.!?])\s+", clean)[:3])
                ev.add(
                    f"{basename(r)} · page {r[2]} — "
                    + excerpt[:600]
                    + ("…" if len(excerpt) > 600 else ""),
                    r,
                )
            return ev.result()
        terms = words(q) - {
            "pdf",
            "report",
            "paper",
            "say",
            "state",
            "according",
            "summary",
        }
        if "conclude" in terms:
            terms.add("conclusion")
        if "conclusion" in terms:
            found = conclusion(ev, pages)
            if found:
                return found
        selected = [r for r in pages if not terms or words(r[3]) & terms]
        selected.sort(
            key=lambda r: (-len(words(r[3][:180]) & terms), -len(words(r[3]) & terms))
        )
        for r in selected[:3]:
            candidates = re.split(r"(?<=[.!?])\s+", " ".join(r[3].split()))
            best = max(candidates, key=lambda sentence: len(words(sentence) & terms))
            if best:
                ev.add(f"{basename(r)} · page {r[2]} — “{best[:420]}”", r)
        return ev.result(
            "I could not locate a matching passage in the extracted report text."
        )
    sources = [
        r
        for r in rows
        if (r[0].endswith(".py") or r[1].endswith("· code"))
        and (not explicit or basename(r).lower() in explicit)
    ]
    inventory = model_inventory(ev, sources, q, project.get("graph"))
    if inventory:
        return inventory
    if not docs:
        return preprocessing(ev, sources, q)
    paths = sorted({r[0] for r in docs})
    named = [p for p in paths if PurePosixPath(p).name.lower() in explicit]
    if named:
        docs = [r for r in docs if r[0] in named]
    code = [r for r in docs if r[1].endswith("· code")]
    if previous and re.search(r"\b(it|that model|its|those)\b", query, re.I):
        hints = {
            stem(r)
            for r in code
            if stem(r).lower() in previous.lower() and len(stem(r)) > 2
        }
        if len(hints) == 1:
            q += " " + next(iter(hints)).lower()
    found = notebook_definition(ev, code, query) or notebook_concept(ev, docs, q)
    if found:
        return found
    outputs = [r for r in docs if r[1].endswith("saved output")]
    if re.search(r"\b(leakage|leak|overfit\w*|overstat\w*)\b", q):
        for r in code:
            if (
                re.search(r"for .+ in .+:", r[3])
                and re.search(r"\.predict\(X_test\)", r[3])
                and re.search(r"if val_acc > best_acc", r[3])
            ):
                ev.add(
                    f"{basename(r)} selects on validation accuracy but also computes test predictions while exploring candidates. Repeated test inspection can bias later choices.",
                    r,
                )
                break
        for r in code:
            if re.search(r"(?i)target.*=.*\[.*\]", r[3]):
                ev.add(
                    "Check how the label was constructed and whether the same information is in the inputs. "
                    + r[3].splitlines()[0][:160].rstrip(chr(92)),
                    r,
                )
                break
        if not ev.hits:
            return ev.result(
                "I couldn't verify leakage from the indexed evidence. A score alone cannot establish its cause."
            )
        ev.lines.append(
            "A high score alone does not establish leakage or explain its cause. Check subject overlap and evaluate once on a separate holdout."
        )
        return ev.result()
    if re.search(
        r"\b(new sample|new data|inference|trained model|saved model|model file|predict on|make predictions)\b",
        q,
    ):
        artifacts = [
            n
            for n in names
            if n.lower().endswith(
                (
                    ".pkl",
                    ".joblib",
                    ".onnx",
                    ".pt",
                    ".h5",
                    ".keras",
                    ".safetensors",
                    ".ubj",
                )
            )
        ]
        if artifacts:
            ev.lines.append(
                "Possible serialized artifacts in the file inventory: "
                + ", ".join(artifacts[:8])
                + ". Their contents were not loaded."
            )
        else:
            ev.lines.append(
                "I found no common serialized model file in this snapshot. I can't verify a ready-to-run prediction command."
            )
        for r in code:
            examples = lines(r, r"\.predict\(X_test")
            if examples:
                ev.add(
                    f"{basename(r)} uses an in-memory estimator on test data: {examples[0][:160]}",
                    r,
                )
                break
        ev.lines.append(
            "For a new sample, first reproduce training and reuse the fitted transformations, feature order and target mapping."
        )
        return ev.result()
    if re.search(r"\b(hyperparameters?|parameters?|best params|settings)\b", q):
        selected = [r for r in outputs if stem(r).lower() in q]
        for r in selected or relevant(outputs, q):
            if not selected and not words(stem(r)) & words(q):
                continue
            values = lines(
                r, r"^best param|^\w+\s*[:=]\s*(None|True|False|[\d.]+)(,|$)"
            )
            if values:
                ev.add(f"{stem(r)} · " + " · ".join(values[:6]), r)
                return ev.result()
    compare_splits = bool(
        re.search(r"\b(fair|unfair|comparable|apples to apples|valid comparison)\b", q)
    )
    if not compare_splits and (
        re.search(
            r"\b(accuracy|accuracies|performed best|best model|compare models|models are compared|performance|results)\b",
            q,
        )
        and not re.search(r"\b(f1|recall|precision|loss|confusion matrix)\b", q)
        and "report" not in q.split()
    ):
        result = saved_scores(ev, rows, outputs, q)
        if result:
            return result
    if re.search(r"\b(f1|recall|precision)\b", q):
        metrics = re.findall(r"\b(f1|recall|precision)\b", q)
        for r in outputs:
            found = lines(r, "^(" + "|".join(metrics) + ")\\b")
            if found:
                ev.add(f"{stem(r)} · " + " · ".join(found[:6]), r)
        if ev.hits:
            return ev.result()
    if re.search(r"\b(pca|principal components?)\b", q):
        for r in outputs:
            threshold = re.search(r"\((\d+)% variance\)", r[3])
            shape = re.search(r"PCA\d* shape:\s*\(\d+,\s*(\d+)\)", r[3], re.I)
            if threshold and shape:
                ev.add(
                    f"{threshold[1]}% variance threshold → {shape[1]} components retained.",
                    r,
                )
        if ev.hits:
            return ev.result()
    if re.search(r"\b(importance|important|top features|most predictive)\b", q):
        for r in outputs:
            values = lines(r, r"^\d+\.\s+.+:\s*0\.\d+")
            if values and "importance" in " ".join(
                t[3].lower() for t in code if t[0] == r[0] and t[2] == r[2]
            ):
                ev.add(
                    f"{stem(r)} · saved feature rankings: "
                    + " · ".join(re.sub(r"^\d+\.\s*", "", v) for v in values[:5]),
                    r,
                )
                return ev.result()
    if compare_splits or re.search(r"\b(split\w*|random seed|random state)\b", q):
        candidates = [r for r in code if re.search(r"=\s*train_test_split\(", r[3])]
        for r in sorted(candidates, key=lambda r: -r[3].count("train_test_split("))[:4]:
            splits = list(re.finditer(r"train_test_split\(([^)]{1,500})\)", r[3]))
            if not splits:
                continue
            details = []
            for m in splits:
                pos = r[3][: m.start()].count("\n") + 1
                details.append(f"line {pos}: " + " ".join(m[0].split()))
            ev.add(f"{basename(r)}, cell {r[2]} · " + " · ".join(details), r)
            if (
                len(splits) == 2
                and re.search(r"X_temp\s*,\s*y_temp", splits[1][1])
                and "X_temp" in r[3][: splits[0].start()]
            ):
                sizes = [re.search(r"test_size\s*=\s*(0?\.\d+)", m[1]) for m in splits]
                if all(sizes):
                    a, b = (float(s[1]) for s in sizes)
                    ev.add(
                        f"Approximate train / validation / test fractions before filtering: {1-a:.0%} / {a*(1-b):.0%} / {a*b:.0%}.",
                        r,
                    )
        if compare_splits and ev.hits:
            ev.lines.append(
                "A fair comparison requires the same held-out examples and preprocessing. A shared seed alone cannot establish that. Trace which split each saved score actually uses before ranking the models."
            )
        if ev.hits:
            return ev.result()
    if re.search(r"\b(target|labels?|ground truth|dependent variable)\b", q):
        for r in sorted(code, key=lambda r: "preprocess" not in r[0].lower()):
            if not re.search(r"target|label", r[3], re.I):
                continue
            try:
                tree = ast.parse(r[3])
            except (SyntaxError, RecursionError, ValueError):
                continue
            for stmt in tree.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                key = ast.unparse(stmt.targets[0])
                val = ast.unparse(stmt.value)
                if re.search(r"(?i)\[['\"](?:target|label)['\"]\]", key):
                    ev.add(f"{basename(r)} creates {key} from {val[:320]}.", r)
                elif re.search(
                    r"LabelEncoder\(|fit_transform\(.+(target|label)", val, re.I
                ):
                    ev.add(f"Encoding step · {key} = {val[:270]}", r)
            if len(ev.hits) >= 4:
                break
        if ev.hits:
            return ev.result()
    steps = preprocessing(ev, sources, q)
    if steps:
        return steps
    if re.search(
        r"\b(overview|what does (this|the) (project|repo|repository)|how does (this|the) (project|repo|repository) work|what is this (project|repo)|list notebooks)\b",
        q,
    ):
        intro = introduction(rows)
        if intro:
            ev.add(intro[3][:460], intro)
        for p in paths[:8]:
            part = [r for r in code if r[0] == p]
            if not part:
                continue
            ops = []
            for r in part:
                for op in re.findall(
                    r"\b(\w*(?:Classifier|Regressor|Regression|Scaler|Imputer)|SVC|PCA|train_test_split|read_csv|fit|predict|accuracy_score)\(",
                    r[3],
                ):
                    if op not in [a for a, _ in ops]:
                        ops.append((op, r))
            chosen = sorted(ops, key=lambda x: x[0] in ("fit", "predict", "read_csv"))[
                :3
            ]
            if chosen:
                ev.add(
                    basename(part[0])
                    + " uses "
                    + ", ".join(x for x, _ in chosen)
                    + ".",
                    *[r for _, r in chosen],
                )
            else:
                ev.add("Notebook: " + basename(part[0]), part[0])
        if ev.hits:
            return ev.result()
    if named and code:
        identifiers = {m.lower() for m in re.findall(r"\b[A-Za-z_]\w{3,}\b", query)}
        invocations = []
        for r in code:
            for line in r[3].splitlines():
                if line.lstrip().startswith("#"):
                    continue
                methods = {m.lower() for m in re.findall(r"([A-Za-z_]\w*)\s*\(", line)}
                if methods & identifiers:
                    invocations.append((r, line.strip()))
        if invocations:
            matches = (
                invocations[-1:]
                if re.search(r"\b(last|final)\b", q)
                else invocations[:4]
            )
            for r, line in matches:
                ev.add(f"{basename(r)} · cell {r[2]}: {line[:360]}", r)
            return ev.result()
        matches = relevant(code, q)
        if matches:
            r = matches[0]
            if "final" in q or "last" in q:
                r = max(
                    (v for v in matches if words(v[3]) & words(q)),
                    key=lambda v: v[2],
                    default=r,
                )
            excerpts = [l.strip() for l in r[3].splitlines() if words(l) & words(q)]
            if excerpts:
                ev.add(
                    f"{basename(r)} · cell {r[2]}: " + " · ".join(excerpts[:4])[:520], r
                )
                return ev.result()
