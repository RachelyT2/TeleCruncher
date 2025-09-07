import logging

def setup_logging(level=logging.INFO):
    """
    Setup project-wide logging.
    """
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    return logging.getLogger("telecruncher")
