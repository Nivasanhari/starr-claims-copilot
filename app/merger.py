
def merge_claims(results):

    merged = {}

    field_sources = {}

    fields = {
        "patient_name": ["bill", "discharge", "id"],
        "policy_number": ["id", "bill"],
        "admission_date": ["discharge", "bill"],
        "discharge_date": ["discharge", "bill"],
        "diagnosis": ["discharge"],
        "total_billed": ["bill"]
    }

    for field, document_types in fields.items():

        merged[field] = None

        for doc_type in document_types:

            for document in results:

                if document["document_type"] == doc_type:

                    value = document.get(field)

                    if value is not None:
                        merged[field] = value
                        field_sources[field] = document["file_name"]
                        break

            if merged[field] is not None:
                break

    merged["field_sources"] = field_sources

    return merged
