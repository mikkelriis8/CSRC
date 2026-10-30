from __future__ import annotations
import json
from enum import Enum
from queue import Queue, Empty
from threading import Thread, Event
from typing import Callable, List, Optional, Any
from paho.mqtt.client import Client as MqttClient, MQTTMessage


class MQTTMessageType(Enum):
    """
    Enumeration with the type of messages that mqtt publishes.
    """
    BRIDGE_EVENT = "bridge_event"
    BRIDGE_INFO = "bridge_info"
    BRIDGE_LOG = "bridge_log"
    BRIDGE_STATE = "bridge_state"
    DEVICE_ANNOUNCE = "device_announce"
    DEVICE_ANNOUNCED = "device_announced"
    DEVICE_CONNECTED = "device_connected"
    DEVICE_EVENT = "device_event"
    DEVICE_INTERVIEW = "device_interview"  
    DEVICE_JOINED = "device_joined"
    DEVICE_LEAVE = "device_leave"
    DEVICE_PAIRING = "pairing"
    UNKNOWN = None

    
class MQTTMessageHandler:
    def __init__(self, topic, message):
        self.topic = topic
        self.type_ = MQTTMessageType
        self.data: Any = None
        self.event: Any = None
        self.message: Any = None
        self.meta: Any = None
        self.status: Any = None
        self.state: Any = None
        
        if topic == "SWIOT/bridge/state":
            self.type_ = MQTTMessageType.BRIDGE_STATE
            self.state = message
            
        elif topic in ["SWIOT/bridge/event", "SWIOT/bridge/logging"]:
            message_json = json.loads(message)
            type_str = message_json.get("type")
            self.type_ = MQTTMessageType(type_str) if type_str in MQTTMessageType._value2member_map_ else MQTTMessageType.UNKNOWN
            self.data = message_json.get("data")
            self.message = message_json.get("message")
            self.meta = message_json.get("meta")

        elif topic in ["SWIOT/bridge/config",
                       "SWIOT/bridge/info",
                       "SWIOT/bridge/devices",
                       "SWIOT/bridge/groups",
                       "SWIOT/bridge/request/health_check",
                       "SWIOT/bridge/response/health_check"]:
            pass
        
        else:
            self.type_ = MQTTMessageType.DEVICE_EVENT
            self.topic = topic
            self.event = json.loads(message)
        
        
        

class MQTTClient:
    ROOT_TOPIC = "SWIOT/#"
    
    def __init__(self,
                 host: str,
                 on_message_clbk: Callable[[Optional[MQTTMessageHandler]], None],
                 port: int = 1883,
                 topics: List[str] = [ROOT_TOPIC]):
        
        self.__client = MqttClient()
        self.__client.on_connect = self.__on_connect
        self.__client.on_disconnect = self.__on_disconnect
        self.__client.on_message = self.__on_message
        
        self.__host = host
        self.__on_message_clbk = on_message_clbk
        self.__port = port
        self.__topics = topics

        self.__connected = False
        
        self.__events_queue = Queue()
        self.__stop_worker = Event()
        self.__subscriber_thread = Thread(target=self.__worker, daemon=True)
        
    
    def publish(self, topic: str, payload: str) -> None:
        self.__client.publish(topic=topic, payload=payload)

    
    def connect(self):
        if self.__connected:
            return
        
        self.__client.connect(self.__host, self.__port)
        self.__client.loop_start()
        
        for topic in self.__topics:
            self.__client.subscribe(topic)
            
        self.__subscriber_thread.start()
    
    
    def disconnect(self):
        if not self.__connected:
            return
        
        self.__stop_worker.set()
        self.__client.loop_stop()
        
        for topic in self.__topics:
            self.__client.unsubscribe(topic)
        
        self.__client.disconnect()
    
    
    def __on_connect(self, client, userdata, flags, rc) -> None:
        self.__connected = True
    
    
    def __on_disconnect(self, client, userdata, rc) -> None:
        self.__connected = False
    
    
    def __on_message(self, client, userdata, msg: MQTTMessage) -> None:
        self.__events_queue.put(msg)
    
    
    def __worker(self) -> None:
        while not self.__stop_worker.is_set():
            try:
                message: MQTTMessage = self.__events_queue.get(timeout=1)
            except Empty:
                continue
            else:
                if message:
                    self.__on_message_clbk(MQTTMessageHandler(message.topic, message.payload.decode("utf-8")))
