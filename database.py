
import sqlite3
from pathlib import Path

DATABASE = Path(__file__).resolve().parent / "smartfarm.db"


def get_connection():
    connection = sqlite3.connect(str(DATABASE))
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def add_column_if_missing(connection, table, column, definition):
    columns = {
        row[1] for row in
        connection.execute(f"PRAGMA table_info({table})")
    }

    if column not in columns:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
        )


def initialize_database():
    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT
            )
        """)

        # Farms
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS farms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                farm_name TEXT NOT NULL,
                area_feddan REAL NOT NULL,
                soil_type TEXT NOT NULL,
                location TEXT,
                created_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)

        # Crops
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS crops (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                crop_name TEXT NOT NULL,
                planting_date TEXT,
                season TEXT,
                created_at TEXT,
                FOREIGN KEY (farm_id) REFERENCES farms(id)
            )
        """)

        # Irrigation
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS irrigation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                farm_id INTEGER NOT NULL,
                water_amount REAL NOT NULL,
                irrigation_date TEXT,
                created_at TEXT,
                FOREIGN KEY (farm_id) REFERENCES farms(id)
            )
        """)

        # Existing database upgrades
        add_column_if_missing(
            connection, "users", "created_at", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "created_at", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "country", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "country_code", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "subdivision", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "region", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "water_type", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "water_level", "TEXT"
        )

        add_column_if_missing(
            connection, "farms", "ph_value", "REAL"
        )

        add_column_if_missing(
            connection, "farms", "ec_value", "REAL"
        )

        add_column_if_missing(
            connection, "crops", "created_at", "TEXT"
        )

        add_column_if_missing(
            connection, "crops", "variety_name", "TEXT"
        )

        add_column_if_missing(
            connection, "crops", "soil_type", "TEXT"
        )

        add_column_if_missing(
            connection, "crops", "water_type", "TEXT"
        )

        add_column_if_missing(
            connection, "irrigation", "created_at", "TEXT"
        )

        # Indexes
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_farms_user
            ON farms(user_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_crops_farm
            ON crops(farm_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_irrigation_farm
            ON irrigation(farm_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_farms_country
            ON farms(country_code)
        """)

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
    print("SmartFarm database upgraded successfully!")
