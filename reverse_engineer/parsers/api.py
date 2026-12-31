"""OpenAPI JSON/YAML and HAR metadata parsers."""

import json
from urllib.parse import urlsplit


def parse_openapi_json(content):
    doc = json.loads(content)
    if not isinstance(doc, dict) or not (doc.get("openapi") or doc.get("swagger")):
        raise ValueError("Not an OpenAPI JSON document")
    info = doc.get("info")
    if info is None:
        info = {}
    paths = doc.get("paths")
    if paths is None:
        paths = {}
    if not isinstance(info, dict) or not isinstance(paths, dict):
        raise TypeError("OpenAPI info and paths must be mappings")

    endpoints = []
    for path, item in paths.items():
        if not isinstance(path, str) or not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if (
                not isinstance(method, str)
                or method.lower()
                not in {
                    "get",
                    "post",
                    "put",
                    "patch",
                    "delete",
                    "options",
                    "head",
                    "trace",
                }
                or not isinstance(operation, dict)
            ):
                continue
            parameters = operation.get("parameters")
            if parameters is None:
                parameters = []
            responses = operation.get("responses")
            if responses is None:
                responses = {}
            if not isinstance(parameters, list) or not isinstance(responses, dict):
                raise TypeError(
                    f"Invalid OpenAPI operation metadata for {method.upper()} {path}"
                )
            endpoints.append(
                {
                    "path": path,
                    "method": method.upper(),
                    "operation_id": operation.get("operationId"),
                    "parameters": [
                        {
                            "name": parameter.get("name"),
                            "in": parameter.get("in"),
                            "required": bool(parameter.get("required")),
                        }
                        for parameter in parameters
                        if isinstance(parameter, dict)
                    ],
                    "request_body_present": "requestBody" in operation,
                    "response_codes": sorted(responses),
                }
            )
    return {
        "artifact_type": "api",
        "facts": {
            "format": "openapi",
            "version": doc.get("openapi") or doc.get("swagger"),
            "title": info.get("title", "Untitled API"),
            "endpoints": endpoints,
            "source_text_retained": False,
        },
        "warnings": [],
    }


def parse_openapi_yaml(content):
    """Parse OpenAPI YAML with SafeLoader and reject duplicate/non-string keys."""
    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError(
            "Install requirements-reverse-engineer.txt to enable OpenAPI YAML parsing."
        ) from exc

    class UniqueKeySafeLoader(yaml.SafeLoader):
        pass

    def construct_unique_mapping(loader, node, deep=False):
        mapping = {}
        for key_node, value_node in node.value:
            key = loader.construct_object(key_node, deep=deep)
            if not isinstance(key, str):
                raise TypeError("OpenAPI YAML mapping keys must be strings")
            if key in mapping:
                raise ValueError(f"Duplicate OpenAPI YAML mapping key: {key!r}")
            mapping[key] = loader.construct_object(value_node, deep=deep)
        return mapping

    UniqueKeySafeLoader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
        construct_unique_mapping,
    )
    try:
        document = yaml.load(content, Loader=UniqueKeySafeLoader)
        normalized = json.dumps(document, allow_nan=False)
    except (yaml.YAMLError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid or unsafe OpenAPI YAML: {exc}") from exc
    return parse_openapi_json(normalized)


def parse_har(content):
    document = json.loads(content)
    if not isinstance(document, dict):
        raise TypeError("HAR document must be an object")
    log = document.get("log")
    if log is None:
        log = {}
    if not isinstance(log, dict):
        raise TypeError("HAR log must be an object")
    entries = log.get("entries")
    if entries is None:
        entries = []
    if not isinstance(entries, list):
        raise TypeError("HAR log entries must be a list")

    grouped = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        request = entry.get("request")
        if request is None:
            request = {}
        response = entry.get("response")
        if response is None:
            response = {}
        if not isinstance(request, dict) or not isinstance(response, dict):
            continue
        url = urlsplit(request.get("url", ""))
        key = (request.get("method", "GET").upper(), url.scheme, url.netloc, url.path)
        row = grouped.setdefault(
            key,
            {
                "method": key[0],
                "scheme": key[1],
                "host": key[2],
                "path": key[3],
                "status_codes": set(),
                "observations": 0,
            },
        )
        row["status_codes"].add(response.get("status"))
        row["observations"] += 1

    endpoints = []
    for row in grouped.values():
        row["status_codes"] = sorted(
            status for status in row["status_codes"] if isinstance(status, int)
        )
        endpoints.append(row)
    return {
        "artifact_type": "api",
        "facts": {
            "format": "har",
            "endpoints": endpoints,
            "source_text_retained": False,
        },
        "warnings": [
            "HAR headers, cookies, query values, request bodies and response bodies are discarded."
        ],
    }
