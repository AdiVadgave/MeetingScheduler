from __future__ import annotations

import os

from langchain_openai import AzureChatOpenAI


def get_azure_chat_model(*, temperature: float = 0.0) -> AzureChatOpenAI:
    """Create an Azure OpenAI chat model client for LangChain.

    Env vars:
      - AZURE_OPENAI_KEY
      - AZURE_OPENAI_ENDPOINT
      - AZURE_OPENAI_DEPLOYMENT (deployment name)
      - AZURE_OPENAI_API_VERSION (optional)

    Notes:
      - We keep temperature=0 for deterministic tool selection as much as possible.
    """

    api_key = os.getenv("AZURE_OPENAI_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

    if not api_key or not endpoint or not deployment:
        missing = [
            name
            for name, val in [
                ("AZURE_OPENAI_KEY", api_key),
                ("AZURE_OPENAI_ENDPOINT", endpoint),
                ("AZURE_OPENAI_DEPLOYMENT", deployment),
            ]
            if not val
        ]
        raise RuntimeError(
            f"Missing Azure OpenAI env vars: {', '.join(missing)}. "
            "Set them before starting the API."
        )

    return AzureChatOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=api_version,
        azure_deployment=deployment,
        temperature=temperature,
    )
