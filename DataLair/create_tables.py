from DataLair.DatabaseManager.database import ensure_schema


def create_tables():
    ensure_schema()
    print("Tables are ready")


if __name__ == "__main__":
    create_tables()
