import re


def extract_line_items(text):

    matches = re.findall(
        r"^(.+?)[ \t]+([\d,]+\.\d{2})[ \t]*$",
        text,
        re.MULTILINE
    )

    items = []

    for name, amount in matches:

        name = name.strip().rstrip(":").strip()

        if name.lower() in ["total", "grand total", "subtotal"]:
            continue

        amount = float(amount.replace(",", ""))

        item = {
            "name": name,
            "amount": amount
        }

        items.append(item)

    return items

if __name__ == "__main__":

    from app.ocr import extract_text
    import json

    text = extract_text(
        "data/claims/CLM001/scan_01.pdf"
    )

    items = extract_line_items(text)

    print(json.dumps(items, indent=4))