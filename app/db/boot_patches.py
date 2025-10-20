from sqlalchemy import text
from sqlalchemy.engine import Engine

def apply_boot_patches(engine: Engine) -> None:
    ddl = """
    ALTER TABLE microfinances
        ADD COLUMN IF NOT EXISTS hmac_key_id VARCHAR(50),
        ADD COLUMN IF NOT EXISTS hmac_secret VARCHAR(255),
        ADD COLUMN IF NOT EXISTS hmac_prev_key_id VARCHAR(50),
        ADD COLUMN IF NOT EXISTS hmac_secret_prev VARCHAR(255);
    """
    with engine.begin() as conn:
        conn.execute(text(ddl))
