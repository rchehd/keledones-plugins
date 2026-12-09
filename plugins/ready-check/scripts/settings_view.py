import rules
import settings
from detect import profile_runner_name, profiles
from draft_template import KINDS, select
from project import BASE, ensure_excluded, migrate

PREFERENCES = ("browser", "qaQuestions", "qaVideo", "install", "remind", "captureTasks", "phpstormMcp",
               "valeSource", "valeStyle", "valeConfigPath")
EDITABLE = set(PREFERENCES) - {"phpstormMcp"}
TEMPLATES = {key: (kind, filename) for kind, (key, filename) in KINDS.items()}
TEMPLATE_LIMIT = 20_000
RULE_SCOPES = {"team": True, "user": False}


def template(top, key):
    kind = TEMPLATES[key][0]
    try:
        source, path = select(kind, top)
        return dict(source=source, content=path.read_text(encoding="utf-8-sig", errors="replace")[:TEMPLATE_LIMIT])
    except (OSError, ValueError):
        return dict(source="default", content="")


def configured_profiles(top):
    try:
        return settings.configured_profiles(top)
    except (OSError, ValueError):
        return []


def profile_options(top):
    found = []
    for manifest in profiles():
        try:
            runner = profile_runner_name(manifest["id"], top, top)
        except (OSError, ValueError):
            runner = "local"
        found.append(dict(id=manifest["id"], name=manifest.get("name") or manifest["id"],
                          runner=runner if runner in settings.CHOICES["runner"] else "local"))
    return found


def snapshot(top):
    values = settings.load(top)
    data = {key: values[key] for key in PREFERENCES}
    data.update(sources=settings.sources(top), templates={key: template(top, key) for key in sorted(TEMPLATES)},
                profiles=configured_profiles(top), profileOptions=profile_options(top),
                runners=sorted(settings.CHOICES["runner"]),
                rules=[dict(rule, editable=rule["source"] in RULE_SCOPES) for rule in rules.load(top)])
    return data


def checked(request):
    changes, templates, edits = (request.get(name, []) for name in ("changes", "templates", "rules"))
    selection = request.get("profiles")
    if not all(isinstance(items, list) for items in (changes, templates, edits)):
        raise ValueError("Choose a setting to save")
    keys = [item.get("key") if isinstance(item, dict) else None for item in changes]
    if len(set(keys)) != len(keys) or not set(keys) <= EDITABLE:
        raise ValueError("Unsupported setting")
    for item in changes:
        if not settings.valid(item["key"], item.get("value")):
            raise ValueError(f"Invalid value for {item['key']}")
    names = [item.get("key") if isinstance(item, dict) else None for item in templates]
    if len(set(names)) != len(names) or not set(names) <= set(TEMPLATES):
        raise ValueError("Unsupported template")
    for item in templates:
        content = item.get("content")
        if item.get("reset") is not True and not (isinstance(content, str) and content.strip() and
                                                  len(content) <= TEMPLATE_LIMIT and "\0" not in content):
            raise ValueError(f"Invalid template text for {item['key']}")
    for item in edits:
        if not isinstance(item, dict) or item.get("action") not in ("add", "replace", "remove"):
            raise ValueError("Unsupported rule change")
        if item["action"] != "add" and (item.get("source") not in RULE_SCOPES or not isinstance(item.get("text"), str)):
            raise ValueError("Only personal and team rules can change here")
        if item["action"] != "remove" and not (isinstance(item.get("new"), str) and item["new"].strip()):
            raise ValueError("Rule text is empty")
    if selection is not None and not settings.valid("profiles", selection):
        raise ValueError("Choose at least one valid profile")
    if not (changes or templates or edits or selection is not None or request.get("phpstorm")):
        raise ValueError("Choose a setting to save")


def apply(top, request):
    checked(request)
    for item in request.get("changes", []):
        settings.store(item["key"], item["value"], top)
    for item in request.get("templates", []):
        if item.get("reset") is True:
            settings.unset(item["key"], top)
            continue
        migrate(top)
        ensure_excluded(top)
        path = top / BASE / "templates" / TEMPLATES[item["key"]][1]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(item["content"].rstrip() + "\n", encoding="utf-8")
        settings.store(item["key"], path.relative_to(top).as_posix(), top)
    for item in request.get("rules", []):
        scope = top if item["action"] == "add" or RULE_SCOPES[item["source"]] else None
        if item["action"] == "add":
            rules.add(item["new"], top, must=item.get("must") is True)
        else:
            rules.replace(item["text"], scope, item.get("new") if item["action"] == "replace" else None,
                          must=item.get("must") is True)
    if request.get("profiles") is not None:
        settings.store("profiles", request["profiles"], top)
