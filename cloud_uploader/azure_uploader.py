
import os
import httpx

from sqlite_buffer import (
    get_pending_messages,
    increment_attempts,
    mark_delivered,
    mark_blocked,
)

class AuthenticationFailure(RuntimeError):
    """Indicate that Azure rejected the uploader credentials."""
    pass


def send_to_azure(envelope):
    """Send a validated JSON envelope to Azure over HTTPS."""

    # Step 1: Read Azure configuration.
    azure_url = os.getenv("AZURE_INGEST_URL")
    function_key = os.getenv("AZURE_FUNCTION_KEY")

    if not azure_url or not function_key:
        raise RuntimeError(
            "Missing Azure URL or Function Key."
        )

    if not azure_url.startswith("https://"):
        raise ValueError("Azure URL must use HTTPS.")

    # Step 2: Prepare HTTP headers.
    headers = {
        "x-functions-key": function_key,
        "Content-Type": "application/json"
    }

    # Step 3: Send the JSON envelope.
    response = httpx.post(
        url=azure_url,
        headers=headers,
        json=envelope,
        timeout=15.0
    )

    # Step 4: Return Azure's response.
    return response


def upload_pending_message(message, *, stop_on_auth=False):
    """Upload one pending message and confirm delivery."""

    message_id = message["id"]

    # Step 1: Record the HTTP attempt.
    if not increment_attempts(message_id):
        print("Message is not pending or does not exist.")
        return False

    # Step 2: Send the message to Azure.
    try:
        response = send_to_azure(message["envelope"])

    except (httpx.RequestError, RuntimeError, ValueError) as exc:
        print(f"Azure upload failed: {exc}")
        return False


    # Step 3: Classify unsuccessful HTTP responses.
    if response.status_code not in (200, 201):

        status_code = response.status_code

        # Authentication errors affect the entire uploader.
        if status_code in (401, 403):
            error_message = (
                f"Authentication error: HTTP {status_code}. "
                "Check Azure credentials."
                )
            print(error_message)

            if stop_on_auth:
                raise AuthenticationFailure(error_message)

            return False

        # Determine whether the error is retryable.
        action = classify_http_failure(status_code)

        if action == "retry":
            print(
                f"Temporary HTTP {status_code}. "
                "Message remains pending for retry."
            )
            return False

        # Non-retryable message error.
        if mark_blocked(message_id):
            print(
                f"HTTP {status_code}: "
                f"Message {message_id} marked as blocked."
            )
        else:
            print(
                f"HTTP {status_code}: "
                "Could not mark message as blocked."
            )

        return False


    # Step 4: Read Azure's confirmation.
    try:
        confirmation = response.json()

    except ValueError:
        print("Azure returned invalid JSON.")
        return False

    # Step 5: Verify that Azure stored THIS message.
    valid_confirmation = (
        isinstance(confirmation, dict)
        and confirmation.get("status") == "stored"
        and confirmation.get("persisted") is True
        and confirmation.get("event_id") == message["event_id"]
        and confirmation.get("room_id")
            == message["envelope"]["payload"]["room_id"]
        and confirmation.get("topic") == message["topic"]
        and confirmation.get("event_created") is (response.status_code == 201)
        and isinstance(confirmation.get("state_updated"), bool)
    )

    if not valid_confirmation:
        print("Azure storage confirmation is invalid.")
        return False

    # Step 6: Update SQLite only after confirmation.
    if not mark_delivered(message_id):
        print("Could not mark the message as delivered.")
        return False

    print(f"Message {message_id} delivered successfully!")
    return True



def process_pending_batch(limit=10):
    """Process pending messages and report batch execution details."""

    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("limit must be a positive integer")

    # Step 1: Read pending messages.
    messages = get_pending_messages(limit=limit)

    attempted = 0
    delivered = 0
    stop_reason = None

    # Step 2: Process each message.
    for message in messages:

        attempted += 1

        try:
            success = upload_pending_message(
                message,
                stop_on_auth=True
            )

        except AuthenticationFailure as exc:
            print(f"Batch processing stopped: {exc}")
            stop_reason = "authentication"
            break

        if success:
            delivered += 1

    # Step 3: Return detailed batch statistics.
    return {
        "selected": len(messages),
        "attempted": attempted,
        "delivered": delivered,
        "not_confirmed": attempted - delivered,
        "skipped": len(messages) - attempted,
        "stop_reason": stop_reason,
    }




def classify_http_failure(status_code):
    """Classify an unsuccessful HTTP response."""

    # Temporary failures: retry later.
    if status_code in (408, 429):
        return "retry"

    if 500 <= status_code <= 599:
        return "retry"

    # All other unsuccessful statuses require investigation.
    return "blocked"
