"""Project existing inference and training catalogs into a public, read-only directory."""

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from buddy.bootcamp.training_methods_hub import PROVIDERS

OUTPUT = ROOT / "website/data/factory-cloud-providers.json"
SOURCE = ROOT / "config/buddy-open-model-coding-lab.json"
# The model discovery links follow shared/model-provider-sources.ts.
INFERENCE_LINKS = {
    "buddy_native": "buddy.html",
    "local_open_model": "https://ollama.com/library",
    "openai": "https://developers.openai.com/api/docs/models",
    "anthropic": "https://platform.claude.com/docs/en/about-claude/models/overview",
    "google_gemini": "https://ai.google.dev/gemini-api/docs/models",
    "xai": "https://docs.x.ai/developers/models",
    "mistral": "https://docs.mistral.ai/models/overview",
    "cohere": "https://docs.cohere.com/v1/docs/models",
    "deepseek": "https://api-docs.deepseek.com/",
    "openrouter": "https://openrouter.ai/docs",
    "azure_foundry": "https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure",
    "amazon_bedrock": "https://docs.aws.amazon.com/bedrock/latest/userguide/models-supported.html",
    "huggingface": "https://huggingface.co/models",
    "alibaba_model_studio": "https://www.alibabacloud.com/help/en/model-studio/models",
    "baidu_qianfan": "https://cloud.baidu.com/doc/qianfan/index.html",
    "nvidia_nim": "https://docs.nvidia.com/nim/",
    "groq": "https://console.groq.com/docs/models",
    "together_ai": "https://docs.together.ai/docs/serverless/models",
    "fireworks_ai": "https://docs.fireworks.ai/models/overview",
    "cerebras": "https://inference-docs.cerebras.ai/models/overview",
    "replicate": "https://replicate.com/docs/topics/models/official-models",
    "stability_ai": "https://platform.stability.ai/docs/",
    "black_forest_labs": "https://docs.bfl.ai/release-notes",
}
# Separate storage products; never infer storage from inference or training availability.
STORAGE = {
    "local": ("User-owned local storage", "local", "resource-connection-center.html"),
    "s3": (
        "Amazon S3",
        "cloud",
        "https://docs.aws.amazon.com/AmazonS3/latest/userguide/GetStartedWithS3.html",
    ),
    "gcs": (
        "Google Cloud Storage",
        "cloud",
        "https://docs.cloud.google.com/storage/docs/introduction",
    ),
    "azure_blob": (
        "Azure Blob Storage",
        "cloud",
        "https://learn.microsoft.com/azure/storage/blobs/storage-blobs-overview",
    ),
    "runpod_volume": (
        "Runpod network volumes",
        "cloud",
        "https://docs.runpod.io/storage/network-volumes",
    ),
}


def row(identifier, label, category, url, environment, adapter):
    if url is None:
        url = "resource-connection-center.html"
    parsed = urlsplit(url)
    if url not in {"buddy.html", "resource-connection-center.html"} and (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or parsed.port
    ):
        raise ValueError("unsafe documentation source")
    return {
        "id": f"{category}:{identifier}",
        "label": label,
        "category": category,
        "source_url": url,
        "environment": environment,
        "adapter_status": adapter,
        "connection_status": "unavailable_without_authorized_backend",
        "usage_status": "unavailable",
        "requires_owner_backend": True,
        "automatic_spend": False,
        "automatic_download": False,
        "account_scope": "own_authorized_account_only",
        "live_verified": False,
    }


def build():
    matrix = json.loads(SOURCE.read_text(encoding="utf-8"))["inference_provider_matrix"]
    entries = []
    for target in matrix:
        identifier = target["id"]
        # Catalog implementation metadata is not live connection proof.
        status = target["implementation_status"]
        if status not in {"local_ready", "adapter_implemented", "contract_only"}:
            raise ValueError("unknown adapter status")
        entries.append(
            row(
                identifier,
                target["provider"],
                "inference",
                INFERENCE_LINKS[identifier],
                (
                    "local"
                    if identifier in {"buddy_native", "local_open_model"}
                    else "cloud"
                ),
                status,
            )
        )
    for identifier, (_, mode, url) in PROVIDERS.items():
        if mode != "framework":
            entries.append(
                row(
                    identifier,
                    identifier.replace("_", " ").title(),
                    "training",
                    url,
                    "local" if mode == "local" else "cloud",
                    "catalog_only",
                )
            )
    for identifier, (label, environment, url) in STORAGE.items():
        entries.append(
            row(identifier, label, "storage", url, environment, "catalog_only")
        )
    if len({e["id"] for e in entries}) != len(entries):
        raise ValueError("duplicate provider")
    return {
        "schema": "dreamco.factory_provider_directory.v1",
        "truth_boundary": "Public references only; no accounts, live usage, free quotas, or jobs verified. Use an authenticated tenant-bound backend and explicit budget approval.",
        "providers": entries,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != result:
            raise SystemExit("provider directory is stale")
    else:
        OUTPUT.write_text(result, encoding="utf-8")
