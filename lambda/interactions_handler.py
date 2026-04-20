"""Lambda 1 — Discord interactions webhook.

Verifies the Ed25519 request signature, replies to Discord's PING health
check, and for slash commands invokes the worker Lambda asynchronously
while returning a deferred (type 5) response within Discord's 3-second
deadline. The worker then PATCHes the original interaction with the
real content.
"""

import json
import os

import boto3
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

_PUBLIC_KEY = os.environ["DISCORD_PUBLIC_KEY"]
_WORKER_FUNCTION_NAME = os.environ["WORKER_FUNCTION_NAME"]

_verify_key = VerifyKey(bytes.fromhex(_PUBLIC_KEY))
_lambda_client = boto3.client("lambda")


def _json_response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _headers_lower(event):
    return {k.lower(): v for k, v in (event.get("headers") or {}).items()}


def _signature_valid(event):
    headers = _headers_lower(event)
    signature = headers.get("x-signature-ed25519", "")
    timestamp = headers.get("x-signature-timestamp", "")
    body = event.get("body") or ""
    try:
        _verify_key.verify(
            f"{timestamp}{body}".encode(),
            bytes.fromhex(signature),
        )
    except (BadSignatureError, ValueError):
        return False
    return True


def handler(event, _context):
    if not _signature_valid(event):
        return {"statusCode": 401, "body": "invalid request signature"}

    body = json.loads(event["body"])
    interaction_type = body.get("type")

    if interaction_type == 1:  # PING
        return _json_response(200, {"type": 1})

    if interaction_type == 2:  # APPLICATION_COMMAND
        _lambda_client.invoke(
            FunctionName=_WORKER_FUNCTION_NAME,
            InvocationType="Event",
            Payload=json.dumps({
                "application_id": body["application_id"],
                "token": body["token"],
                "data": body["data"],
            }).encode(),
        )
        return _json_response(200, {"type": 5})  # deferred

    return _json_response(400, {"error": "unsupported interaction type"})
