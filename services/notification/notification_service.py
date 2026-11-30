from __future__ import annotations

import logging
import os
import smtplib
from queue import Empty, Queue
from threading import Event, Lock, Thread

from CSRC.mqtt_client import MQTTClient, MQTTMessageHandler
from CSRC.notification.notification_topics import notification_subscriptions, parse_notification_topic
from services.notification.mailer import SMTPMailer
from services.notification.notification_request import NotificationRequest

LOGGER = logging.getLogger(__name__)


class NotificationService:
    def __init__(
        self,
        mailer: SMTPMailer | None = None,
        mqtt_host: str | None = None,
        mqtt_port: int | None = None,
        *,
        lab_tests_enabled: bool | None = None,
        max_attempts: int = 3,
        retry_delay_seconds: float = 1.0,
    ) -> None:
        if max_attempts < 1 or retry_delay_seconds < 0:
            raise ValueError("Invalid notification retry settings")
        self.__mailer = mailer or SMTPMailer()
        self.__lab_tests_enabled = (
            lab_tests_enabled
            if lab_tests_enabled is not None
            else os.getenv("NOTIFICATION_ALLOW_LAB_TESTS", "false").lower() == "true"
        )
        self.__max_attempts = max_attempts
        self.__retry_delay = retry_delay_seconds
        self.__queue: Queue[NotificationRequest] = Queue()
        self.__in_flight: set[str] = set()
        self.__delivered: set[str] = set()
        self.__lock = Lock()
        self.__stop_event = Event()
        self.__worker: Thread | None = None
        self.__mqtt_client = MQTTClient(
            host=mqtt_host or os.getenv("MQTT_BROKER_HOST", "localhost"),
            port=mqtt_port if mqtt_port is not None else int(os.getenv("MQTT_BROKER_PORT", "1883")),
            on_message_clbk=self.__on_message,
            topics=notification_subscriptions(),
        )


    def start(self) -> None:
        self.__stop_event.clear()
        self.__worker = Thread(target=self.__run, name="notification-smtp", daemon=True)
        self.__worker.start()
        self.__mqtt_client.connect()


    def stop(self) -> None:
        self.__stop_event.set()
        self.__mqtt_client.disconnect()
        if self.__worker is not None:
            self.__worker.join(timeout=5.0)
            self.__worker = None


    def __on_message(self, message: MQTTMessageHandler) -> None:
        topic = parse_notification_topic(message.topic)
        if topic is None:
            return

        try:
            request = NotificationRequest.from_payload(topic, message.json)
        except ValueError as exc:
            LOGGER.warning("Ignoring invalid notification request on %s: %s", message.topic, exc)
            return

        if request.lab and not self.__lab_tests_enabled:
            LOGGER.info("Ignoring Lab notification; Lab notification tests disabled")
            return

        with self.__lock:
            if request.event_id in self.__in_flight or request.event_id in self.__delivered:
                LOGGER.debug("Ignoring duplicate notification %s", request.event_id)
                return
            self.__in_flight.add(request.event_id)
        self.__queue.put(request)
        LOGGER.info("Queued %s notification %s for room %s", "Lab" if request.lab else "staff", request.event_id, request.room_id)


    def __run(self) -> None:
        while not self.__stop_event.is_set():
            try:
                request = self.__queue.get(timeout=0.25)
            except Empty:
                continue
            try:
                self.__deliver_with_retries(request)
            finally:
                with self.__lock:
                    self.__in_flight.discard(request.event_id)
                self.__queue.task_done()


    def __deliver_with_retries(self, request: NotificationRequest) -> None:
        for attempt in range(1, self.__max_attempts + 1):
            if self.__stop_event.is_set():
                return
            try:
                self.__mailer.deliver(request)
            except (OSError, smtplib.SMTPException) as exc:
                LOGGER.warning("SMTP delivery failed for %s (attempt %d/%d): %s", request.event_id, attempt, self.__max_attempts, exc,)
                if attempt == self.__max_attempts:
                    LOGGER.error("Notification %s failed permanently for this process", request.event_id)
                    return
                if self.__stop_event.wait(self.__retry_delay * (2 ** (attempt - 1))):
                    return
            else:
                with self.__lock:
                    self.__delivered.add(request.event_id)
                LOGGER.info("SMTP notification delivered to %s recipient for room %s (event_id=%s)", "Lab" if request.lab else "staff", request.room_id, request.event_id)
                return
