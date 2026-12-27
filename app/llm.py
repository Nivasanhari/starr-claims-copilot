"""Bounded inference for Bedrock India and the optional local Ollama backend."""
import json
import os
from pathlib import Path
from threading import BoundedSemaphore

import requests

LOCAL_MODEL = "qwen2.5:0.5b-instruct"
INDIA_PROFILE = "in.anthropic.claude-haiku-5-5"
BEDROCK_URL = f"https://bedrock-runtime.ap-south-1.amazonaws.com/model/{INDIA_PROFILE}/converse"
TOKEN_PATH = Path("/run/secrets/bedrock/token")
INFERENCE_SLOT = BoundedSemaphore(1)


class ModelUnavailable(RuntimeError):
    pass


def provider():
    return os.getenv("LLM_PROVIDER", "bedrock")


def model_name():
    return {"ollama": LOCAL_MODEL, "bedrock": INDIA_PROFILE}.get(provider())


def _bedrock(prompt, system_prompt):
    # The two deployment attestations are separate from possession of a token.
    if (os.getenv("BEDROCK_ACCESS_VERIFIED") != "1"
            or os.getenv("BEDROCK_CREDITS_VERIFIED") != "1"):
        raise ModelUnavailable("Bedrock checks incomplete")
    token = TOKEN_PATH.read_text(encoding="utf-8").strip()
    if not token or len(prompt) + len(system_prompt) > 16000:
        raise ModelUnavailable("Missing key or prompt too large")
    payload = {
        "system": [{"text": system_prompt}],
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {"maxTokens": 96},
        "additionalModelRequestFields": {"thinking": {"type": "disabled"}},
    }
    # One request only. Do not replay a possibly billed request or follow redirects.
    with requests.Session() as session:
        session.trust_env = False
        response = session.post(BEDROCK_URL, json=payload, timeout=(3, 15),
                                allow_redirects=False, headers={"Authorization": f"Bearer {token}"})
        if response.status_code != 200:
            raise ModelUnavailable("Bedrock unavailable")
        reply = response.json()
        if reply.get("stopReason") != "end_turn":
            raise ModelUnavailable("Incomplete Bedrock response")
        blocks = reply["output"]["message"]["content"]
        text = " ".join(block["text"] for block in blocks if block.get("text")).strip()
        if not text:
            raise ModelUnavailable("No model text")
        return text


def ask_llm(prompt, system_prompt="You are a helpful assistant.", *, clause_ids=None):
    if not INFERENCE_SLOT.acquire(blocking=False):
        raise ModelUnavailable("Model busy")
    try:
        if provider() == "bedrock":
            return _bedrock(prompt, system_prompt)
        if provider() != "ollama":
            raise ModelUnavailable("Model disabled")
        if len((prompt + system_prompt).encode("utf-8")) > 900:
            raise ModelUnavailable("Prompt exceeds local context budget")
        url = os.getenv("LOCAL_OLLAMA_URL") or "http://127.0.0.1:11434"
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(url.rstrip("/") + "/api/chat", json={
                "model": LOCAL_MODEL,
                "messages": [{"role": "system", "content": system_prompt},
                             {"role": "user", "content": prompt}],
                **({"format": {"type": "string", "enum": list(clause_ids)}} if clause_ids else {}),
                "stream": False, "keep_alive": 0,
                "options": {"temperature": 0, "num_ctx": 1024, "num_predict": 32,
                            "num_thread": 1, "num_batch": 32},
            }, timeout=(2, 60), allow_redirects=False)
            if response.status_code != 200:
                raise ModelUnavailable("Local inference failed")
            reply = response.json()
            if not reply.get("done") or reply.get("done_reason") != "stop":
                raise ModelUnavailable("Incomplete local response")
            content = reply["message"]["content"]
            if clause_ids:
                content = json.loads(content)
                if content not in clause_ids:
                    raise ModelUnavailable("Unknown clause")
            return content
    except Exception:
        raise ModelUnavailable("Model unavailable") from None
    finally:
        INFERENCE_SLOT.release()


if __name__ == "__main__" and provider() == "ollama":
    print(ask_llm("Explain health insurance co-payment in two sentences."))
