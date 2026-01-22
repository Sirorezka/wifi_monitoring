import logging
from logging.handlers import TimedRotatingFileHandler
import os

LOG_FILE = 'app.log'
LOG_DIR = "logs"

def create_logger(out_file=LOG_FILE, max_mb = 10):

    try:
        os.mkdir(LOG_DIR)
    except:
        pass
        
    out_file = os.path.join(LOG_DIR, out_file)
    
    # 1. Create a logger
    logger = logging.getLogger("network_monitor")
    logger.setLevel(logging.DEBUG)  # Set the minimum level for the logger

    # 2. Create a FileHandler to write logs to a file
    file_handler = TimedRotatingFileHandler(out_file, when='midnight', backupCount=9999)
    
    # Set the suffix for rotated files (e.g., '.YYYYMMDD' for daily rotation)
    file_handler.suffix = "%Y%m%d"
    
    file_handler.setLevel(logging.DEBUG)  # Set the minimum level for the file handler

    # 3. Create a StreamHandler to write logs to the console
    console_handler = logging.StreamHandler()
    console_handler.setLevel(
        logging.INFO
    )  # Set the minimum level for the console handler

    # 4. Define a formatter for the log messages
    formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

    # 5. Apply the formatter to both handlers
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # 6. Add the handlers to the logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
