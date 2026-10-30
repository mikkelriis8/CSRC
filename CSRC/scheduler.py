from __future__ import annotations

import logging
from threading import Event, Lock, Thread, current_thread
from typing import Callable

LOGGER = logging.getLogger(__name__)


class Scheduler:
    def __init__(self, interval_seconds: float, callback: Callable[[], None], *, name: str = "scheduler"):
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be greater than 0 seconds")

        self.__interval_seconds = interval_seconds
        self.__callback = callback
        self.__name = name
        
        self.__stop_event = Event()
        self.__lifecycle_lock = Lock()
        self.__thread: Thread | None = None
        
    @property
    def running(self) -> bool:
        return self.__thread is not None and self.__thread.is_alive()
    
    def start(self) -> None:
        with self.__lifecycle_lock:
            if self.running:
                return
            
            self.__stop_event.clear()
            self.__thread = Thread(target=self.__run, name=self.__name, daemon=True)
            self.__thread.start()
        
        LOGGER.info("Started scheduler '%s' with interval %.2fs", self.__name, self.__interval_seconds)
        
    def stop(self) -> None:
        with self.__lifecycle_lock:
            thread = self.__thread
            if thread is None:
                return
            
            self.__stop_event.set()
            
        if thread is not current_thread() and thread.is_alive():
            thread.join(timeout=max(2.0, self.__interval_seconds + 1.0))
            
        with self.__lifecycle_lock:
            if self.__thread is thread:
                self.__thread = None
                
        LOGGER.info("Stopped scheduler '%s'", self.__name)
        
    def __run(self) -> None:
        while not self.__stop_event.wait(timeout=self.__interval_seconds):
            try:
                self.__callback()
            except Exception as e:
                LOGGER.exception("Unhandled error in scheduler '%s' callback: %s", self.__name, e)
