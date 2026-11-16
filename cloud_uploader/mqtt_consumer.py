
import os
import paho.mqtt.client as mqtt

import json
from envelope_builder import build_envelope

from validator import validate_envelope, ContractError

import sqlite3
from sqlite_buffer import (
    initialize_buffer,
    enqueue_message,
    is_replayed_retained_message,
    remember_mqtt_message,
)

from data_adapter import adapt_message

# MQTT Broker configuration
BROKER_HOST = os.getenv("MQTT_HOST", "localhost")
BROKER_PORT = 1883

# Subscribe to all topics belonging to room 111
MQTT_TOPIC = "CSRC/room/111/#"

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Connected to MQTT Broker")

        client.subscribe(MQTT_TOPIC, qos=1)
        print(f"Subscribed to: {MQTT_TOPIC}")

    else:
        print(f"Connection failed: {reason_code}")







def on_message(client, userdata, msg):
    """
    Receive local MQTT messages, convert them to Azure format,
    validate, and persist them in SQLite.

    Skip retained messages already processed previously.
    """

    try:
        # Step 1: Detect repeated retained messages.
        if msg.retain and is_replayed_retained_message(
            msg.topic,
            msg.payload
        ):
            print(f"Skipping replayed retained message: {msg.topic}")
            return

        # Step 2: Decode local MQTT JSON.
        local_data = json.loads(msg.payload.decode("utf-8"))

        # Step 3: Convert local messages to Azure format.
        azure_messages = adapt_message(
            msg.topic,
            local_data
        )

        if not azure_messages:
            return

        # Step 4: Validate and store every converted message.
        for azure_message in azure_messages:

            envelope = build_envelope(
                topic=azure_message["topic"],
                payload_bytes=json.dumps(
                    azure_message["payload"]
                ).encode("utf-8"),
                retained=bool(msg.retain)
            )

            receipt = validate_envelope(envelope)

            inserted = enqueue_message(envelope)

            if inserted:
                print("\n--- MQTT MESSAGE SAVED TO SQLITE ---")
                print(f"Event ID: {receipt['event_id']}")
                print(f"Topic: {receipt['topic']}")
                print(f"Sequence: {envelope['payload']['sequence']}")
                print("Status: pending")
            else:
                print("\nDuplicate event_id in SQLite")

        # Step 5: Remember the original MQTT message only
        # after all converted messages are successfully buffered.
        remember_mqtt_message(
            msg.topic,
            msg.payload
        )

    except (
        ContractError,
        ValueError,
        TypeError,
        UnicodeDecodeError,
        sqlite3.Error
    ) as exc:
        print(f"\nMQTT message processing failed: {exc}")




def main():
    # Initialize SQLite before receiving MQTT messages.
    db_path = initialize_buffer()
    print(f"SQLite buffer ready: {db_path}")

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2
    )

    client.on_connect = on_connect
    client.on_message = on_message

    print(f"Connecting to {BROKER_HOST}:{BROKER_PORT}")

    client.connect(
        BROKER_HOST,
        BROKER_PORT,
        keepalive=60
    )

    client.loop_forever()



if __name__ == "__main__":
    main()
