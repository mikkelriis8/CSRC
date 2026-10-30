from time import sleep
from SWIOT.LogicController import LogicController

if __name__ == "__main__":
    print("Starting SWIOT Logic Controller...")
    
    controller = LogicController()
    controller.start()
    
    print("SWIOT Logic Controller is running. Press Ctrl+C to stop.")
    
    while True:
        sleep(1)
