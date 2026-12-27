import re


def extract_line_items(text):

    text = re.sub(r"(?<=\d)[ \t]*,[ \t]*(?=\d)", "", text)
    text = re.sub(r"(?<=\d)\.[ \t]+(?=\d{2}\b)", ".", text)
    matches = re.findall(
        r"^(.+?)[ \t]+([\d,]+\.\d{2})[ \t:;]*$",
        text,
        re.MULTILINE
    )

    items = []

    for name, amount in matches:

        name = name.strip(" \t:;")

        if re.match(r"^(grand total|subtotal|total|amount due)\b", name, re.I):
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
