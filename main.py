import logging
from time import sleep
from CSRC.LogicController import LogicController

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

if __name__ == "__main__":
    logger.info("Starting CSRC Logic Controller...")
    
    controller = LogicController()
    controller.start()
    
    logger.info("CSRC Logic Controller is running. Press Ctrl+C to stop.")
    
    try:
        while True:
            sleep(1)
    except KeyboardInterrupt:
        logger.info("Stopping CSRC Logic Controller...")
    finally:
        controller.stop()
        logger.info("CSRC Logic Controller stopped.")
