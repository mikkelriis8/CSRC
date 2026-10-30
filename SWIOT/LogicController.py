from SWIOT.MqttClient import MQTTClient, MQTTMessageHandler


class LogicController:
    HTTP_HOST = "http://localhost:8080"
    MQTT_BROKER_HOST = "localhost"
    MQTT_BROKER_PORT = 1883

    def __init__(self):
        self.__mqtt_client = MQTTClient(host=self.MQTT_BROKER_HOST,
                                        port=self.MQTT_BROKER_PORT,
                                        on_message_clbk=self.__mqtt_event_received)


    def start(self):
        self.__mqtt_client.connect()

        
    def stop(self):
        self.__mqtt_client.disconnect()


    def __mqtt_event_received(self, message: MQTTMessageHandler):
        if not message:
            return
