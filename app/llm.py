
import os
from ollama import Client


MODEL = "qwen3:4b-instruct-2507-q4_K_M"

client = Client(
    host=os.getenv("LOCAL_OLLAMA_URL") or "http://127.0.0.1:11434",
    timeout=120
)


def ask_llm(prompt, system_prompt="You are a helpful assistant."):

    response = client.chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        options={
            "temperature": 0.1,
            "num_ctx": 4096
        }
    )

    return response.message.content


if __name__ == "__main__":

    answer = ask_llm(
        "Explain health insurance co-payment in two sentences."
    )

    print(answer)
