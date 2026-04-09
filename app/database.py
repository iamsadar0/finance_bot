from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    if engine.dialect.name != "sqlite":
        return

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_tables():
    Base.metadata.create_all(bind=engine)


def migrate_schema():
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:
        project_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(projects)")
        }
        if "brigadier_id" not in project_columns:
            connection.exec_driver_sql(
                "ALTER TABLE projects ADD COLUMN brigadier_id INTEGER"
            )

        task_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(tasks)")
        }
        if "worker_id" not in task_columns:
            connection.exec_driver_sql(
                "ALTER TABLE tasks ADD COLUMN worker_id INTEGER"
            )

        finance_goal_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(finance_goals)")
        }
        if finance_goal_columns:
            if "target_date" not in finance_goal_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_goals ADD COLUMN target_date DATE"
                )
            if "planned_monthly_amount" not in finance_goal_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_goals ADD COLUMN planned_monthly_amount INTEGER"
                )
            if "saving_day" not in finance_goal_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_goals ADD COLUMN saving_day INTEGER"
                )

        finance_profile_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(finance_profiles)")
        }
        if finance_profile_columns:
            if "goal_saving_day" not in finance_profile_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_profiles ADD COLUMN goal_saving_day INTEGER"
                )
            if "last_monthly_summary_sent_for" not in finance_profile_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_profiles ADD COLUMN last_monthly_summary_sent_for DATE"
                )

        finance_mandatory_columns = {
            row[1]
            for row in connection.exec_driver_sql("PRAGMA table_info(finance_mandatory_expenses)")
        }
        if finance_mandatory_columns:
            if "billing_day" not in finance_mandatory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_mandatory_expenses ADD COLUMN billing_day INTEGER DEFAULT 1"
                )
            if "last_reminder_sent_for" not in finance_mandatory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_mandatory_expenses ADD COLUMN last_reminder_sent_for DATE"
                )
            if "last_due_sent_for" not in finance_mandatory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_mandatory_expenses ADD COLUMN last_due_sent_for DATE"
                )
            if "last_auto_charged_for" not in finance_mandatory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE finance_mandatory_expenses ADD COLUMN last_auto_charged_for DATE"
                )


def init_db():
    create_tables()
    migrate_schema()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
