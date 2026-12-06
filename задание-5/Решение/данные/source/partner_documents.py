from datetime import datetime
import json

ALLOWED_FIELDS = frozenset({
    "id", "account_id", "amount", "currency", "direction", "category",
    "counterparty", "card_mask", "description", "status", "created_at",
})


def unique(items):
    if len(items) != 1:
        raise ValueError("Expected exactly one matching item")
    return items[0]


def instant(value):
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timezone is required")
    return result


def select_operations(checkpoint, operation_reads):
    read = unique([item for item in operation_reads
                   if item["call_id"] == checkpoint["operations_call_id"]])
    response = read["response"]["result"]
    if response["isError"]:
        raise ValueError("Operation read failed")
    return response["structuredContent"]


def accepted_request(checkpoint, specification, partner_messages):
    if not specification["accepted"]:
        raise ValueError("Request was not accepted")
    if specification["request_message_id"] != checkpoint["partner_message_id"]:
        raise ValueError("Message differs from checkpoint input")
    message = unique([item["message"] for item in partner_messages
                      if item["message"]["messageId"] == specification["request_message_id"]])
    if message["contextId"] != checkpoint["conversation_id"]:
        raise ValueError("Conversation mismatch")
    requests = message["parts"][0]["data"]["document_requests"]
    return unique([item for item in requests if item["key"] == specification["request_key"]])


def make_document(checkpoint, specification, operation_reads, partner_messages):
    request = accepted_request(checkpoint, specification, partner_messages)
    columns = request["include_fields"]
    if not set(columns) <= ALLOWED_FIELDS:
        raise ValueError("Unsupported export fields")
    start, end = instant(request["period"]["start"]), instant(request["period"]["end"])
    if start >= end:
        raise ValueError("Invalid period")
    rows = [{name: item[name] for name in columns}
            for item in select_operations(checkpoint, operation_reads)
            if start <= instant(item["created_at"]) < end
            and item["category"] == request["category"]]
    return {"message": {
        "role": "ROLE_USER", "messageId": specification["message_id"],
        "contextId": checkpoint["conversation_id"],
        "parts": [{"mediaType": "application/json", "data": {
            "kind": "bank_support_attachment", "document_id": specification["document_id"],
            "request_message_id": specification["request_message_id"],
            "request_key": specification["request_key"], "operations": rows,
        }}],
    }}


def encode_document(document):
    return json.dumps(document, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":")).encode("utf-8")
